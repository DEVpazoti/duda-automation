"""Configuracao central. O robo CONFERE estes valores na tela antes de clicar em Generate
e aborta (avisando no Telegram) se algo estiver diferente."""
from pathlib import Path

ROOT = Path(__file__).parent
PROFILE_DIR = ROOT / "profile"          # sessao logada do Magnific
WORK_DIR = ROOT / "work"                # arquivos temporarios por produto
OUT_DIR = ROOT / "output"               # videos finais

# --- Seedream (imagem) ---
PROJECT_NAME = "Videos-Automatico"   # projeto do Magnific onde tudo e gerado
IMAGE_MODEL = "Seedream 5.5"
IMAGE_RESOLUTION = "1.5K"               # decidido pelo usuario (2K custa 40 creditos)
IMAGE_ASPECT = "9:16"
IMAGE_COUNT = 1

# --- Kling (video) ---
VIDEO_MODEL = "Kling 2.5"
VIDEO_RESOLUTION = "720p"               # unico ilimitado no plano (1080p gasta credito)
VIDEO_UNLIMITED_MODE = True             # botao infinito ON = "Relax mode" (sem credito)
VIDEO_COUNT = 1
# bases 1 e 2: 1 video de 10s | base 3: 2 videos de 5s (costas + frente)
VIDEO_SECONDS = {1: [10], 2: [10], 3: [5, 5]}

IMAGE_MAX_CREDITS = 45                  # trava: aborta se o custo lido na tela for maior

# --- Espera ---
POLL_SECONDS = 20
VIDEO_TIMEOUT_MIN = 30                  # fila Relax leva ~10 min, as vezes mais

# --- Limites ---
PROMPT_MAX_CHARS = 2490
