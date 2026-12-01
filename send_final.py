import asyncio, json, os, sys
from pathlib import Path
from dotenv import load_dotenv
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup
import bot as B
load_dotenv()
chat = json.load(open("owner.json"))
chat = chat.get("chat_id") or chat.get("id") or next(iter(chat.values()))
p = Path(sys.argv[1])
w, h, d = B.probe_video(p)
async def main():
    bot = Bot(os.environ["TELEGRAM_TOKEN"])
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("Gostei ✅", callback_data="test_ok"),
                                InlineKeyboardButton("Nao gostei ❌ (refazer)", callback_data="test_redo")]])
    with open(p, "rb") as fh:
        await bot.send_video(chat, video=fh, caption="Base 3 (costas + frente) - 60 FPS", supports_streaming=True,
                             width=w, height=h, duration=d, reply_markup=kb,
                             read_timeout=300, write_timeout=300, connect_timeout=60)
    print("enviado")
asyncio.run(main())
