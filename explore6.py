"""Observa o modal de referencias passo a passo. NAO gera nada."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import config as C

MODAL = "[data-cy=advanced-selection-modal]"
S = C.ROOT / "shots"
img = C.ROOT / "work" / "crops" / "biquini_maio_base_2.png"


def labels(page):
    return list(dict.fromkeys(page.eval_on_selector_all(
        f"{MODAL} button", "els=>els.map(e=>(e.innerText||'').trim()).filter(t=>/^Add|Clear|Use|Select/.test(t))")))


with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False,
                                               viewport={"width": 1400, "height": 900})
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-image-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    for n in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=n)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    print("refs antes:", page.get_by_text("/10").first.inner_text() if page.get_by_text("/10").count() else "?")
    page.get_by_text("Add", exact=True).first.click(); page.wait_for_timeout(1500)
    print("1) modal aberto:", labels(page))
    with page.expect_file_chooser(timeout=10000) as fc:
        page.get_by_role("button", name="Upload media").click()
    fc.value.set_files(str(img))
    page.wait_for_timeout(7000)
    page.screenshot(path=str(S / "m1_after_upload.png"))
    print("2) apos upload:", labels(page))
    page.locator(MODAL).get_by_text("Uploads", exact=True).first.click(); page.wait_for_timeout(2500)
    page.screenshot(path=str(S / "m2_uploads_tab.png"))
    print("3) aba Uploads:", labels(page))
    ctx.close()
