"""Seleciona referencia no modal (imagem e video), testa infinito, duracao.
NUNCA clica em Generate."""
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
S = ROOT / "shots"
dummy = ROOT / "test" / "dummy.png"


def cookies(page):
    for name in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=name)
        if b.count() and b.first.is_visible():
            b.first.click(); break


def pick_model(page, name):
    page.get_by_text("Auto", exact=True).first.click()
    page.wait_for_timeout(1000)
    page.keyboard.type(name, delay=50)
    page.wait_for_timeout(1500)
    page.get_by_text(name, exact=False).last.click()
    page.wait_for_timeout(2000)


def modal_buttons(page):
    return list(dict.fromkeys(page.eval_on_selector_all(
        "[data-cy=advanced-selection-modal] button, [data-cy=advanced-selection-modal] [role=button]",
        "els=>els.map(e=>(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,30)).filter(Boolean)")))


def upload_and_inspect(page, tag):
    with page.expect_file_chooser(timeout=8000) as fc:
        page.get_by_role("button", name="Upload media").click()
    fc.value.set_files(str(dummy))
    page.wait_for_timeout(6000)
    page.screenshot(path=str(S / f"{tag}_modal_after_upload.png"))
    print(f"[{tag}] botoes no modal:", modal_buttons(page))


def close_modal(page):
    page.locator("[data-cy=advanced-selection-modal]").get_by_role("button", name="Close").first.click()
    page.wait_for_timeout(800)


with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()

    # --- IMAGEM: Add -> Upload -> ver como selecionar ---
    page.goto("https://www.magnific.com/app/ai-image-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000); cookies(page)
    pick_model(page, "Seedream 5.5")
    page.get_by_text("Add", exact=True).first.click(); page.wait_for_timeout(1500)
    upload_and_inspect(page, "img")
    # tenta clicar na miniatura recem enviada (aba Uploads)
    page.get_by_text("Uploads", exact=True).first.click(); page.wait_for_timeout(2000)
    page.screenshot(path=str(S / "img_uploads_tab.png"))
    thumbs = page.locator("[data-cy=advanced-selection-modal] img")
    print("[img] miniaturas na aba Uploads:", thumbs.count())
    if thumbs.count():
        thumbs.first.click(); page.wait_for_timeout(1500)
        page.screenshot(path=str(S / "img_thumb_clicked.png"))
        print("[img] apos clicar miniatura, botoes:", modal_buttons(page))
    close_modal(page)
    page.screenshot(path=str(S / "img_refs_after.png"))
    print("[img] referencias:", page.get_by_text("/10").first.inner_text() if page.get_by_text("/10").count() else "?")

    # --- VIDEO: Start image ---
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000); cookies(page)
    pick_model(page, "Kling 2.5")
    page.get_by_text("Start image", exact=True).first.click(); page.wait_for_timeout(1500)
    page.get_by_text("Uploads", exact=True).first.click(); page.wait_for_timeout(2000)
    thumbs = page.locator("[data-cy=advanced-selection-modal] img")
    print("\n[vid] miniaturas em Uploads:", thumbs.count())
    if thumbs.count():
        thumbs.first.click(); page.wait_for_timeout(2000)
    page.screenshot(path=str(S / "vid_after_pick.png"))
    modal_open = page.locator("[data-cy=advanced-selection-modal]").count()
    print("[vid] modal ainda aberto:", modal_open)
    if modal_open:
        close_modal(page)

    # resolucao 720p
    page.get_by_text("1080", exact=True).first.click(); page.wait_for_timeout(700)
    page.get_by_text("720p", exact=False).first.click(); page.wait_for_timeout(1000)
    page.screenshot(path=str(S / "vid_720.png"))
    gen = page.get_by_role("button", name="Generate").first
    print("[vid] Generate (inf OFF, 720p):", repr(gen.inner_text()), "| disabled:", gen.is_disabled())
    # infinito: liga, le, desliga
    inf = page.get_by_text("OFF", exact=True).first
    inf.click(); page.wait_for_timeout(1200)
    page.screenshot(path=str(S / "vid_inf_on.png"))
    print("[vid] Generate (inf ON):", repr(gen.inner_text()))
    page.get_by_text("ON", exact=True).last.click(); page.wait_for_timeout(800)
    print("[vid] infinito restaurado, OFF count:", page.get_by_text("OFF", exact=True).count())
    # duracao
    page.get_by_text('5"', exact=True).first.click(); page.wait_for_timeout(900)
    page.screenshot(path=str(S / "vid_duration.png"))
    ctx.close()
