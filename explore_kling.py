"""Seleciona o modelo Kling 2.5 no gerador de video e lista os controles.
NAO clica em Generate."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
shots = ROOT / "shots"
shots.mkdir(exist_ok=True)

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000)
    # fecha banner de cookies se existir
    for name in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=name)
        if b.count() and b.first.is_visible():
            b.first.click()
            break
    page.get_by_text("Auto", exact=True).first.click()
    page.wait_for_timeout(1500)
    page.screenshot(path=str(shots / "video_models.png"))
    opts = page.eval_on_selector_all(
        "[role=option], [role=menuitem], [role=listbox] *, li",
        "els => els.map(e => (e.innerText||'').trim().replace(/\\n+/g,' | ').slice(0,90)).filter(Boolean)",
    )
    print("OPCOES DO MODELO:")
    for o in dict.fromkeys(opts):
        print("  -", o)
    # busca "Kling 2.5" dentro do painel de modelos
    page.keyboard.type("Kling 2.5", delay=60)
    page.wait_for_timeout(1500)
    page.screenshot(path=str(shots / "video_search.png"))
    # resultado dentro do painel (x > 400 evita a etiqueta do historico)
    cands = page.get_by_text("Kling 2.5", exact=False)
    print("candidatos:", cands.count())
    for i in range(cands.count()):
        print(i, cands.nth(i).bounding_box())
    k = cands.last
    if cands.count():
        k.click()
        page.wait_for_timeout(2500)
        page.screenshot(path=str(shots / "video_kling25.png"))
        ctrls = page.eval_on_selector_all(
            "button, textarea, input, [role=switch], [role=radio]",
            "els => els.map(e => (e.innerText||e.placeholder||e.getAttribute('aria-label')||'').trim().slice(0,50)).filter(Boolean)",
        )
        print("CONTROLES COM KLING 2.5:", list(dict.fromkeys(ctrls)))
    ctx.close()
