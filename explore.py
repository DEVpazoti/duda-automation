"""Exploracao somente-leitura: abre a sessao salva, tira print e lista elementos.
Nao clica em nada que gere conteudo."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
url = sys.argv[1] if len(sys.argv) > 1 else "https://www.magnific.com/app"
shot = ROOT / "shots" / (sys.argv[2] if len(sys.argv) > 2 else "home.png")
shot.parent.mkdir(exist_ok=True)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    page.screenshot(path=str(shot))
    print("URL final:", page.url)
    print("Titulo:", page.title())
    items = page.eval_on_selector_all(
        "a, button, [role=button], [role=tab], textarea, input",
        """els => els.map(e => ({
            tag: e.tagName.toLowerCase(),
            text: (e.innerText || e.placeholder || e.getAttribute('aria-label') || '').trim().slice(0, 60),
            href: e.getAttribute('href') || ''
        })).filter(x => x.text || x.href)""",
    )
    for it in items[:120]:
        print(f"{it['tag']:9} {it['text']!r:62} {it['href']}")
    ctx.close()
