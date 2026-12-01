"""Le (sem clicar em Generate) os botoes dentro da caixa de prompt do video e testa o icone do negative."""
from playwright.sync_api import sync_playwright
import config as C

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False,
                                               viewport={"width": 1400, "height": 900})
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(7000)
    for n in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=n)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    info = page.evaluate("""() => [...document.querySelectorAll('button')].map(b => {
        const r = b.getBoundingClientRect();
        return {x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width),
                label: (b.getAttribute('aria-label')||b.getAttribute('title')||b.innerText||'').trim().slice(0,30),
                svg: ((b.querySelector('use')||{}).getAttribute ? (b.querySelector('use').getAttribute('xlink:href')||'').split('#')[1] : '') }
        }).filter(o => o.x > 88 && o.x < 410 && o.y > 400 && o.y < 700 && o.w > 0)""")
    for i in info:
        print(i)
    # tenta o icone "-" (circulo com traco) e ve se aparece o campo do negative
    cands = [i for i in info if 'minus' in (i['svg'] or '') or 'negative' in (i['svg'] or '').lower()]
    print("candidatos por icone:", cands)
    if cands:
        page.mouse.click(cands[0]['x'] + cands[0]['w'] / 2, cands[0]['y'] + 12)
        page.wait_for_timeout(1200)
        print("campo negative visivel:", page.get_by_placeholder("Enter a negative prompt").count())
        page.screenshot(path=str(C.WORK_DIR / "probe_neg.png"))
    ctx.close()
