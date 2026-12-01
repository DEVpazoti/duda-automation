"""Abre uma criacao ANTIGA no visualizador e mapeia o download. Nao gera nada."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
S = ROOT / "shots"
OUT = ROOT / "test" / "download_test"
OUT.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900},
        accept_downloads=True,
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(7000)
    for name in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=name)
        if b.count() and b.first.is_visible():
            b.first.click(); break

    # primeira miniatura da area de resultados (x > 420 evita a barra lateral)
    imgs = page.locator("main img, [class*=creation] img, img")
    target = None
    for i in range(min(imgs.count(), 30)):
        bb = imgs.nth(i).bounding_box()
        if bb and bb["x"] > 420 and bb["width"] > 150 and bb["height"] > 150:
            target = imgs.nth(i); break
    print("miniatura encontrada:", target is not None)
    if target:
        target.click(); page.wait_for_timeout(3500)
        page.screenshot(path=str(S / "dl_viewer.png"))
        print("botoes no visualizador:", list(dict.fromkeys(page.eval_on_selector_all(
            "button, a[download], [role=menuitem]",
            "els=>els.filter(e=>e.offsetParent!==null).map(e=>(e.innerText||e.getAttribute('aria-label')||e.getAttribute('title')||'').trim().slice(0,30)).filter(Boolean)")))[:50])
        mp4 = page.get_by_role("button", name="MP4")
        print("botao MP4:", mp4.count())
        if mp4.count():
            with page.expect_download(timeout=60000) as d:
                mp4.first.click()
            f = d.value
            dest = OUT / f.suggested_filename
            f.save_as(str(dest))
            print("baixado:", dest.name, dest.stat().st_size, "bytes")
    ctx.close()
