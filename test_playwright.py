from playwright.sync_api import sync_playwright

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        print("Navigating to Scribd...")
        page.goto("https://www.scribd.com/doc/279185444/List-of-Schools-in-Varanasi-EduFROG", wait_until="networkidle", timeout=60000)
        
        # Scribd renders text in divs with class "text_layer" or span with "text-position"
        # We can extract all text from the page body and check for school names
        text = page.locator("body").inner_text()
        
        with open("scribd_text.txt", "w", encoding="utf-8") as f:
            f.write(text)
        print("Text saved to scribd_text.txt")
        browser.close()

if __name__ == "__main__":
    run()
