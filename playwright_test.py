import os
import requests
import platform
import subprocess
import time
from playwright.sync_api import sync_playwright

save_dir = "downloaded_images"
os.makedirs(save_dir, exist_ok=True)


def open_file(filepath):
    """Open image after saving depending on OS"""
    if platform.system() == "Windows":
        os.startfile(filepath)  # Windows
    elif platform.system() == "Darwin":  # macOS
        subprocess.run(["open", filepath])
    else:  # Linux
        subprocess.run(["xdg-open", filepath])


with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    page = browser.new_page()

    # Go to login page
    page.goto("https://app.heyvisuals.com/login")

    email = "test1.intnxt@gmail.com"
    # Fill credentials
    page.fill("input[name='email']", email)
    page.fill("input[name='password']", "test1.intnxt@gmail.com")
    page.click("#kt_sign_in_submit")

    # Wait for navigation
    # . Using "networkidle" ensures the page finished loading all requests before we check the success message.
    page.wait_for_load_state("networkidle")
    page.goto("https://app.heyvisuals.com/images")
    # page.click('a[href="https://app.heyvisuals.com/images"]')

    page.wait_for_load_state("domcontentloaded")

    page.fill("#pasteAreaMid", "genrate an image of a ironman")

    page.click("span.mt-2.prompt-templates-footer")

    #  Wait until the .image-grid div exists AND at least one <img> is loaded
    # waits for first image
    page.wait_for_selector(".image-grid img", timeout=60000)

    # Step 3: Get all images inside .image-grid
    image_elements = page.query_selector_all(".image-grid img")
    image_urls = [img.get_attribute("src") for img in image_elements]

    for idx, url in enumerate(image_urls, start=1):
        response = requests.get(url)
        timestamp = int(time.time())
        file_path = os.path.join(save_dir, f"image_{timestamp}_{idx}.jpg")
        with open(file_path, "wb") as f:
            f.write(response.content)
        print(f"Saved: {file_path}")
        open_file(file_path)

    page.wait_for_timeout(60000)
    browser.close()
