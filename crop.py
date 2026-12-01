"""Recorta o print da loja: remove barras pretas, contador e legenda; fica so a foto.
Detecta o maior bloco vertical de linhas com conteudo (nao pretas)."""
from pathlib import Path
import numpy as np
from PIL import Image

DARK = 25          # pixel <= isso conta como "preto"
ROW_FRACTION = 0.5  # linha so conta como foto se > 50% dos pixels nao forem pretos


def crop_product(src: Path, dst: Path) -> Path:
    im = Image.open(src).convert("RGB")
    a = np.asarray(im)
    lit = (a.max(axis=2) > DARK).mean(axis=1) > ROW_FRACTION  # por linha
    # maior sequencia continua de linhas "com foto"
    best, cur, start, best_rng = 0, 0, 0, (0, 0)
    for i, v in enumerate(lit):
        if v:
            if cur == 0:
                start = i
            cur += 1
            if cur > best:
                best, best_rng = cur, (start, i + 1)
        else:
            cur = 0
    top, bottom = best_rng
    out = im.crop((0, top, im.width, bottom))
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.save(dst, quality=95)
    enhance(dst)
    return dst


def enhance(path: Path, min_long_side: int = 1280) -> Path:
    """Amplia (Lanczos) e afina de leve. Nao inventa detalhe, mas da mais pixels ao Seedream."""
    from PIL import ImageFilter
    im = Image.open(path).convert("RGB")
    long_side = max(im.size)
    if long_side < min_long_side:
        k = min_long_side / long_side
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
    im.save(path, quality=97)
    return path


def split_front_back(src: Path, front_dst: Path, back_dst: Path,
                     front_end: float = 0.60, back_start: float = 0.555) -> tuple[Path, Path]:
    """Para fotos com frente (esquerda) e costas (direita) lado a lado.
    A divisao NAO e no meio: as modelos nao ocupam metades iguais e se sobrepoem um pouco.
    front_end / back_start sao fracoes da largura (ajustaveis por produto)."""
    im = Image.open(src)
    W = im.width
    im.crop((0, 0, round(W * front_end), im.height)).save(front_dst, quality=95)
    im.crop((round(W * back_start), 0, W, im.height)).save(back_dst, quality=95)
    enhance(front_dst)
    enhance(back_dst)
    return front_dst, back_dst


if __name__ == "__main__":
    import sys
    for f in sys.argv[1:]:
        p = Path(f)
        out = crop_product(p, Path("work/crops") / (p.stem + ".png"))
        print(p.name, "->", out, Image.open(out).size)
