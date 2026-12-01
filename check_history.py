"""Somente leitura: mostra os primeiros itens do historico de imagens."""
from playwright.sync_api import sync_playwright
import config as C

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False,
                                               viewport={"width": 1400, "height": 900})
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-image-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(8000)
    for n in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=n)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    page.wait_for_timeout(1500)
    page.screenshot(path=str(C.WORK_DIR / "hist_topo.png"))
    heads = page.eval_on_selector_all(
        "[class*=creation], main *",
        "els=>els.map(e=>(e.innerText||'').trim()).filter(t=>/ago|just now|Generating|%/.test(t) && t.length<160)")
    print(list(dict.fromkeys(heads))[:12])
    ctx.close()
