"""Pipeline de um produto: recorte -> prompts (claude -p) -> Seedream -> Kling -> ffmpeg.
Funcoes SINCRONAS (o bot as chama em thread)."""
import json
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config as C
import video_post
from crop import crop_product, split_front_back
from magnific import Magnific

RULES_FILE = C.ROOT / "regras_prompts.md"
DRAFTS_FILE = C.ROOT / "work" / "rascunhos_prompts.md"
SEEDREAM_BASE_FOR = {1: 1, 2: 2, 3: 3}          # base usada na imagem de cada segmento


CHARACTERS = {"duda": "Duda", "duda_quarto": "Duda (quarto)", "rikelme": "Rikelme"}      # chave -> nome mostrado no bot
NO_COLOR = {"duda_quarto"}                               # cenarios exportados SEM saturacao extra
SINGLE_BASE = {"rikelme"}                                # personagens com uma base so (video unico de 10s)

# Frases/termos FIXOS colocados pelo codigo em todo prompt do personagem (nao dependem do gerador lembrar).
# Rikelme: nada de marca de mamilo na camisa (erro real 2026-11-28, polo branca canelada justa).
# Seedream: so frase POSITIVA, sem citar a marca ("no bumps/dots" fazia o Seedream desenhar justamente isso).
CHAR_LOCKS = {
    "rikelme": {
        "seedream": ("The shirt is made of thick, dense, matte fabric that holds its own smooth shape across his chest, "
                     "so the whole chest area of the shirt looks flat, even and uniform, exactly like the same shirt "
                     "on a store mannequin."),
        "kling": ("The shirt stays thick, matte and perfectly smooth across his chest in every frame, the chest area "
                  "flat and even like on a store mannequin; nothing shows through the fabric."),
        "negative": ("visible nipples, nipple outline, nipples showing through shirt, nipple bumps, protruding nipples, "
                     "pointy chest marks, dots on chest, see-through fabric, sheer fabric, thin translucent fabric, "
                     "wet clinging fabric, fabric clinging to chest"),
    },
}


def max_chars(character: str, kind: str) -> int:
    """Limite de caracteres que o gerador deve respeitar, reservando espaco para a frase fixa do personagem."""
    lock = CHAR_LOCKS.get(character, {}).get(kind, "")
    return C.PROMPT_MAX_CHARS - (len(lock) + 1 if lock else 0)


def apply_locks(character: str, kind: str, text: str) -> str:
    """Acrescenta a frase/termos fixos do personagem (seedream/kling: no fim do prompt; negative: no FIM, que e
    a parte que o fit_negative preserva). Nao duplica se ja estiver la."""
    lock = CHAR_LOCKS.get(character, {}).get(kind)
    if not lock or lock in text:
        return text
    sep = ", " if kind == "negative" else " "
    return f"{text.rstrip().rstrip(',')}{sep}{lock}"


def find_base(n: int, character: str = "duda") -> Path:
    files = sorted((C.ROOT / "bases").iterdir())
    if character in SINGLE_BASE:
        for f in files:
            if f.stem.lower().startswith(character):
                return f
        raise FileNotFoundError(f"Imagem base de {character} nao encontrada em bases/")
    if character == "duda_quarto":                       # cenario quarto: duda_base_v2_<n>
        for f in files:
            if f.stem.lower().startswith("duda_base_v2") and re.search(rf"_{n}$", f.stem):
                return f
        raise FileNotFoundError(f"Imagem v2 (quarto) da base {n} nao encontrada em bases/")
    for f in files:
        if f.stem.lower().startswith("duda") and "_v2" not in f.stem.lower() and re.search(rf"base[_-]?{n}(?!\d)", f.stem, re.I):
            return f
    raise FileNotFoundError(f"Imagem da base {n} nao encontrada em bases/")


def _char_dir(character: str) -> Path:
    return C.ROOT / "personagens" / character


