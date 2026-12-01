"""Somente leitura: abre o card mais alto do historico de VIDEO, confere o prompt e baixa o MP4."""
import re, sys
from playwright.sync_api import sync_playwright
import config as C

out = C.WORK_DIR / (sys.argv[1] if len(sys.argv) > 1 else "biquini_base2_kling.mp4")
import json, hashlib
j = json.load(open(C.WORK_DIR / "job_1124_191007" / "job.json", encoding="utf-8"))
expect = j["segments"][1]["prompts"]["kling"][:40]
print("esperado:", expect)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False,
                                               viewport={"width": 1400, "height": 900}, accept_downloads=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(8000)
    for n in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=n)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    page.evaluate("""() => { for (const e of document.querySelectorAll('*'))
        if (e.scrollTop > 0) e.scrollTop = 0; window.scrollTo(0, 0); }""")
    page.wait_for_timeout(2000)
    page.screenshot(path=str(C.WORK_DIR / "vid_historico_topo.png"))
    imgs = page.locator("img")
    target, best_y = None, 1e9
    for k in range(min(imgs.count(), 60)):
        bb = imgs.nth(k).bounding_box()
        if bb and bb["x"] > 420 and bb["width"] > 150 and bb["height"] > 150 and bb["y"] < best_y:
            target, best_y = imgs.nth(k), bb["y"]
    print("card mais alto y =", best_y)
    target.click()
    page.wait_for_timeout(4000)
    page.screenshot(path=str(C.WORK_DIR / "vid_visualizador.png"))
    body = page.locator("body").inner_text()
    print("prompt do Kling presente no visualizador:", expect in body)
    print("video elements:", page.locator("video").count(),
          "| duracao:", page.locator("video").first.evaluate("v => v.duration") if page.locator("video").count() else None)
    mp4 = page.get_by_role("button", name=re.compile(r"^MP4\b"))
    print("botao MP4:", mp4.count())
    if mp4.count() and expect in body:
        with page.expect_download(timeout=120000) as d:
            mp4.first.click()
        d.value.save_as(str(out))
        print("salvo:", out, out.stat().st_size, "bytes")
    else:
        print("NAO baixei: conferencia falhou (veja vid_visualizador.png)")
    ctx.close()
