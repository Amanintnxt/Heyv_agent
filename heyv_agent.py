from langgraph.prebuilt import ToolNode
from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage
from langchain_core.tools import tool
from typing import TypedDict, Annotated, Sequence
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from dotenv import load_dotenv
import os
import time
import requests
import platform
import subprocess
from playwright.sync_api import sync_playwright

load_dotenv()

# Define the structure of the agent's state


class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]


# Path for session persistence
SESSION_FILE = "state.json"
SAVE_DIR = "downloaded_images"
os.makedirs(SAVE_DIR, exist_ok=True)


@tool
def login_agent(username: str, password: str) -> str:
    """Automates login and saves session cookies to state.json."""
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            # Go to login page
            page.goto("https://app.heyvisuals.com/login")

            # Fill credentials
            page.fill("input[name='email']", username)
            page.fill("input[name='password']", password)
            page.click("#kt_sign_in_submit")

            # Wait for navigation
            page.wait_for_load_state("networkidle")

            # Save session state
            context.storage_state(path=SESSION_FILE)

            # Verify login success
            flash_message = page.inner_html(".menu-content")
            if username in flash_message:
                result = "✅ Login successful. Session saved."
            else:
                result = "❌ Login failed"

            browser.close()
            return result
    except Exception as e:
        return f"An error occurred: {str(e)}"


@tool
def image_generator(prompt: str) -> str:
    """Generates images using the saved login session."""
    def open_file(filepath):
        if platform.system() == "Windows":
            os.startfile(filepath)
        elif platform.system() == "Darwin":  # macOS
            subprocess.run(["open", filepath])
        else:  # Linux
            subprocess.run(["xdg-open", filepath])

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # ✅ Load the saved session
            if os.path.exists(SESSION_FILE):
                context = browser.new_context(storage_state=SESSION_FILE)
            else:
                return "⚠️ No saved session found. Please login first."

            page = context.new_page()
            page.goto("https://app.heyvisuals.com/images")
            page.wait_for_load_state("domcontentloaded")

            # Debug check
            print("Page title:", page.title())
            page.screenshot(path="debug_image_page.png")

            # Fill prompt
            page.fill("#pasteAreaMid", prompt)
            page.click("span.mt-2.prompt-templates-footer")

            # Wait for images
            page.wait_for_selector(".image-grid img", timeout=60000)
            image_elements = page.query_selector_all(".image-grid img")
            image_urls = [img.get_attribute("src") for img in image_elements]

            saved_files = []
            for idx, url in enumerate(image_urls, start=1):
                response = requests.get(url)
                timestamp = int(time.time())
                file_path = os.path.join(
                    SAVE_DIR, f"image_{timestamp}_{idx}.jpg")
                with open(file_path, "wb") as f:
                    f.write(response.content)
                print(f"Saved: {file_path}")
                open_file(file_path)

            browser.close()
            return f"✅ Generated {len(saved_files)} images: {saved_files}"
    except Exception as e:
        return f"An error occurred: {str(e)}"


tools = [login_agent, image_generator]
model = ChatGoogleGenerativeAI(model="gemini-2.5-flash").bind_tools(tools)


def model_call(state: AgentState) -> AgentState:
    system_prompt = SystemMessage(
        content="You are an AI agent that can browse the web using Playwright.")
    response = model.invoke(
        [system_prompt] + list(state["messages"])
    )
    return {"messages": [response]}


def should_continue(state: AgentState):
    last_message = state["messages"][-1]
    if not last_message.tool_calls:
        return "end"
    else:
        return "continue"


graph = StateGraph(AgentState)
graph.add_node("agent", model_call)
tool_node = ToolNode(tools=tools)
graph.add_node("tools", tool_node)
graph.set_entry_point("agent")
graph.add_conditional_edges(
    "agent",
    should_continue, {
        "continue": "tools",
        "end": END
    })

graph.add_edge("tools", "agent")

app = graph.compile()

inputs = {"messages": [
    ("user", "Login with username test1.intnxt@gmail.com and password test1.intnxt@gmail.com. and then generate an image of a iron man")]}
for step in app.stream(inputs, stream_mode="values"):
    msg = step["messages"][-1]
    msg.pretty_print()
