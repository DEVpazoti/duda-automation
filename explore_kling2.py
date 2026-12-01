"""Mapeia resolucao, botao infinito e negative prompt do Kling 2.5.
NAO clica em Generate e NAO altera o toggle do infinito."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
shots = ROOT / "shots"

def pick_kling(page):
    page.get_by_text("Auto", exact=True).first.click()
    page.wait_for_timeout(1000)
    page.keyboard.type("Kling 2.5", delay=50)
    page.wait_for_timeout(1200)
    page.get_by_text("Kling 2.5", exact=False).last.click()
    page.wait_for_timeout(2000)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    for name in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=name)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    pick_kling(page)

    # 1) resolucao
    page.get_by_text("1080", exact=True).first.click()
    page.wait_for_timeout(1000)
    page.screenshot(path=str(shots / "k_resolution.png"))
    print("OPCOES RESOLUCAO:", page.eval_on_selector_all(
        "[role=option], [role=menuitem], [role=menuitemradio], [role=radio]",
        "els => els.map(e => (e.innerText||'').trim())"))
    page.keyboard.press("Escape")
    page.wait_for_timeout(500)

    # 2) botao infinito: so inspeciona atributos e tooltip
    inf = page.get_by_text("OFF", exact=True).first
    print("INFINITO html:", inf.evaluate("e => e.closest('button,[role=switch],label,div').outerHTML.slice(0,400)"))
    inf.hover()
    page.wait_for_timeout(1200)
    page.screenshot(path=str(shots / "k_infinite_hover.png"))
    print("TOOLTIP:", page.eval_on_selector_all("[role=tooltip]", "els => els.map(e => e.innerText)"))

    # 3) negative prompt
    neg = page.get_by_role("button", name="Negative prompt")
    print("Negative prompt botoes:", neg.count())
    if neg.count():
        neg.first.click()
        page.wait_for_timeout(1000)
    page.screenshot(path=str(shots / "k_negative.png"))
    print("TEXTAREAS:", page.eval_on_selector_all(
        "textarea", "els => els.map(e => ({ph: e.placeholder, vis: e.offsetParent !== null}))"))
    ctx.close()
