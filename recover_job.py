"""Recupera o video de um job cujo bot morreu no meio da espera: baixa o card mais novo do projeto, processa e envia."""
import asyncio, json, os, re, sys, hashlib
from pathlib import Path
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
import config as C, pipeline, bot as B

JID = sys.argv[1]
jp = C.WORK_DIR / f"job_{JID}" / "job.json"
job = json.loads(jp.read_text(encoding="utf-8"))
SEG = int(sys.argv[2]) if len(sys.argv) > 2 else len(job["segments"]) - 1
seg = job["segments"][SEG]
expect = seg["prompts"]["kling"][:40]
out = C.WORK_DIR / f"{JID}_{seg['kind']}_vid_recuperado.mp4"
with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(str(C.PROFILE_DIR), headless=False, viewport={"width": 1400, "height": 900}, accept_downloads=True)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://www.magnific.com/app/ai-video-generator", wait_until="domcontentloaded")
    page.wait_for_timeout(8000)
    for n in ("Allow All", "Reject All"):
        b = page.get_by_role("button", name=n)
        if b.count() and b.first.is_visible():
            b.first.click(); break
    print("projeto ativo:", page.evaluate("""() => { const c=[...document.querySelectorAll('*')].filter(e=>e.children.length===0&&e.textContent.trim()).map(e=>[e.getBoundingClientRect(),e.textContent.trim()]).filter(([r,t])=>r.y<60&&r.x>105&&r.x<300&&r.width>0); return c.length?c[0][1]:null }"""))
    page.evaluate("() => { for (const e of document.querySelectorAll('*')) if (e.scrollTop > 0) e.scrollTop = 0; window.scrollTo(0,0); }")
    page.wait_for_timeout(2000)
    imgs = page.locator("img"); target, by = None, 1e9
    for k in range(min(imgs.count(), 60)):
        bb = imgs.nth(k).bounding_box()
        if bb and bb["x"] > 420 and bb["width"] > 150 and bb["height"] > 150 and bb["y"] < by:
            target, by = imgs.nth(k), bb["y"]
    assert target is not None, "nenhum card no historico"
    target.click(); page.wait_for_timeout(4000)
    body = page.locator("body").inner_text()
    dur = page.locator("video").first.evaluate("v => v.duration") if page.locator("video").count() else None
    print("prompt confere:", expect in body, "| duracao:", dur)
    mp4 = page.get_by_role("button", name=re.compile(r"^MP4\b"))
    assert mp4.count() and expect in body and dur and dur > 1, "conferencia falhou"
    with page.expect_download(timeout=120000) as d:
        mp4.first.click()
    d.value.save_as(str(out))
    ctx.close()
print("baixado:", out, out.stat().st_size)
seg["video"] = str(out)
vids = [s_["video"] for s_ in job["segments"]]
assert all(v and Path(v).exists() for v in vids), f"faltam videos: {vids}"
final = (pipeline.finish_single(Path(vids[0]), f"{JID}_final") if len(vids) == 1
         else pipeline.finish_dual(Path(vids[0]), Path(vids[1]), f"{JID}_final"))
job["final"] = str(final); job["stage"] = "vid_approve"
jp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
load_dotenv(); chat = json.load(open("owner.json"))["chat_id"]; w, h, d = B.probe_video(final)
async def send():
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Gostei ✅", callback_data=f"vid_ok:{JID}"),
                                InlineKeyboardButton("Nao gostei ❌ (refazer)", callback_data=f"vid_redo:{JID}")]])
    with open(final, "rb") as fh:
        await Bot(os.environ["TELEGRAM_TOKEN"]).send_video(chat, video=fh, caption="Video pronto (recuperado). Gostou?", supports_streaming=True,
            width=w, height=h, duration=d, reply_markup=kb, read_timeout=300, write_timeout=300, connect_timeout=60)
asyncio.run(send()); print("ENVIADO")
