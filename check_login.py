from playwright.sync_api import sync_playwright
import config as C
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False, viewport={"width":1400,"height":900})
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.goto("https://www.magnific.com/app/ai-image-generator", wait_until="domcontentloaded")
    pg.wait_for_timeout(9000)
    print("url:", pg.url)
    t = pg.locator("body").inner_text()[:600].replace("\n"," | ")
    print(t.encode("ascii","replace").decode())
    pg.screenshot(path=str(C.WORK_DIR/"check_login.png"))
    ctx.close()