def rules_text(character: str = "duda") -> str:
    """Regras que o gerador le. Os 'aprendizados' ficam de fora (usuario aprovou o video como esta)."""
    if character != "duda":
        return (_char_dir(character) / "regras.md").read_text(encoding="utf-8")
    t = RULES_FILE.read_text(encoding="utf-8")
    return t.split("## Aprendizados do 1o teste real")[0].split("## Conflitos a resolver")[0]


def examples_text(character: str = "duda") -> str:
    f = DRAFTS_FILE if character == "duda" else _char_dir(character) / "exemplos.md"
    return f.read_text(encoding="utf-8")


def base_negative(character: str = "duda") -> str:
    md = examples_text(character)
    m = re.search(r"Negative base[^:]*:\s*(.+?)\n\n", md, re.S)
    return " ".join(m.group(1).split())


def prepare_product(src: Path, dst_dir: Path, name: str) -> Path:
    dst_dir.mkdir(parents=True, exist_ok=True)
    return crop_product(src, dst_dir / f"{name}.png")


def prepare_dress_halves(src: Path, dst_dir: Path):
    """Foto unica com frente (esq.) e costas (dir.) lado a lado."""
    whole = prepare_product(src, dst_dir, "inteiro")
    return split_front_back(whole, dst_dir / "frente.png", dst_dir / "costas.png")


# ---------------------------------------------------------------- prompts via claude -p
def gen_prompts(base: int, product_img: Path, note: str = "", character: str = "duda") -> dict:
    """Pede ao Claude Code (headless, plano do usuario, sem API) os 3 prompts do segmento.
    Retorna {'seedream','kling','negative'} (negative = base + extras do produto)."""
    seconds = C.VIDEO_SECONDS[base][0] if base in (1, 2) else 5
    lim = min(max_chars(character, "seedream"), max_chars(character, "kling"))
    examples = examples_text(character)
    who = CHARACTERS.get(character, character)
    task = f"""Voce gera prompts para um fluxo de video de afiliado TikTok Shop (modelo IA '{who}').
Siga EXATAMENTE as regras abaixo e imite o estilo dos exemplos.

=== REGRAS ===
{rules_text(character)}

=== EXEMPLOS APROVADOS (formato e nivel de detalhe) ===
{examples}

=== TAREFA ===
Olhe a imagem do produto: {product_img}
(use a ferramenta Read para ver a imagem). Imagem base do personagem {who}: BASE {base}.
Duracao do video: {seconds}s. {('Observacao: ' + note) if note else ''}
Descreva a peca com QUANTIDADES exatas e cada detalhe visivel. Ignore modelo, fundo, bolsa e texto da foto.
Cada prompt deve ter NO MAXIMO {lim} caracteres. Sem palavras de corpo (bust, butt, hips).
Responda SOMENTE com um objeto JSON valido, sem markdown, com as chaves:
  "seedream": prompt do Seedream (image 1 = base da modelo, image 2 = produto),
  "kling": prompt do Kling ('acoes primeiro', {seconds}s),
  "negative_extra": itens extras do negative especificos deste produto (string curta, em ingles)."""
    last_err = None
    for _ in range(2):
        r = subprocess.run(
            ["claude", "-p", "--allowedTools", "Read", "--output-format", "text"],
            input=task, capture_output=True, text=True, encoding="utf-8", cwd=str(C.ROOT), timeout=600,
        )
        out = r.stdout.strip()
        m = re.search(r"\{.*\}", out, re.S)
        try:
            data = json.loads(m.group(0))
            for k in ("seedream", "kling", "negative_extra"):
                assert isinstance(data[k], str) and data[k].strip()
            if len(data["seedream"]) > lim or len(data["kling"]) > lim:
                raise ValueError("prompt acima do limite")
            data["seedream"] = apply_locks(character, "seedream", data["seedream"])
            data["kling"] = apply_locks(character, "kling", data["kling"])
            data["negative"] = apply_locks(character, "negative",
                                           f"{base_negative(character)}, {data['negative_extra'].strip()}")
            return data
        except Exception as e:          # tenta de novo uma vez
            last_err = f"{e} | saida: {out[:300]!r} | stderr: {r.stderr[:200]!r}"
    raise RuntimeError(f"Nao consegui gerar prompts validos: {last_err}")


