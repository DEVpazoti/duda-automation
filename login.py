"""Abre o Magnific com um perfil persistente para voce fazer login manualmente.
A sessao fica salva em ./profile e e reutilizada pelos outros scripts.
Feche a janela quando terminar de logar."""
from pathlib import Path
from playwright.sync_api import sync_playwright

PROFILE = Path(__file__).parent / "profile"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(PROFILE), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app")
    print("Faca login no navegador. Quando terminar, feche a janela.")
    try:
        page.wait_for_event("close", timeout=0)
    except Exception:
        pass
    ctx.close()
