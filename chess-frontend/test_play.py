from playwright.sync_api import sync_playwright
import time

def run():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        # Capture console logs
        def on_console(msg):
            print(f"CONSOLE [{msg.type}]: {msg.text}")
        
        page.on("console", on_console)
        
        print("Navigating to localhost:5173...")
        page.goto("http://localhost:5173", wait_until="networkidle")
        
        # Wait a bit for the 3D scene / fonts to load (Suspense resolution)
        print("Waiting for scene to settle...")
        page.wait_for_timeout(3000)
        
        print("Clicking Play button...")
        try:
            page.click("#btn-play", timeout=5000)
            print("Clicked!")
        except Exception as e:
            print("Failed to click:", e)
        
        # Wait to capture any resulting logs
        page.wait_for_timeout(1000)
        
        browser.close()

if __name__ == "__main__":
    run()
