"""Teste SECO da geracao de imagem (biquini, base 2). Nao clica em Generate."""
import re
from pathlib import Path
import config as C
from magnific import Magnific

C.WORK_DIR.mkdir(exist_ok=True)
md = (C.ROOT / "work" / "rascunhos_prompts.md").read_text(encoding="utf-8")
sec = md.split("## 1) BIQUINI")[1].split("### Kling")[0]
prompt = re.search(r"### Seedream[^\n]*\n(.+?)(?:\n\n|\Z)", sec, re.S).group(1).strip()
print("prompt:", len(prompt), "caracteres")

base2 = next((C.ROOT / "bases").glob("*base_2*"))
prod = C.ROOT / "work" / "crops" / "biquini_maio_base_2.png"
print("refs:", base2.name, "+", prod.name)

with Magnific() as m:
    try:
        res = m.generate_image(prompt, [base2, prod], dry_run=True)
        print("RESULTADO:", res)
    except Exception as e:
        m.page.screenshot(path=str(C.WORK_DIR / "falha_imagem.png"))
        print("FALHA:", type(e).__name__, str(e)[:900])
        print("modal aberto:", m._modal_open(), "| refs:", m.ref_count())
        print("textareas:", m.page.eval_on_selector_all(
            "textarea", "els=>els.map(e=>({ph:e.placeholder, vis:e.offsetParent!==null, w:e.offsetWidth}))"))
