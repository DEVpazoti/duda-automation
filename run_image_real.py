"""PRIMEIRA GERACAO REAL (autorizada pelo usuario): biquini, base 2, Seedream 5.5 1.5K. Gasta credito."""
import re
import config as C
from magnific import Magnific, SafetyError

C.WORK_DIR.mkdir(exist_ok=True)
md = (C.ROOT / "work" / "rascunhos_prompts.md").read_text(encoding="utf-8")
sec = md.split("## 1) BIQUINI")[1].split("### Kling")[0]
prompt = re.search(r"### Seedream[^\n]*\n(.+?)(?:\n\n|\Z)", sec, re.S).group(1).strip()
base2 = next((C.ROOT / "bases").glob("*base_2*"))
prod = C.ROOT / "work" / "crops" / "biquini_maio_base_2.png"

with Magnific() as m:
    try:
        res = m.generate_image(prompt, [base2, prod], dry_run=False, out_name="biquini_base2_seedream_v2")
        print("RESULTADO:", res)
    except Exception as e:
        m.page.screenshot(path=str(C.WORK_DIR / "falha_imagem_real.png"))
        print("FALHA:", type(e).__name__, str(e)[:900])
