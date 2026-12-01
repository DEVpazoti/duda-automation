"""Refaz SO o video do job 1125_103320 (imagem aprovada), com prompt corrigido, ffmpeg (60fps+saturacao) e envio ao Telegram."""
import asyncio, json, os, time
from pathlib import Path
from dotenv import load_dotenv
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
import config as C, pipeline, bot as B

JID = "1125_103320"
COMMENT = ("Ela girou o corpo demais e ficou completamente de costas para o espelho; nesse momento o corpo, o cabelo e o "
           "celular bugaram e o video parece IA. Nas bases 1 e 2 ela NUNCA pode virar de costas nem girar o corpo: "
           "so pode torcer os ombros uns 20 graus e continuar de frente/3-4 durante TODO o video.")
jp = C.WORK_DIR / f"job_{JID}" / "job.json"
job = json.loads(jp.read_text(encoding="utf-8"))
seg = job["segments"][0]
img = Path(seg["image"]); assert img.exists()

print("revisando o prompt do Kling...", flush=True)
new = pipeline.revise_video_prompts(seg["base"], seg["seconds"], seg["prompts"]["kling"], seg["prompts"]["negative"], COMMENT, img)
seg["prompts"]["kling"], seg["prompts"]["negative"] = new["kling"], new["negative"]
jp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
print("\n--- KLING NOVO ---\n", new["kling"], "\n--- NEGATIVE ---\n", new["negative"], "\n", flush=True)

vid = pipeline.make_video(img, seg["prompts"]["kling"], seg["prompts"]["negative"], seg["seconds"], f"{JID}_main_vid{int(time.time())}")
print("video baixado:", vid, flush=True)
final = pipeline.finish_single(Path(vid), f"{JID}_final_v3")
seg["video"] = str(vid); job["final"] = str(final); job["stage"] = "vid_approve"
jp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
print("final:", final, flush=True)

load_dotenv()
chat = json.load(open("owner.json"))["chat_id"]
w, h, d = B.probe_video(final)
async def send():
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Gostei ✅", callback_data=f"vid_ok:{JID}"),
                                InlineKeyboardButton("Nao gostei ❌ (refazer)", callback_data=f"vid_redo:{JID}")]])
    with open(final, "rb") as fh:
        await Bot(os.environ["TELEGRAM_TOKEN"]).send_video(chat, video=fh, caption="Video pronto (prompt corrigido, sem giro). Gostou?",
            supports_streaming=True, width=w, height=h, duration=d, reply_markup=kb,
            read_timeout=300, write_timeout=300, connect_timeout=60)
asyncio.run(send())
print("ENVIADO", flush=True)
