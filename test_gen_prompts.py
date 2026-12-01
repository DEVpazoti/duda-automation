import json, time
from pathlib import Path
import pipeline, config as C

t = time.time()
d = pipeline.gen_prompts(1, C.ROOT / "work" / "crops" / "macaquinho_base-1.png")
print(f"[{int(time.time()-t)}s] seedream: {len(d['seedream'])} chars | kling: {len(d['kling'])} chars | negative: {len(d['negative'])} chars")
print("\n--- SEEDREAM ---\n", d["seedream"])
print("\n--- KLING ---\n", d["kling"])
print("\n--- NEGATIVE EXTRA ---\n", d["negative_extra"])
Path(C.ROOT / "work" / "gen_macaquinho.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
