"""Reconstroi o job 1124_144233 (pijama vermelho, base 2) a partir do disco e valida o video em TESTE SECO."""
import json
from pathlib import Path
import config as C
import pipeline
from magnific import Magnific

JID = "1124_144233"
prod = C.WORK_DIR / f"job_{JID}" / "produto_0_recorte.png"
img = C.WORK_DIR / f"{JID}_main_img1.png"
assert prod.exists() and img.exists()

print("gerando prompts (claude -p, sem custo de API)...")
prompts = pipeline.gen_prompts(2, prod)
print(f"seedream {len(prompts['seedream'])} | kling {len(prompts['kling'])} | negative {len(prompts['negative'])}")

job = {"id": JID, "stage": "error", "base": 2,
       "segments": [{"kind": "main", "base": 2, "seconds": 10, "product": str(prod), "image": str(img),
                     "prompts": prompts, "tries": 1}]}
p = C.WORK_DIR / f"job_{JID}" / "job.json"
p.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
print("job salvo:", p)

print("\nTESTE SECO do video (nao clica em Generate)...")
with Magnific() as m:
    try:
        res = m.generate_video(img, prompts["kling"], prompts["negative"], 10, dry_run=True)
        print("RESULTADO:", res)
    except Exception as e:
        m.page.screenshot(path=str(C.WORK_DIR / "falha_video_estado.png"))
        print("FALHA:", type(e).__name__, str(e)[:500])
