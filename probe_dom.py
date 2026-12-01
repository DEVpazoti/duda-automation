"""Inspeciona o DOM do painel de imagem. Nao gera nada."""
from playwright.sync_api import sync_playwright
import config as C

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
    info = page.evaluate("""() => {
        const out = [];
        const leaves = [...document.querySelectorAll('*')].filter(e => e.children.length === 0
            && /^\\d+$/.test((e.textContent||'').trim()));
        for (const e of leaves) {
            const r = e.getBoundingClientRect();
            if (r.x < 410) {
                const row = e.parentElement;
                out.push({txt: e.textContent.trim(), x: Math.round(r.x), y: Math.round(r.y),
                          parent: row.tagName + '.' + (row.className||'').toString().slice(0,60),
                          siblings: [...row.parentElement.children].map(c =>
                              c.tagName + ':' + ((c.getAttribute('aria-label')||c.innerText||'').trim().slice(0,12)))});
            }
        }
        return out; }""")
    for i in info:
        print(i)
    ctx.close()
