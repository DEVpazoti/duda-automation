from magnific import Magnific
import config as C
URL = "https://www.magnific.com/app/ai-image-generator"
with Magnific() as m:
    m._open(URL)
    print("inicio:", m._project_name())
    # forca outro projeto ativo
    m.page.mouse.click(190, 38); m._pause(2500)
    m.page.get_by_text("Personal project", exact=True).last.click(); m._pause(2500)
    m.page.goto(URL, wait_until="domcontentloaded"); m._pause(6000)
    print("forcado:", m._project_name())
    m._open(URL)
    print("depois do ensure_project:", m._project_name())
