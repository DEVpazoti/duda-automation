"""Continua um job de onde parou (so o que falta): gera videos sem arquivo, junta no ffmpeg e envia ao Telegram.
uso: continuar_job.py <jid> [<indice_do_segmento>=<arquivo.mp4> ...]"""
import asyncio, json, os, sys, time
from pathlib import Path
from dotenv import load_dotenv
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
import config as C, pipeline, bot as B

JID = sys.argv[1]
jp = C.WORK_DIR / f"job_{JID}" / "job.json"
job = json.loads(jp.read_text(encoding="utf-8"))
for a in sys.argv[2:]:
    i, f = a.split("=", 1); job["segments"][int(i)]["video"] = str(C.WORK_DIR / f)
save = lambda: jp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
save()
vids = []
for i, seg in enumerate(job["segments"]):
    if seg.get("video") and Path(seg["video"]).exists():
        print(f"segmento {i} ({seg['kind']}): video ja pronto", flush=True); vids.append(seg["video"]); continue
    print(f"segmento {i} ({seg['kind']}): gerando video...", flush=True)
    seg["video"] = str(pipeline.make_video(Path(seg["image"]), seg["prompts"]["kling"], seg["prompts"]["negative"],
                                           seg["seconds"], f"{JID}_{seg['kind']}_vid{int(time.time())}"))
    save(); vids.append(seg["video"])
color = job.get("character") not in pipeline.NO_COLOR
print("ffmpeg (saturacao:", color, ")", flush=True)
final = (pipeline.finish_single(Path(vids[0]), f"{JID}_final", color) if len(vids) == 1
         else pipeline.finish_dual(Path(vids[0]), Path(vids[1]), f"{JID}_final", color))
job["final"] = str(final); job["stage"] = "vid_approve"; save()
load_dotenv(); chat = json.load(open("owner.json"))["chat_id"]; w, h, d = B.probe_video(Path(final))
async def send():
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Gostei ✅", callback_data=f"vid_ok:{JID}"),
                                InlineKeyboardButton("Nao gostei ❌ (refazer)", callback_data=f"vid_redo:{JID}")]])
    with open(final, "rb") as fh:
        await Bot(os.environ["TELEGRAM_TOKEN"]).send_video(chat, video=fh, caption="Video pronto. Gostou?", supports_streaming=True,
            width=w, height=h, duration=d, reply_markup=kb, read_timeout=300, write_timeout=300, connect_timeout=60)
asyncio.run(send()); print("ENVIADO", flush=True)
