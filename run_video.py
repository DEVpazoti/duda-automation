"""Video do biquini (base 2, 10s). Uso: run_video.py dry | real"""
import re, sys
import config as C
from magnific import Magnific

mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
C.WORK_DIR.mkdir(exist_ok=True)
md = (C.ROOT / "work" / "rascunhos_prompts.md").read_text(encoding="utf-8")

# negative base (topo do arquivo) + extras do produto
base_neg = re.search(r"Negative base[^:]*:\s*(.+?)\n\n", md, re.S).group(1)
base_neg = " ".join(base_neg.split())
sec = md.split("## 1) BIQUINI")[1].split("\n## 2)")[0]
kling = sec.split("### Kling")[1]
prompt = kling.split("\n", 1)[1].split("\nNegative:")[0].strip()
extra = re.search(r"Negative: \(base\) \+ (.+)", kling).group(1).strip()
negative = f"{base_neg}, {extra}"
print(f"prompt: {len(prompt)} chars | negative: {len(negative)} chars")

start = C.WORK_DIR / "biquini_base2_seedream_v2.png"
with Magnific() as m:
    try:
        res = m.generate_video(start, prompt, negative, seconds=10,
                               dry_run=(mode != "real"), out_name="biquini_base2_kling")
        print("RESULTADO:", res)
    except Exception as e:
        m.page.screenshot(path=str(C.WORK_DIR / "falha_video.png"))
        print("FALHA:", type(e).__name__, str(e)[:900])
