"""Mapeamento completo. NUNCA clica em Generate."""
from pathlib import Path
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parent
S = ROOT / "shots"
S.mkdir(exist_ok=True)
dummy = ROOT / "test" / "dummy.png"
dummy.parent.mkdir(exist_ok=True)
im = Image.new("RGB", (720, 1280), (200, 180, 160))
ImageDraw.Draw(im).text((40, 40), "TESTE", fill=(0, 0, 0))
im.save(dummy)


def dump(page, label):
    ctrls = page.eval_on_selector_all(
        "button, textarea, input, [role=switch]",
        "els => els.filter(e=>e.offsetParent!==null).map(e=>(e.innerText||e.placeholder||e.getAttribute('aria-label')||'').trim().replace(/\\n+/g,' | ').slice(0,40)).filter(Boolean)",
    )
    print(f"\n[{label}] controles visiveis:", list(dict.fromkeys(ctrls))[:60])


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


with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        str(ROOT / "profile"), headless=False, viewport={"width": 1400, "height": 900}
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()

    # ---------- IMAGEM / SEEDREAM ----------
    page.goto("https://www.magnific.com/app/ai-image-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000); cookies(page)
    pick_model(page, "Seedream 5.5")
    page.screenshot(path=str(S / "i_seedream.png")); dump(page, "seedream")

    # referencias: abre o "Add" e tenta o upload por file chooser
    try:
        with page.expect_file_chooser(timeout=6000) as fc:
            page.get_by_text("Add", exact=True).first.click()
        fc.value.set_files(str(dummy))
        print("Add abriu file chooser direto")
    except Exception:
        page.wait_for_timeout(1500)
        page.screenshot(path=str(S / "i_add_dialog.png"))
        print("Add abriu dialogo (ver i_add_dialog.png)")
        try:
            with page.expect_file_chooser(timeout=8000) as fc:
                page.get_by_role("button", name="Upload media").click()
            fc.value.set_files(str(dummy))
            print("upload via 'Upload media' OK")
        except Exception as e:
            print("upload falhou:", str(e)[:120])
    page.wait_for_timeout(5000)
    page.screenshot(path=str(S / "i_after_upload.png")); dump(page, "apos upload")
    # fecha qualquer modal aberto
    for _ in range(3):
        page.keyboard.press("Escape"); page.wait_for_timeout(500)
    page.screenshot(path=str(S / "i_after_close.png"))

    # proporcao e resolucao (so abre e fecha)
    for label in ("Auto", "2K"):
        loc = page.get_by_text(label, exact=True)
        for i in range(loc.count()):
            bb = loc.nth(i).bounding_box()
            if bb and 560 < bb["y"] < 720 and bb["x"] < 400:
                loc.nth(i).click(); page.wait_for_timeout(900)
                page.screenshot(path=str(S / f"i_menu_{label}.png"))
                print(f"menu {label}:", page.eval_on_selector_all(
                    "[role=option],[role=menuitem],[role=radio],[role=menuitemradio]",
                    "els=>els.map(e=>(e.innerText||'').trim())"))
                page.keyboard.press("Escape"); page.wait_for_timeout(400)
                break

    # ---------- VIDEO / KLING ----------
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(6000); cookies(page)
    pick_model(page, "Kling 2.5")
    try:
        with page.expect_file_chooser(timeout=6000) as fc:
            page.get_by_text("Start image", exact=True).first.click()
        fc.value.set_files(str(dummy))
        print("\nStart image: file chooser direto OK")
    except Exception:
        page.wait_for_timeout(1500)
        page.screenshot(path=str(S / "v_start_dialog.png"))
        print("\nStart image abriu dialogo (ver v_start_dialog.png)")
    page.wait_for_timeout(4000)
    page.screenshot(path=str(S / "v_after_start.png")); dump(page, "video apos start")

    # resolucao 720p e botao infinito (liga, observa o Generate, desliga)
    page.get_by_text("1080", exact=True).first.click(); page.wait_for_timeout(700)
    page.get_by_text("720p", exact=False).first.click(); page.wait_for_timeout(1000)
    gen = page.get_by_role("button", name="Generate").first
    print("Generate (inf OFF):", repr(gen.inner_text()), "disabled:", gen.is_disabled())
    page.get_by_text("OFF", exact=True).first.click(); page.wait_for_timeout(1200)
    page.screenshot(path=str(S / "v_inf_on.png"))
    print("Generate (inf ON):", repr(gen.inner_text()), "| toggle agora:",
          page.get_by_text("ON", exact=True).count(), "ON /", page.get_by_text("OFF", exact=True).count(), "OFF")
    # volta ao estado original
    t = page.get_by_text("ON", exact=True)
    for i in range(t.count()):
        bb = t.nth(i).bounding_box()
        if bb and bb["x"] < 200 and bb["y"] > 600:
            t.nth(i).click(); break
    page.wait_for_timeout(800)
    print("toggle restaurado:", page.get_by_text("OFF", exact=True).count(), "OFF")

    # duracao
    d = page.get_by_text('5"', exact=True).first
    d.click(); page.wait_for_timeout(900)
    page.screenshot(path=str(S / "v_duration.png"))
    print("duracao opcoes:", page.eval_on_selector_all(
        "[role=option],[role=menuitem],[role=radio],[role=menuitemradio]",
        "els=>els.map(e=>(e.innerText||'').trim())"))
    page.keyboard.press("Escape")

    # ---------- RESULTADO: card de uma criacao existente (leitura) ----------
    card = page.locator("video").first
    if card.count():
        card.hover(); page.wait_for_timeout(1200)
        page.screenshot(path=str(S / "v_card_hover.png"))
        print("\nvideo src:", (card.get_attribute("src") or "")[:120])
    ctx.close()