def revise_video_prompts(base: int, seconds: int, kling: str, negative: str, comment: str, image: Path = None,
                         character: str = "duda") -> dict:
    """Refaz o prompt do video levando em conta o comentario do usuario sobre o que deu errado.
    Retorna {'kling','negative'}. Usa claude -p (sem custo de API)."""
    lim = max_chars(character, "kling")
    task = f"""Voce corrige prompts de video Kling 2.5 para um fluxo de afiliado TikTok Shop (modelo IA '{CHARACTERS.get(character, character)}').

=== REGRAS ===
{rules_text(character)}

=== PROMPT KLING USADO NO VIDEO QUE DEU ERRADO ===
{kling}

=== NEGATIVE USADO ===
{negative}

=== O QUE O USUARIO DISSE QUE FICOU ERRADO ===
{comment}

Base da modelo: BASE {base}. Duracao: {seconds}s.{(' Imagem inicial do video: ' + str(image) + ' (use Read para ver).') if image else ''}
Reescreva o prompt Kling corrigindo EXATAMENTE o problema descrito: remova ou reduza a acao que causou o erro
(prefira tirar a acao a suavizar), mantenha o resto, o formato e as regras. Se o erro for giro/virada, NAO peca giro
algum: troque por movimento no lugar (balanco de quadril, mao ajeitando a peca). Acrescente ao negative termos em ingles
que impecam o erro. O prompt tem no MAXIMO {lim} caracteres.
Responda SOMENTE com JSON valido, sem markdown: {{"kling": "...", "negative_extra": "..."}}"""
    last = None
    for _ in range(2):
        r = subprocess.run(["claude", "-p", "--allowedTools", "Read", "--output-format", "text"], input=task,
                           capture_output=True, text=True, encoding="utf-8", cwd=str(C.ROOT), timeout=600)
        out = r.stdout.strip()
        try:
            d = json.loads(re.search(r"\{.*\}", out, re.S).group(0))
            kl = d["kling"].strip()
            lock = CHAR_LOCKS.get(character, {}).get("kling", "")
            if lock:
                kl = kl.replace(lock, "").strip()   # o revisor pode ter copiado a frase: tira e recoloca no fim
            assert kl and len(kl) <= lim
            neg = f"{negative}, {d.get('negative_extra', '').strip()}".rstrip(", ")
            neg_lock = CHAR_LOCKS.get(character, {}).get("negative", "")
            if neg_lock:
                neg = neg.replace(", " + neg_lock, "")   # termos fixos voltam para o FIM (parte preservada)
            return {"kling": apply_locks(character, "kling", kl),
                    "negative": apply_locks(character, "negative", neg)}
        except Exception as e:
            last = f"{e} | {out[:300]!r}"
    raise RuntimeError(f"Nao consegui revisar o prompt: {last}")


