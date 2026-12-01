"""Baixa a imagem do PRIMEIRO card cujo cabecalho comeca com o marcador. Nao gera nada."""
import re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright
import config as C

marker = sys.argv[1] if len(sys.argv) > 1 else "Same woman, pose"
out = C.WORK_DIR / (sys.argv[2] if len(sys.argv) > 2 else "biquini_base2_seedream.png")

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False,
                                               viewport={"width": 1400, "height": 900}, accept_downloads=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-image-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(8000)
    for n in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=n)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    # rola TODOS os containers para o topo: o card mais novo fica la
    page.evaluate("""() => { for (const e of document.querySelectorAll('*'))
        if (e.scrollTop > 0) e.scrollTop = 0; window.scrollTo(0, 0); }""")
    page.wait_for_timeout(2000)
    page.screenshot(path=str(C.WORK_DIR / "download_top_antes.png"))
    imgs = page.locator("img")
    target, best_y = None, 1e9
    for k in range(min(imgs.count(), 60)):
        bb = imgs.nth(k).bounding_box()
        if bb and bb["x"] > 420 and bb["width"] > 150 and bb["height"] > 150 and bb["y"] < best_y:
            target, best_y = imgs.nth(k), bb["y"]
    print("card escolhido y =", best_y)
    target.click()
    page.wait_for_timeout(3500)
    dl = page.get_by_role("button", name=re.compile(r"^PNG"))
    print("botao PNG:", dl.count())
    with page.expect_download(timeout=60000) as d:
        dl.first.click()
    d.value.save_as(str(out))
    print("salvo:", out, out.stat().st_size, "bytes")
    ctx.close()
