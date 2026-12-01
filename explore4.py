"""Start image do Kling: seleciona miniatura + confirma 'Add'; depois 720p e duracao.
NUNCA clica em Generate. Nao mexe no toggle infinito."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
S = ROOT / "shots"
MODAL = "[data-cy=advanced-selection-modal]"


def cookies(page):
    for name in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=name)
        if b.count() and b.first.is_visible():
            b.first.click(); break


with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000); cookies(page)
    page.screenshot(path=str(S / "v4_start.png"))
    # o app lembra o ultimo modelo; so troca se nao for Kling 2.5
    print("modelo atual Kling 2.5:", page.get_by_text("Kling 2.5", exact=True).count() > 0)

    page.get_by_text("Start image", exact=False).first.click(); page.wait_for_timeout(1500)
    page.locator(MODAL).get_by_text("Uploads", exact=True).first.click(); page.wait_for_timeout(2000)
    page.locator(MODAL).locator("img").first.click(); page.wait_for_timeout(1200)
    page.screenshot(path=str(S / "v4_selected.png"))
    print("botoes do modal:", list(dict.fromkeys(page.eval_on_selector_all(
        f"{MODAL} button", "els=>els.map(e=>(e.innerText||'').trim()).filter(Boolean)"))))
    add = page.locator(MODAL).get_by_role("button", name="Add")
    print("botao Add:", add.count())
    if add.count():
        add.last.click(); page.wait_for_timeout(2500)
    print("modal aberto apos Add:", page.locator(MODAL).count())
    page.screenshot(path=str(S / "v4_after_add.png"))

    page.screenshot(path=str(S / "v4_720.png"))
    gen = page.get_by_role("button", name="Generate").first
    print("Generate:", repr(gen.inner_text()), "| disabled:", gen.is_disabled())

    # duracao
    dur = page.locator("button", has_text='5"').first
    dur.click(); page.wait_for_timeout(1000)
    page.screenshot(path=str(S / "v4_duration.png"))
    ctx.close()
