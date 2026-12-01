"""Baixa o MP4 do card mais novo do historico de video (projeto Videos-Automatico). uso: baixar_topo.py saida.mp4"""
import re, sys
import config as C
from magnific import Magnific
URL = "https://www.magnific.com/app/ai-video-generator"
out = C.WORK_DIR / sys.argv[1]
with Magnific() as m:
    m._open(URL)                      # abre e garante o projeto Videos-Automatico
    print("projeto ativo:", m._project_name())
    assert m._project_name() == C.PROJECT_NAME
    src, im = m._top_card()
    assert im is not None, "historico vazio"
    im.click(); m._pause(4000)
    page = m.page
    dur = page.locator("video").first.evaluate("v => v.duration") if page.locator("video").count() else None
    mp4 = page.get_by_role("button", name=re.compile(r"^MP4\b"))
    print("duracao:", dur, "| botao MP4:", mp4.count())
    assert mp4.count() and dur and dur > 1
    with page.expect_download(timeout=120000) as d:
        mp4.first.click()
    d.value.save_as(str(out))
print("salvo:", out, out.stat().st_size)
