"""Bot do Telegram: /gerar -> base -> produto -> imagem (aprovar/refazer) -> video -> ffmpeg -> aprovar/refazer.
So atende o dono (primeiro a mandar /start). Uma geracao no Magnific por vez."""
import asyncio
import shutil
import json
import logging
import os
import time
import traceback
from pathlib import Path

from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import NetworkError
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

import config as C
import pipeline

load_dotenv(C.ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)   # nao grava cada requisicao (a URL contem o token do bot)
log = logging.getLogger("bot")

OWNER_FILE = C.ROOT / "owner.json"
LOCK = asyncio.Lock()          # uma geracao no Magnific por vez


def owner_id():
    try:
        return json.loads(OWNER_FILE.read_text())["chat_id"]
    except Exception:
        return None


def persist(job):
    """Grava o estado da tarefa em disco: um reinicio do bot nao faz perder imagem aprovada nem prompts."""
    if not job or "id" not in job:
        return
    p = C.WORK_DIR / f"job_{job['id']}" / "job.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(job, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def load_latest_job():
    files = sorted(C.WORK_DIR.glob("job_*/job.json"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None
    job = json.loads(files[-1].read_text(encoding="utf-8"))
    for seg in job.get("segments", []):
        for k in ("product", "image", "video"):
            if seg.get(k):
                seg[k] = Path(seg[k])
    if job.get("final"):
        job["final"] = Path(job["final"])
    return job


def kb(*rows):
    return InlineKeyboardMarkup([[InlineKeyboardButton(t, callback_data=d) for t, d in row] for row in rows])


def is_owner(update: Update) -> bool:
    oid = owner_id()
    return oid is not None and update.effective_chat is not None and update.effective_chat.id == oid


# ------------------------------------------------------------------ comandos
async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    oid = owner_id()
    if oid is None:
        OWNER_FILE.write_text(json.dumps({"chat_id": update.effective_chat.id}))
        await update.message.reply_text("Pronto, voce e o dono deste bot. Use /gerar para criar um video.")
    elif update.effective_chat.id == oid:
        await update.message.reply_text("Ola! Use /gerar para criar um video.")
    # outros usuarios: ignorados em silencio


async def cmd_gerar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    ctx.chat_data["job"] = {"id": pipeline.new_job_id(), "stage": "await_char"}
    await update.message.reply_text(
        "Qual personagem?",
        reply_markup=kb([("Duda 👩", "char:duda"), ("Rikelme 👨", "char:rikelme")]),
    )


async def cmd_retomar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Retoma a ultima tarefa do disco, de onde parou, SEM refazer o que ja foi aprovado."""
    if not is_owner(update):
        return
    job = load_latest_job()
    if not job:
        await update.message.reply_text("Nao ha tarefa salva. Use /gerar.")
        return
    ctx.chat_data["job"] = job
    segs = job.get("segments", [])
    todo_img = next((i for i, s in enumerate(segs) if not (s.get("image") and Path(s["image"]).exists())), None)
    if todo_img is None and segs:
        job["stage"] = "error"
        done = [s for s in segs if s.get("video") and Path(s["video"]).exists()]
        if job.get("final") and Path(job["final"]).exists():
            msg, btn = "o video final ja esta pronto. Toque para reenviar (nada sera gerado de novo).", "Reenviar o video 📤"
        elif len(done) == len(segs):
            msg, btn = ("o(s) video(s) do Magnific ja foram baixados. Falta so o ffmpeg e o envio "
                        "(nada sera gerado de novo)."), "Finalizar o video ▶️"
        elif done:
            msg, btn = f"{len(done)} de {len(segs)} videos ja baixados. Falta gerar o restante.", "Gerar o que falta ▶️"
        else:
            msg, btn = "imagem(ns) aprovada(s) ja prontas. Falta so o video.", "Gerar o video ▶️"
        await update.message.reply_text(f"Tarefa {job['id']} (base {job.get('base')}): {msg}",
                                        reply_markup=kb([(btn, f"retry:{job['id']}:vid")]))
    elif todo_img is not None and segs and segs[todo_img].get("product"):
        await update.message.reply_text(
            f"Tarefa {job['id']}: falta a imagem {todo_img + 1}.",
            reply_markup=kb([("Gerar a imagem 🖼️", f"retry:{job['id']}:img{todo_img}")]))
    else:
        await update.message.reply_text("A tarefa salva esta no comeco. Use /gerar.")


async def cmd_cancelar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if is_owner(update):
        ctx.chat_data.pop("job", None)
        await update.message.reply_text("Cancelado. (Se uma geracao ja estava rodando no Magnific, ela termina la.)")


async def cmd_testar(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Testa SO a etapa final: manda um video pronto com Gostei / Nao gostei."""
    if not is_owner(update):
        return
    vids = sorted(C.OUT_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime)
    if not vids:
        await update.message.reply_text("Nenhum video em output/ ainda.")
        return
    f = vids[-1]   # o mais recente
    await send_video(ctx, update.effective_chat.id, f, f"Teste da etapa final ({f.name}).\nGostou deste video?",
                     kb([("Gostei ✅", "test_ok"), ("Nao gostei ❌ (refazer)", "test_redo")]))


# ------------------------------------------------------------------ envio
def probe_video(path: Path):
    """(largura, altura, duracao_s) do arquivo. O Telegram precisa disso para nao montar o player em 1:1."""
    import subprocess
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    return int(s["width"]), int(s["height"]), int(round(float(s["duration"])))


async def send_video(ctx, chat_id, path: Path, caption: str, markup=None):
    w, h, dur = probe_video(path)

    async def _send():
        with open(path, "rb") as fh:
            return await ctx.bot.send_video(chat_id, video=fh, caption=caption, supports_streaming=True,
                                            width=w, height=h, duration=dur,
                                            reply_markup=markup, read_timeout=300, write_timeout=300, connect_timeout=60)
    await tg_retry(_send)


READY_DIR = C.ROOT / "roupas_prontas"


async def cmd_pronta(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """/pronta [1|2] [arquivo]: usa uma imagem feita por voce (pasta roupas_prontas) como imagem APROVADA do segmento
    (1 = costas/primeira, 2 = frente/segunda) e segue o fluxo (proxima foto ou videos)."""
    if not is_owner(update):
        return
    job = load_latest_job()
    if not job:
        await update.message.reply_text("Nao ha tarefa salva. Use /gerar.")
        return
    args = ctx.args or []
    segs = job["segments"]
    idx = None
    if args and args[0] in ("1", "2"):
        idx = int(args[0]) - 1
        args = args[1:]
    if idx is None:
        idx = next((i for i, sg in enumerate(segs) if not (sg.get("image") and Path(sg["image"]).exists())), 0)
        if job.get("stage") in ("img_approve", "await_comment_img"):
            idx = int(job.get("redo_idx", idx)) if job.get("stage") == "await_comment_img" else                 max((i for i, sg in enumerate(segs) if sg.get("image")), default=idx)
    if idx >= len(segs):
        await update.message.reply_text("Esse segmento nao existe nesta tarefa.")
        return
    files = [f for f in READY_DIR.glob("*") if f.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
    if args:
        files = [f for f in files if args[0].lower() in f.name.lower()]
    if not files:
        await update.message.reply_text(f"Nao achei imagem em {READY_DIR}.")
        return
    src = max(files, key=lambda f: f.stat().st_mtime)
    dest = C.WORK_DIR / f"{job['id']}_{segs[idx]['kind']}_pronta{src.suffix.lower()}"
    shutil.copyfile(src, dest)
    segs[idx]["image"] = dest
    ctx.chat_data["job"] = job
    if idx + 1 < len(segs) and not (segs[idx + 1].get("image") and Path(segs[idx + 1]["image"]).exists()):
        job["stage"] = "await_photo2"
        persist(job)
        await update.message.reply_text(f"Usando {src.name} como imagem de {segs[idx]['kind']}. "
                                        "Agora mande a foto da FRENTE do produto.")
    else:
        job["stage"] = "busy"
        persist(job)
        await update.message.reply_text(f"Usando {src.name} como imagem de {segs[idx]['kind']}. Indo para os videos...")
        ctx.application.create_task(run_videos(ctx, update.effective_chat.id, job))


async def tg_retry(send, tries: int = 4):
    """Repete um envio ao Telegram se a rede falhar (timeout/conexao). Espera 3s, 6s, 12s entre tentativas."""
    for k in range(tries):
        try:
            return await send()
        except NetworkError as e:            # TimedOut e subclasse de NetworkError
            if k == tries - 1:
                raise
            log.warning("Telegram falhou (%s), tentando de novo em %ss...", type(e).__name__, 3 * 2 ** k)
            await asyncio.sleep(3 * 2 ** k)


async def say(ctx, chat_id, text, markup=None):
    try:
        await tg_retry(lambda: ctx.bot.send_message(chat_id, text, reply_markup=markup))
    except NetworkError:
        if markup is not None:               # mensagem com botoes e importante: propaga o erro
            raise
        log.warning("mensagem de status nao enviada (rede): %s", text[:60])   # status: nao derruba a etapa


# ------------------------------------------------------------------ entrada de fotos
async def on_photo(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    job = ctx.chat_data.get("job")
    if not job or job.get("stage") not in ("await_photo1", "await_photo2"):
        job = load_latest_job()                      # bot reiniciado / etapa mudada por /pronta
        if job and job.get("stage") in ("await_photo1", "await_photo2"):
            ctx.chat_data["job"] = job
    if not job or job.get("stage") not in ("await_photo1", "await_photo2"):
        await update.message.reply_text("Use /gerar primeiro.")
        return
    msg = update.message
    tg_file = await (msg.photo[-1].get_file() if msg.photo else msg.document.get_file())
    jdir = C.WORK_DIR / f"job_{job['id']}"
    jdir.mkdir(parents=True, exist_ok=True)
    idx = 0 if job["stage"] == "await_photo1" else 1
    raw = jdir / f"produto_{idx}.jpg"
    await tg_file.download_to_drive(str(raw))
    seg = job["segments"][idx]
    seg["product"] = await asyncio.to_thread(pipeline.prepare_product, raw, jdir, f"produto_{idx}_recorte")
    job["stage"] = "busy"
    persist(job)
    ctx.application.create_task(run_image(ctx, update.effective_chat.id, job, idx))


# ------------------------------------------------------------------ botoes
async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    try:
        await _on_button(update, ctx)
    finally:
        persist(ctx.chat_data.get("job"))


async def _on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    try:
        await q.answer()
    except Exception:          # botao antigo ("Query is too old"): ainda assim executa a acao
        pass
    if not is_owner(update):
        return
    chat_id = update.effective_chat.id
    data = q.data
    job = ctx.chat_data.get("job")
    if not job:                               # bot reiniciado/tarefa feita fora do bot: recupera do disco
        job = load_latest_job()
        if job:
            ctx.chat_data["job"] = job

    if data == "test_ok":
        await q.edit_message_reply_markup(None)
        await say(ctx, chat_id, "Perfeito, finalizado! ✅ (teste)")
        return
    if data == "test_redo":
        await q.edit_message_reply_markup(None)
        await say(ctx, chat_id, "Entendido: no fluxo real eu refaria o video agora. (teste)")
        return

    if data.startswith("char:"):
        if not job or job.get("stage") != "await_char":
            return
        char = data.split(":")[1]
        if char == "duda":                           # a Duda tem 2 cenarios: provador (antigo) e quarto (novo)
            job["stage"] = "await_scene"
            await q.edit_message_text("Personagem: Duda.")
            await say(ctx, chat_id, "Qual cenario?", kb([("Provador 🪞", "scene:duda"), ("Quarto 🛏️", "scene:duda_quarto")]))
            return
        await q.edit_message_text(f"Personagem: {pipeline.CHARACTERS.get(char, char)}.")
        await _start_character(ctx, chat_id, job, char)
        return

    if data.startswith("scene:"):
        if not job or job.get("stage") != "await_scene":
            return
        char = data.split(":")[1]
        await q.edit_message_text(f"Cenario: {'Quarto' if char == 'duda_quarto' else 'Provador'}.")
        await _start_character(ctx, chat_id, job, char)
        return

    if data.startswith("base:"):
        if not job or job.get("stage") != "await_base":
            return
        base = int(data.split(":")[1])
        job["base"] = base
        job["segments"] = ([{"kind": "costas", "base": 3, "seconds": 5}, {"kind": "frente", "base": 1, "seconds": 5}]
                           if base == 3 else [{"kind": "main", "base": base, "seconds": C.VIDEO_SECONDS[base][0]}])
        job["stage"] = "await_photo1"
        await q.edit_message_text(f"Base {base} escolhida.")
        await say(ctx, chat_id, "Mande a foto das COSTAS do produto." if base == 3
                  else "Mande o print do produto (de frente).")
        return

    if not job:
        return
    kind, jid, idx = (data.split(":") + ["", ""])[:3]
    if jid != job["id"]:
        await q.edit_message_reply_markup(None)
        return
    try:
        await q.edit_message_reply_markup(None)
    except Exception:
        pass

    if kind == "retry":                      # repete SO a etapa que falhou
        job["stage"] = "busy"
        if idx == "vid":
            await say(ctx, chat_id, "Tentando o video de novo (a imagem aprovada e mantida)...")
            ctx.application.create_task(run_videos(ctx, chat_id, job))
        else:
            n = int(idx.replace("img", "") or 0)
            ctx.application.create_task(run_image(ctx, chat_id, job, n, redo=True))
        return
    idx = int(idx) if idx != "" else 0

    if kind == "img_ok":
        if idx + 1 < len(job["segments"]):
            job["stage"] = "await_photo2"
            await say(ctx, chat_id, "Imagem aprovada. Agora mande a foto da FRENTE do produto.")
        else:
            job["stage"] = "busy"
            ctx.application.create_task(run_videos(ctx, chat_id, job))
    elif kind == "img_redo":
        job["stage"] = "await_comment_img"
        job["redo_idx"] = idx
        persist(job)
        await say(ctx, chat_id,
                  "O que precisa arrumar na imagem? Escreva em uma mensagem (ex.: \"o laco esta no lugar errado, sao 2 e nao 3\"). "
                  "Vou usar isso para corrigir o prompt e gerar de novo.",
                  kb([("Refazer sem comentario", f"img_redo_now:{job['id']}:{idx}")]))
    elif kind == "img_redo_now":
        job["stage"] = "busy"
        ctx.application.create_task(start_image_redo(ctx, chat_id, job, idx, ""))
    elif kind == "vid_ok":
        job["stage"] = "done"
        await say(ctx, chat_id, f"Finalizado! ✅ Arquivo salvo em:\n{job['final']}")
    elif kind == "vid_redo":
        job["stage"] = "await_comment"
        persist(job)
        await say(ctx, chat_id,
                  "O que ficou errado no video? Escreva em uma mensagem (ex.: \"ela virou de costas e a cabeca bugou\"). "
                  "Vou usar isso para corrigir o prompt. A imagem aprovada continua a mesma.",
                  kb([("Refazer sem comentario", f"vid_redo_now:{job['id']}")]))
    elif kind == "vid_redo_now":
        await start_video_redo(ctx, chat_id, job, "")


async def _start_character(ctx, chat_id, job, char):
    job["character"] = char
    if char in pipeline.SINGLE_BASE:             # uma base so: video unico de 10s
        job["base"] = 1
        job["segments"] = [{"kind": "main", "base": 1, "seconds": C.VIDEO_SECONDS[1][0]}]
        job["stage"] = "await_photo1"
        await say(ctx, chat_id, "Mande o print do produto (roupa).")
    else:
        job["stage"] = "await_base"
        await say(ctx, chat_id, "Qual imagem base?",
                  kb([("1 - de frente", "base:1")], [("2 - meio de costas", "base:2")], [("3 - de costas", "base:3")]))


async def start_video_redo(ctx, chat_id, job, comment: str):
    job["stage"] = "busy"
    persist(job)

    async def _go():
        if comment:
            await say(ctx, chat_id, "🧠 Corrigindo o prompt do video com o seu comentario...")
            for seg in job["segments"]:
                new = await asyncio.to_thread(
                    pipeline.revise_video_prompts, seg["base"], seg["seconds"], seg["prompts"]["kling"],
                    seg["prompts"]["negative"], comment, Path(seg["image"]), job.get("character", "duda"))
                seg["prompts"]["kling"], seg["prompts"]["negative"] = new["kling"], new["negative"]
        for seg in job["segments"]:
            seg.pop("video", None)           # "nao gostei": regera os videos (as imagens ficam)
        await say(ctx, chat_id, "Ok, refazendo o video (mesma imagem aprovada)...")
        await run_videos(ctx, chat_id, job)
    await guarded(ctx, chat_id, job, _go(), retry="vid")


async def start_image_redo(ctx, chat_id, job, idx, comment: str):
    job["stage"] = "busy"
    persist(job)

    async def _go():
        seg = job["segments"][idx]
        if comment:
            await say(ctx, chat_id, "🧠 Corrigindo o prompt da imagem com o seu comentario...")
            seg["prompts"]["seedream"] = await asyncio.to_thread(
                pipeline.revise_image_prompt, seg["prompts"]["seedream"], comment,
                Path(seg["image"]) if seg.get("image") else None, Path(seg["product"]), seg["base"],
                job.get("character", "duda"))
            persist(job)
        await run_image(ctx, chat_id, job, idx, redo=True)
    await guarded(ctx, chat_id, job, _go(), retry=f"img{idx}")


async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update):
        return
    job = ctx.chat_data.get("job")
    if not job or job.get("stage") not in ("await_comment", "await_comment_img"):
        job = load_latest_job()                      # depois de reiniciar o bot o chat_data fica vazio
        if job:
            ctx.chat_data["job"] = job
    if not job:
        return
    text = update.message.text.strip()
    if job.get("stage") == "await_comment":
        ctx.application.create_task(start_video_redo(ctx, update.effective_chat.id, job, text))
    elif job.get("stage") == "await_comment_img":
        ctx.application.create_task(start_image_redo(ctx, update.effective_chat.id, job, int(job.get("redo_idx", 0)), text))


# ------------------------------------------------------------------ etapas (rodam em segundo plano)
async def guarded(ctx, chat_id, job, coro, retry: str):
    """retry = 'vid' ou 'img<N>': o botao 'Tentar de novo' repete SO essa etapa (nao refaz imagem aprovada)."""
    try:
        await coro
    except Exception as e:
        log.error("falha: %s", traceback.format_exc())
        job["stage"] = "error"
        persist(job)
        await say(ctx, chat_id,
                  f"❌ Erro: {type(e).__name__}: {str(e)[:700]}\n\n"
                  "O que ja foi aprovado fica guardado: nada sera refeito alem desta etapa.",
                  kb([("Tentar de novo 🔄", f"retry:{job['id']}:{retry}")]))
    finally:
        persist(job)


def cred_txt(n, what="nesta geracao"):
    if n is None:
        return "💳 Creditos gastos: nao consegui ler"
    return f"💳 Creditos gastos {what}: {n}"


async def run_image(ctx, chat_id, job, idx, redo=False):
    async def _go():
        seg = job["segments"][idx]
        if "prompts" not in seg:
            await say(ctx, chat_id, "🧠 Gerando os prompts do produto...")
            seg["prompts"] = await asyncio.to_thread(pipeline.gen_prompts, seg["base"], seg["product"], "", job.get("character", "duda"))
        seg["tries"] = seg.get("tries", 0) + 1
        await say(ctx, chat_id, f"🖼️ Gerando a imagem (Seedream 1.5K){' - nova tentativa' if redo else ''}... ~1 min")
        tag = f"{job['id']}_{seg['kind']}_img{seg['tries']}"
        async with LOCK:
            seg["image"] = await asyncio.to_thread(
                pipeline.make_image, seg["prompts"]["seedream"], seg["base"], seg["product"],
                tag, job.get("character", "duda"))
        seg["cred_img"] = pipeline.LAST_CREDITS.get(tag)
        job["stage"] = "img_approve"

        async def _send():
            with open(seg["image"], "rb") as fh:
                return await ctx.bot.send_photo(chat_id, photo=fh, caption=f"Imagem ({seg['kind']}). Aprova?\n{cred_txt(seg.get('cred_img'))}",
                                                reply_markup=kb([("Aprovar ✅", f"img_ok:{job['id']}:{idx}"),
                                                                 ("Refazer 🔄", f"img_redo:{job['id']}:{idx}")]),
                                                read_timeout=120, write_timeout=120, connect_timeout=60)
        await tg_retry(_send)
    await guarded(ctx, chat_id, job, _go(), retry=f"img{idx}")


async def run_videos(ctx, chat_id, job):
    async def _go():
        vids = []
        for i, seg in enumerate(job["segments"]):
            if seg.get("video") and Path(seg["video"]).exists():
                vids.append(seg["video"])       # ja gerado (ex.: retry depois de falha no 2o video): nao refaz
                continue
            await say(ctx, chat_id, f"🎬 Gerando o video {i + 1}/{len(job['segments'])} "
                                    f"({seg['seconds']}s, Kling 2.5, sem credito). Leva uns 10 minutos...")
            tag = f"{job['id']}_{seg['kind']}_vid{int(time.time())}"
            async with LOCK:
                seg["video"] = await asyncio.to_thread(
                    pipeline.make_video, seg["image"], seg["prompts"]["kling"], seg["prompts"]["negative"],
                    seg["seconds"], tag)
            seg["cred_vid"] = pipeline.LAST_CREDITS.get(tag)
            vids.append(seg["video"])
        await say(ctx, chat_id, "🎞️ Processando no ffmpeg (1.10x, corte do inicio, reexportacao)...")
        name = f"{job['id']}_final"
        if len(vids) == 1:
            job["final"] = await asyncio.to_thread(pipeline.finish_single, vids[0], name, job.get("character") not in pipeline.NO_COLOR)
        else:
            job["final"] = await asyncio.to_thread(pipeline.finish_dual, vids[0], vids[1], name, job.get("character") not in pipeline.NO_COLOR)
        job["stage"] = "vid_approve"
        cv = [s_.get("cred_vid") for s_ in job["segments"]]
        tot = None if any(c is None for c in cv) else sum(cv)
        await send_video(ctx, chat_id, job["final"], f"Video pronto. Gostou?\n{cred_txt(tot, 'no(s) video(s)')}",
                         kb([("Gostei ✅", f"vid_ok:{job['id']}"), ("Nao gostei ❌ (refazer)", f"vid_redo:{job['id']}")]))
    await guarded(ctx, chat_id, job, _go(), retry="vid")


def main():
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_TOKEN ausente no .env")
    C.WORK_DIR.mkdir(exist_ok=True)
    C.OUT_DIR.mkdir(exist_ok=True)
    app = (Application.builder().token(token)
           .connect_timeout(30).read_timeout(30).write_timeout(30).pool_timeout(30)   # padrao (5s) e curto demais
           .get_updates_connect_timeout(30).get_updates_read_timeout(30)
           .build())
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("gerar", cmd_gerar))
    app.add_handler(CommandHandler("cancelar", cmd_cancelar))
    app.add_handler(CommandHandler("testar", cmd_testar))
    app.add_handler(CommandHandler("retomar", cmd_retomar))
    app.add_handler(CommandHandler("pronta", cmd_pronta))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    log.info("Bot no ar. Dono atual: %s", owner_id())
    app.run_polling()


if __name__ == "__main__":
    main()
