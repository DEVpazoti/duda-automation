"""Pos-processamento dos videos com ffmpeg.

Modo simples (bases 1 e 2):  video -> corta o inicio -> 1.10x -> reexporta
Modo duplo   (base 3):       costas (primeiros 3s) + frente (primeiros 5s)
                             -> junta -> corta o inicio -> 1.10x -> reexporta

Tudo em UM unico passe de filtro, para nao recomprimir duas vezes.
Reexportacao: sem metadados (-map_metadata -1), libx264, aac (se houver audio).
"""
import json
import subprocess
from pathlib import Path

SPEED = 1.10
TRIM_START = 0.05   # segundos cortados do inicio (ajuste se precisar)
BACK_SECONDS = 3.0  # trecho usado do video de costas (base 3)
FRONT_SECONDS = 5.0  # trecho usado do video de frente (base 3)
CRF = "14"           # menor = melhor qualidade (14 = quase sem perda visivel)
PRESET = "slow"
# Cor mais viva (calibrado com as fotos de saturacao/sem.jpg -> com.jpg: sat media ~80 -> ~99)
COLOR = "eq=saturation=1.4:contrast=1.11:brightness=0.03"
USE_COLOR = False  # saturacao desligada para todos os videos (mude para True para reativar)
FPS = "60"           # taxa de quadros da saida


def _has_audio(path: Path) -> bool:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries",
         "stream=index", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    return bool(json.loads(out).get("streams"))


def _encode_args(out: Path, audio: bool) -> list[str]:
    args = ["-map_metadata", "-1", "-r", FPS, "-c:v", "libx264", "-crf", CRF,
            "-preset", PRESET, "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    args += ["-c:a", "aac", "-b:a", "192k"] if audio else ["-an"]
    return args + [str(out)]


def _run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou:\n{r.stderr[-1500:]}")


def process_single(src: Path, out: Path, color: bool = True) -> Path:
    """Bases 1 e 2: um video so."""
    audio = _has_audio(src)
    color = color and USE_COLOR
    vf = f"trim=start={TRIM_START},setpts=(PTS-STARTPTS)/{SPEED}" + (f",{COLOR}" if color else "")
    cmd = ["ffmpeg", "-y", "-i", str(src), "-vf", vf]
    if audio:
        cmd += ["-af", f"atrim=start={TRIM_START},asetpts=PTS-STARTPTS,atempo={SPEED}"]
    _run(cmd + _encode_args(out, audio))
    return out


def process_dual(back: Path, front: Path, out: Path, color: bool = True) -> Path:
    color = color and USE_COLOR
    """Base 3: costas (3s) seguido de frente (5s)."""
    audio = _has_audio(back) and _has_audio(front)
    v = (
        f"[0:v]trim=0:{BACK_SECONDS},setpts=PTS-STARTPTS[a];"
        f"[1:v]trim=0:{FRONT_SECONDS},setpts=PTS-STARTPTS[b];"
        f"[a][b]concat=n=2:v=1:a=0[c];"
        f"[c]trim=start={TRIM_START},setpts=(PTS-STARTPTS)/{SPEED}{',' + COLOR if color else ''}[v]"
    )
    cmd = ["ffmpeg", "-y", "-i", str(back), "-i", str(front)]
    if audio:
        a = (
            f";[0:a]atrim=0:{BACK_SECONDS},asetpts=PTS-STARTPTS[x];"
            f"[1:a]atrim=0:{FRONT_SECONDS},asetpts=PTS-STARTPTS[y];"
            f"[x][y]concat=n=2:v=0:a=1[z];"
            f"[z]atrim=start={TRIM_START},asetpts=PTS-STARTPTS,atempo={SPEED}[aout]"
        )
        cmd += ["-filter_complex", v + a, "-map", "[v]", "-map", "[aout]"]
    else:
        cmd += ["-filter_complex", v, "-map", "[v]"]
    _run(cmd + _encode_args(out, audio))
    return out


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3:
        print(process_single(Path(sys.argv[1]), Path(sys.argv[2])))
    elif len(sys.argv) == 4:
        print(process_dual(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
    else:
        print("uso: video_post.py entrada.mp4 saida.mp4\n"
              "     video_post.py costas.mp4 frente.mp4 saida.mp4")
