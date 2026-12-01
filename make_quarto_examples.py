"""Gera personagens/duda_quarto/exemplos.md a partir dos rascunhos aprovados da Duda (provador), adaptando ao quarto."""
import re
from pathlib import Path

root = Path(__file__).parent
t = (root / "work" / "rascunhos_prompts.md").read_text(encoding="utf-8")

ROOM = ("bedroom, phone, jewelry, nails, hair and flip-flops as image 1. Same bedroom as image 1, nothing moved or changed: "
        "white wall, beige bedside table with the framed sea picture, the burgundy vase and the small candle, white quilted "
        "bedding on the left, dark panel on the right, wooden floor, same warm soft light.")
t = t.replace("Same woman, pose, framing, fitting room, phone, jewelry, nails, hair and flip-flops as image 1.",
              "Same woman, pose, framing, " + ROOM)
t = t.replace("Same side view seen from behind as image 1, do not rotate her.", "Same side view as image 1, do not rotate her.")
t = t.replace("Use image 2 only as a clothing reference;",
              "True fabric color as in image 2 despite the warm indoor light. Use image 2 only as a clothing reference;")
t = t.replace("fitting room", "bedroom")
t = t.replace("she steps a little closer to the mirror", "she takes ONE small step closer to the mirror")
t = t.replace("she walks a little closer to the mirror", "she takes ONE small step closer to the mirror")
t = re.sub(r"she turns about \d+ degrees toward the mirror to show the front of the shorts with the bow",
           "she only twists her shoulders about 20 degrees, never turning her body, to show the shorts with the bow", t)
t = t.replace("No digital zoom, the camera only changes when she walks.",
              "No digital zoom, the camera only changes when she takes the small step. The bedroom, the bed, the table, the picture and "
              "every object stay exactly as in the image, nothing moves or changes, the light stays the same.")
t = t.replace("No digital zoom, camera still.",
              "No digital zoom, camera still. The bedroom, the bed, the table, the picture and every object stay exactly as in the image, "
              "nothing moves or changes, the light stays the same.")

# negative base: acrescenta travas de cenario
EXTRA = ("furniture moving, objects changing, objects appearing, objects disappearing, bed changing, bedding wrinkling differently, "
         "picture frame changing, vase moving, candle changing, wall changing, background morphing, background warping, lighting changing, "
         "flickering light, door opening, sitting on the bed, leaning on the bed, touching the furniture, walking away")
t = re.sub(r"(Negative base \(todos os Klings\):.*?)(\n\n)", lambda m: m.group(1).rstrip() + ", " + EXTRA + m.group(2), t, count=1, flags=re.S)
t = t.replace("# Rascunhos de prompts para revisao (NADA foi gerado no Magnific)",
              "# Exemplos e negative base — Duda no QUARTO (adaptado dos exemplos aprovados do provador)")
(root / "personagens" / "duda_quarto" / "exemplos.md").write_text(t, encoding="utf-8")
print("ok", len(t), "chars;", "fitting room" in t, "| quarto:", t.count("bedroom"))