def revise_image_prompt(seedream: str, comment: str, image: Path = None, product: Path = None,
                        base: int = 1, character: str = "duda") -> str:
    """Refaz o prompt do Seedream levando em conta o que o usuario disse que esta errado na imagem gerada."""
    who = CHARACTERS.get(character, character)
    lim = max_chars(character, "seedream")
    task = f"""Voce corrige prompts de imagem Seedream para um fluxo de afiliado TikTok Shop (modelo IA '{who}').

=== REGRAS ===
{rules_text(character)}

=== PROMPT SEEDREAM USADO NA IMAGEM QUE O USUARIO REPROVOU ===
{seedream}

=== O QUE O USUARIO DISSE QUE ESTA ERRADO NA IMAGEM ===
{comment}

Base: BASE {base}.{(' Imagem gerada (reprovada): ' + str(image) + ' (use Read para ver).') if image else ''}{(' Foto do produto: ' + str(product) + ' (use Read para ver).') if product else ''}
Reescreva o prompt corrigindo EXATAMENTE o que foi apontado (reforce o detalhe certo do produto, com quantidades exatas,
ou a pose/proporcao/cenario), mantendo a estrutura, as regras e o resto do prompt. Sem palavras de corpo (bust, butt, hips).
Para corrigir algo que NAO deve aparecer, descreva o jeito CERTO (o Seedream nao entende "no X": citar X faz ele desenhar X).
O prompt tem no MAXIMO {lim} caracteres.
Responda SOMENTE com JSON valido, sem markdown: {{"seedream": "..."}}"""
    last = None
    for _ in range(2):
        r = subprocess.run(["claude", "-p", "--allowedTools", "Read", "--output-format", "text"], input=task,
                           capture_output=True, text=True, encoding="utf-8", cwd=str(C.ROOT), timeout=600)
        out = r.stdout.strip()
        try:
            d = json.loads(re.search(r"\{.*\}", out, re.S).group(0))
            sd = d["seedream"].strip()
            lock = CHAR_LOCKS.get(character, {}).get("seedream", "")
            if lock:
                sd = sd.replace(lock, "").strip()   # tira a frase fixa (se o revisor copiou) e recoloca no fim
            assert sd and len(sd) <= lim
            return apply_locks(character, "seedream", sd)
        except Exception as e:
            last = f"{e} | {out[:300]!r}"
    raise RuntimeError(f"Nao consegui revisar o prompt da imagem: {last}")


# ---------------------------------------------------------------- Magnific
# Navegador unico e persistente: abre UMA vez e fica aberto entre as geracoes (nao abre/fecha a cada job).
# O Playwright sync so pode ser usado pela thread que o criou, entao tudo roda em 1 thread dedicada.
_EXEC = ThreadPoolExecutor(max_workers=1, thread_name_prefix="magnific")
_M = None


def _session() -> Magnific:
    global _M
    if _M is not None:
        try:
            if not _M.page.is_closed():
                _M.page.title()             # falha se o navegador foi fechado a mao
                return _M
        except Exception:
            pass
        try:
            _M.__exit__(None, None, None)
        except Exception:
            pass
        _M = None
    _M = Magnific()
    _M.__enter__()
    return _M


def close_browser():
    """Fecha o navegador persistente (use antes de rodar login.py ou outros scripts que usam o perfil)."""
    def _c():
        global _M
        if _M is not None:
            try:
                _M.__exit__(None, None, None)
            finally:
                _M = None
    _EXEC.submit(_c).result()


LAST_CREDITS = {}   # tag -> creditos gastos na geracao (lido no menu da conta, antes/depois)


def make_image(prompt: str, base: int, product_img: Path, tag: str, character: str = "duda") -> Path:
    def _job():
        res = _session().generate_image(prompt, [find_base(base, character), product_img], dry_run=False, out_name=tag)
        LAST_CREDITS[tag] = res.get("creditos")
        return Path(res["arquivo"])
    return _EXEC.submit(_job).result()


def make_video(start_img: Path, prompt: str, negative: str, seconds: int, tag: str) -> Path:
    def _job():
        res = _session().generate_video(start_img, prompt, negative, seconds=seconds, dry_run=False, out_name=tag)
        LAST_CREDITS[tag] = res.get("creditos")
        return Path(res["arquivo"])
    return _EXEC.submit(_job).result()


# ---------------------------------------------------------------- ffmpeg
def finish_single(video: Path, out_name: str, color: bool = True) -> Path:
    C.OUT_DIR.mkdir(exist_ok=True)
    return video_post.process_single(video, C.OUT_DIR / f"{out_name}.mp4", color)


def finish_dual(back: Path, front: Path, out_name: str, color: bool = True) -> Path:
    C.OUT_DIR.mkdir(exist_ok=True)
    return video_post.process_dual(back, front, C.OUT_DIR / f"{out_name}.mp4", color)


def new_job_id() -> str:
    return time.strftime("%m%d_%H%M%S")
