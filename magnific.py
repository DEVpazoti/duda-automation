"""Robo do Magnific (Playwright, sessao logada em ./profile).

SEGURANCA: generate_*() so clica em "Generate" se dry_run=False.
Antes de gerar, conferimos modelo/resolucao/modo na tela e abortamos se diferente.
Ritmo humano, uma geracao por vez, sem contornar limite nenhum.
"""
import re
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, Page

import config as C

MODAL = "[data-cy=advanced-selection-modal]"
IMG_URL = "https://www.magnific.com/app/ai-image-generator"
VID_URL = "https://www.magnific.com/app/ai-video-generator"


class SafetyError(RuntimeError):
    """Configuracao na tela difere da esperada: nada foi gerado."""


class Magnific:
    def __enter__(self):
        self._pw = sync_playwright().start()
        self.ctx = self._pw.chromium.launch_persistent_context(
            str(C.PROFILE_DIR), headless=False, viewport={"width": 1400, "height": 900},
            accept_downloads=True,
        )
        self.page: Page = self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()
        return self

    def __exit__(self, *exc):
        self.ctx.close()
        self._pw.stop()

    # ---------------- utilidades ----------------
    def _pause(self, ms=700):
        self.page.wait_for_timeout(ms)

    def _kill_popups(self):
        """Remove pop-ups de marketing (Braze, ex.: "Up to 62% off or gift credits") que ficam na frente
        e bloqueiam os cliques. Erro real 2026-11-29: imagem gerada e nao baixada por causa disso."""
        try:
            n = self.page.evaluate("""() => { let n = 0;
                for (const e of document.querySelectorAll('.ab-iam-root, .ab-page-blocker, .ab-in-app-message'))
                    { e.remove(); n++; }
                return n; }""")
            if n:
                print(f"[popup] removido(s): {n}")
            nn = self.page.get_by_role("button", name=re.compile(r"^\s*Not now\s*$", re.I))
            for k in range(nn.count()):
                if nn.nth(k).is_visible():
                    nn.nth(k).click()
                    print("[popup] 'Credit usage' fechado (Not now)")
                    self._pause(600)
                    break
        except Exception:
            pass

    def credits_spent(self):
        """Creditos ja gastos no plano ("Spent 31,680" no menu da conta). None se nao der para ler.
        So le (abre e fecha o menu); nao clica em nada que gaste credito."""
        try:
            # erro real 2026-11-30: com o visualizador da imagem/video aberto, o clique no menu da conta esperava
            # 30s (timeout) a cada leitura e o bot ficava lento. Fecha o visualizador e usa timeout curto.
            self.page.keyboard.press("Escape")
            self._pause(500)
            self._kill_popups()
            btn = None
            for b in self.page.get_by_role("button", name="Account menu").all():
                if b.is_visible():
                    btn = b
            if btn is None:
                return None
            btn.click(timeout=5000)
            self._pause(1500)
            txt = self.page.locator("body").inner_text()
            self.page.keyboard.press("Escape")
            self._pause(600)
            m = re.search(r"Spent\s*([\d.,]+)", txt)
            return int(re.sub(r"[.,]", "", m.group(1))) if m else None
        except Exception as e:
            print("[creditos] nao consegui ler:", str(e)[:80])
            try:
                self.page.keyboard.press("Escape")
            except Exception:
                pass
            return None

    def _limit_modal(self) -> bool:
        """Aviso "You've reached your generation limit" (fila do modo sem credito cheia) visivel?"""
        try:
            el = self.page.get_by_text(re.compile(r"reached your generation limit", re.I))
            return el.count() > 0 and el.first.is_visible()
        except Exception:
            return False

    def _close_modal(self):
        """Fecha um aviso/modal sem clicar em nada dele (Escape)."""
        try:
            self.page.keyboard.press("Escape")
            self._pause(800)
            if self._limit_modal():                      # Escape nao fechou: clica no X (botao SEM texto) do dialogo
                for bt in self.page.locator("[role=dialog] button").all():
                    if bt.is_visible() and not (bt.inner_text() or "").strip():
                        bt.click()
                        self._pause(800)
                        break
        except Exception:
            pass

    def _gen_started(self, before_src) -> bool:
        """True se apareceu um card novo no topo (status Queued/Generating ou miniatura nova)."""
        st = self.page.evaluate("""() => [...document.querySelectorAll('*')].some(e => e.children.length === 0
            && /^(Queued|Generating|In queue|Processing)/i.test((e.textContent||'').trim())
            && e.getBoundingClientRect().x > 420 && e.getBoundingClientRect().y > 100
            && e.getBoundingClientRect().y < 320)""")
        if st:
            return True
        src, _ = self._top_card()
        return bool(src and src != before_src)

    def _cookies(self):
        self._kill_popups()
        for name in ("Allow All", "Reject All"):
            b = self.page.get_by_role("button", name=name)
            if b.count() and b.first.is_visible():
                b.first.click()
                self._pause(500)
                return

    def _open(self, url):
        self.page.goto(url, wait_until="domcontentloaded")
        self.page.wait_for_timeout(6000)
        self._cookies()
        if "login" in self.page.url or "sign" in self.page.url:
            raise SafetyError("Sessao expirada: rode login.py de novo.")
        if self.page.get_by_text("Sign up", exact=True).count() and self.page.get_by_text("Log in", exact=True).count():
            self.page.screenshot(path=str(C.WORK_DIR / "falha_login.png"))
            raise SafetyError("Magnific DESLOGADO (aparece 'Log in / Sign up'). Faca login na janela do navegador "
                              "(ou rode login.py com o bot desligado) e tente de novo. Nada foi gerado.")
        self.ensure_project(url)

    def _project_name(self):
        """Nome do projeto ativo (cabecalho no canto superior esquerdo)."""
        return self.page.evaluate("""() => {
            const c = [...document.querySelectorAll('*')].filter(e => e.children.length === 0 && e.textContent.trim())
                .map(e => [e.getBoundingClientRect(), e.textContent.trim()])
                .filter(([r, t]) => r.y < 60 && r.x > 105 && r.x < 300 && r.width > 0);
            return c.length ? c[0][1] : null; }""")

    def ensure_project(self, back_url):
        """Garante que o projeto ativo e C.PROJECT_NAME (senao troca). Aborta se nao conseguir."""
        want = getattr(C, "PROJECT_NAME", None)
        if not want:
            return
        if self._project_name() == want:
            return
        print(f"[projeto] ativo: {self._project_name()!r} -> trocando para {want!r}")
        self.page.mouse.click(190, 38)                 # abre o seletor de projetos
        self._pause(2500)
        # a lista de projetos as vezes demora a carregar (erro real 2026-11-29: tela "Projects" com a coluna vazia
        # depois que o usuario usou o Magnific em paralelo e o projeto ativo virou "Personal project").
        # Espera ate ~30s; na metade clica no "Projects" do topo (abre a lista completa).
        row = None
        for tent in range(15):
            dropdown = self.page.get_by_text("Select a project", exact=True)
            in_dropdown = dropdown.count() and dropdown.first.is_visible()
            cands = self.page.get_by_text(want, exact=True)
            for k in range(cands.count()):
                el = cands.nth(k)
                try:
                    bb = el.bounding_box()
                    vis = el.is_visible()
                except Exception:
                    continue
                if not (bb and vis):
                    continue
                if in_dropdown and bb["x"] < 420 and 60 < bb["y"] < 420:          # menu suspenso
                    row = el
                    break
                if not in_dropdown and bb["y"] > 80:                               # tela "Projects" (lateral ou grade)
                    row = el
                    break
            if row is not None:
                break
            if tent == 6:
                bc = self.page.get_by_text("Projects", exact=True)
                if bc.count() and bc.first.is_visible():
                    print("[projeto] lista vazia -> abrindo a tela Projects")
                    bc.first.click()
            self._pause(2000)
        if row is None:
            self.page.screenshot(path=str(C.WORK_DIR / "falha_projeto.png"))
            raise SafetyError(f"Projeto {want!r} nao encontrado na lista: nada gerado.")
        row.click()
        self._pause(2500)
        self.page.goto(back_url, wait_until="domcontentloaded")
        self._pause(6000)
        self._cookies()
        if self._project_name() != want:
            raise SafetyError(f"Nao consegui ativar o projeto {want!r} (ativo: {self._project_name()!r}): nada gerado.")
        print(f"[projeto] ativo agora: {want!r}")

    def _panel_buttons(self, y_min, y_max):
        """Botoes do painel esquerdo (x<410) dentro de uma faixa vertical, ordenados por x."""
        out = []
        loc = self.page.locator("button")
        for i in range(loc.count()):
            b = loc.nth(i)
            try:
                bb = b.bounding_box()
            except Exception:
                continue
            if bb and bb["x"] < 410 and y_min <= bb["y"] <= y_max and b.is_visible():
                out.append((bb["x"], b))
        return [b for _, b in sorted(out, key=lambda t: t[0])]

    def _option_row(self):
        """Linha de opcoes (quantidade/aspecto/resolucao), localizada pelo botao 'Fewer ...'.
        A altura muda conforme entram referencias, entao NAO usamos posicao fixa."""
        y = self._stepper_y()
        row = self._panel_buttons(y - 22, y + 22)   # [-] [+] aspecto resolucao ...
        if len(row) < 3:
            raise SafetyError(f"Linha de opcoes incompleta: {[b.inner_text() for b in row]}")
        return row, row[0]                           # row[0] = botao "-"

    def _stepper_y(self) -> float:
        """Altura (y) do numero da quantidade: folha so com digitos, no painel esquerdo, abaixo do prompt."""
        y = self.page.evaluate("""() => {
            const c = [...document.querySelectorAll('*')].filter(e => e.children.length === 0
                && /^\\d+$/.test((e.textContent||'').trim()))
                .map(e => e.getBoundingClientRect())
                .filter(r => r.x > 88 && r.x < 410 && r.y > 450 && r.width > 0);   // x>88 exclui a barra lateral
            return c.length ? c[0].y : null; }""")
        if y is None:
            raise SafetyError("Numero da quantidade nao encontrado.")
        return y

    def _stepper_value(self, fewer=None) -> int:
        y = self._stepper_y()
        v = self.page.evaluate("""(y) => {
            const c = [...document.querySelectorAll('*')].filter(e => e.children.length === 0
                && /^\\d+$/.test((e.textContent||'').trim())
                && Math.abs(e.getBoundingClientRect().y - y) < 14
                && e.getBoundingClientRect().x > 88 && e.getBoundingClientRect().x < 410);
            return c.length ? parseInt(c[0].textContent.trim()) : -1; }""", y)
        return v

    def _set_count(self, n: int):
        _, fewer = self._option_row()
        for _ in range(6):
            if self._stepper_value(fewer) <= n:
                break
            fewer.click()
            self._pause(300)
        if self._stepper_value(fewer) != n:
            raise SafetyError(f"Nao consegui fixar quantidade={n}")

    def _model_button(self):
        lab = self.page.locator('button[aria-label^="Model"]')          # layout novo: aria-label "Model: <nome>"
        if lab.count() and lab.first.is_visible():
            return lab.first
        btns = []
        for lo, hi in ((140, 200), (235, 285)):          # layout novo da aba Image (y~162) e layout antigo
            btns = [b for b in self._panel_buttons(lo, hi) if b.inner_text().strip()]
            if btns:
                break
        if not btns:
            raise SafetyError("Seletor de modelo nao encontrado.")
        return btns[0]

    def _scroll_top(self):
        self.page.evaluate("""() => { for (const e of document.querySelectorAll('*'))
            if (e.scrollTop > 0) e.scrollTop = 0; window.scrollTo(0, 0); }""")
        self._pause(500)

    def current_model(self) -> str:
        self._scroll_top()   # o painel rola com prompt longo e o seletor sai da tela
        return self._model_button().inner_text().strip()

    def ensure_model(self, name: str):
        if name.lower() in self.current_model().lower():
            return
        last = ""
        for attempt in range(3):
            self.page.keyboard.press("Escape")
            self._pause(600)
            self._model_button().click()
            self._pause(1500)
            # so a caixa VISIVEL do seletor (existe outra "Search..." escondida no aviso de cookies)
            box = None
            for el in self.page.get_by_placeholder(re.compile(r"Search", re.I)).all():
                try:
                    if el.is_visible() and "cookie" not in (el.get_attribute("aria-label") or "").lower():
                        box = el
                        break
                except Exception:
                    continue
            if box is not None:
                box.click()
                box.fill(name)
            else:
                self.page.keyboard.type(name, delay=50)
            # linha de resultado do seletor: botao VISIVEL cujo texto comeca com o nome (ex.: "Kling 2.5Free gens").
            # (o nome acessivel nem sempre comeca com o texto; e nao ha fim de palavra entre "2.5" e "Free")
            res = self.page.locator("button:visible").filter(has_text=re.compile(rf"^\s*{re.escape(name)}"))
            try:
                res.first.wait_for(state="visible", timeout=8000)
                self._pause(800)
                res.first.click()
            except Exception:
                last = "linha de resultado nao apareceu"
                continue
            self._pause(2000)
            if name.lower() in self.current_model().lower():
                return
            last = f"atual: {self.current_model()}"
        self.page.screenshot(path=str(C.WORK_DIR / "falha_modelo.png"))
        raise SafetyError(f"Nao consegui selecionar {name}; {last}")

    def _modal_open(self):
        return self.page.locator(MODAL).count() > 0

    def _close_modal(self):
        if self._modal_open():
            self.page.locator(MODAL).get_by_role("button", name="Close").first.click()
            self._pause(800)

    # ---------------- referencias ----------------
    def ref_count(self) -> int:
        t = self.page.get_by_text(re.compile(r"^\d+/\d+$"))
        if t.count():
            return int(t.first.inner_text().split("/")[0])
        return self.page.get_by_text(re.compile(r"^@img\d+$")).count()   # layout novo: chips @img1, @img2...

    def add_reference_image(self, path: Path):
        """Image tab: Add -> Upload media -> aba Uploads -> miniatura mais recente -> Add."""
        before = self.ref_count()
        t = self.page.get_by_text("Add", exact=True)
        if t.count():
            t.first.click()
        else:                                           # layout novo: botao "+" com aria-label "Add" no painel
            self.page.locator('button[aria-label="Add"]').first.click()
        self._pause(1500)
        with self.page.expect_file_chooser(timeout=10000) as fc:
            self.page.get_by_role("button", name="Upload media").click()
        fc.value.set_files(str(path))
        self._pause(7000)
        # o upload ja cai na bandeja da direita (1/10); "Add" so confirma. NAO clicar em miniaturas.
        self.page.locator(MODAL).get_by_role("button", name="Add", exact=True).click()
        self._pause(2000)
        self._close_modal()
        after = self.ref_count()
        if after != before + 1:
            raise SafetyError(f"Referencia nao entrou ({before} -> {after}).")

    def set_start_image(self, path: Path):
        """Video tab: Start image -> Upload media -> Uploads -> mais recente -> Add."""
        tile = self.page.get_by_text("Start image", exact=False)
        if tile.count():
            tile.first.click()
        else:                                           # layout novo: tile "Start" (botao por tras tem pointer-events:none)
            self.page.get_by_text("Start", exact=True).first.click()
        self._pause(1500)
        with self.page.expect_file_chooser(timeout=10000) as fc:
            self.page.get_by_role("button", name="Upload media").click()
        fc.value.set_files(str(path))
        self._pause(7000)
        self.page.locator(MODAL).get_by_role("button", name="Add", exact=True).click()
        self._pause(2500)
        self._close_modal()

    # ---------------- prompt ----------------
    @staticmethod
    def fit_negative(neg: str, limit: int = 1950) -> str:
        """O negative prompt do Magnific aceita ~2000 caracteres (acima disso o Generate trava). Tira termos
        repetidos e, se ainda passar, corta os primeiros termos (o fim, mais especifico, fica)."""
        seen, out = set(), []
        for t in (x.strip() for x in neg.split(",")):
            if t and t.lower() not in seen:
                seen.add(t.lower()); out.append(t)
        while out and len(", ".join(out)) > limit:
            out.pop(0)   # mantem o fim: sao os termos especificos do produto/comentario
        return ", ".join(out)

    def set_prompt(self, text: str, negative: str | None = None):
        if len(text) > C.PROMPT_MAX_CHARS:
            raise SafetyError(f"Prompt com {len(text)} caracteres (max {C.PROMPT_MAX_CHARS}).")
        # o prompt principal e um editor rico (contenteditable), nao um textarea
        ed = self.page.locator("[contenteditable=true]:visible").first
        ed.click()
        self.page.keyboard.press("Control+A")
        self.page.keyboard.press("Delete")
        self.page.keyboard.insert_text(text)
        self._pause(600)
        got = ed.inner_text().strip()
        if len(got) < len(text) * 0.95:
            raise SafetyError(f"Prompt nao foi inserido por inteiro ({len(got)}/{len(text)}).")
        if negative is not None:
            # com o modo infinito ligado o botao some; o icone "-" na caixa do prompt abre o negative
            btn = self.page.get_by_role("button", name="Negative prompt")
            if btn.count():
                btn.first.click()
            else:
                raise SafetyError("Botao do negative prompt nao localizado (icone '-'): mapear.")
            self._pause(800)
            self.page.get_by_placeholder("Enter a negative prompt").fill(self.fit_negative(negative))

    # ---------------- opcoes: imagem ----------------
    def _new_img_layout(self) -> bool:
        return self.page.locator('button[aria-label^="Number of images"]').count() > 0

    def _new_img_buttons(self):
        """Layout novo: [xN] [aspecto] [resolucao] [transparente] na mesma linha (y do botao xN)."""
        cnt = self.page.locator('button[aria-label^="Number of images"]').first
        y = cnt.bounding_box()["y"]
        return cnt, self._panel_buttons(y - 15, y + 15)

    def _configure_image_new(self):
        cnt, row = self._new_img_buttons()
        if (cnt.get_attribute("aria-label") or "").strip() != f"Number of images: {C.IMAGE_COUNT}":
            cnt.click(); self._pause(800)
            self.page.get_by_role("button", name=f"x{C.IMAGE_COUNT}", exact=True).first.click()
            self._pause(800)
        _, row = self._new_img_buttons()
        if C.IMAGE_RESOLUTION not in row[2].inner_text():
            row[2].click(); self._pause(800)
            self.page.get_by_text(C.IMAGE_RESOLUTION, exact=True).last.click()
            self._pause(800)
        _, row = self._new_img_buttons()
        if C.IMAGE_ASPECT not in row[1].inner_text():
            row[1].click(); self._pause(900)
            for el in self.page.get_by_text(C.IMAGE_ASPECT, exact=True).all():   # a opcao do menu (x<540), nao a etiqueta do historico
                bb = el.bounding_box()
                if bb and bb["x"] < 540 and el.is_visible():
                    el.click(); break
            else:
                raise SafetyError("Opcao de proporcao nao encontrada.")
            self._pause(800)
            self.page.keyboard.press("Escape")
            self._pause(500)
        if C.IMAGE_ASPECT not in self._new_img_buttons()[1][1].inner_text():
            raise SafetyError("Nao consegui fixar a proporcao 9:16.")

    def configure_image(self):
        self.ensure_model(C.IMAGE_MODEL)
        if self._new_img_layout():
            return self._configure_image_new()
        self._set_count(C.IMAGE_COUNT)
        # resolucao (ultimo botao da linha)
        row, _ = self._option_row()
        res_btn = row[-1]
        if C.IMAGE_RESOLUTION not in res_btn.inner_text():
            res_btn.click(); self._pause(800)
            self.page.get_by_text(C.IMAGE_RESOLUTION, exact=True).last.click()
            self._pause(800)
        # proporcao (penultimo botao da linha)
        row, _ = self._option_row()
        asp_btn = row[-2]
        if C.IMAGE_ASPECT not in asp_btn.inner_text():
            asp_btn.click(); self._pause(900)
            for el in self.page.get_by_text(C.IMAGE_ASPECT, exact=True).all():   # a opcao do menu (x<540), nao a etiqueta do historico
                bb = el.bounding_box()
                if bb and bb["x"] < 540 and el.is_visible():
                    el.click(); break
            else:
                raise SafetyError("Opcao de proporcao nao encontrada.")
            self._pause(800)
            self.page.keyboard.press("Escape")   # "Use" e so para tamanho custom
            self._pause(500)

    def image_state(self) -> dict:
        if self._new_img_layout():
            cnt, row = self._new_img_buttons()
            return {"modelo": self.current_model(),
                    "opcoes": [b.inner_text().strip() for b in row],
                    "quantidade": int((cnt.get_attribute("aria-label") or "0").split(":")[-1]),
                    "refs": self.ref_count()}
        row, fewer = self._option_row()
        return {"modelo": self.current_model(),
                "opcoes": [b.inner_text().strip() for b in row],
                "quantidade": self._stepper_value(fewer),
                "refs": self.ref_count()}

    def assert_image_ready(self):
        st = self.image_state()
        joined = " ".join(st["opcoes"])
        if C.IMAGE_MODEL.lower() not in st["modelo"].lower():
            raise SafetyError(f"Modelo errado: {st['modelo']}")
        if C.IMAGE_RESOLUTION not in joined:
            raise SafetyError(f"Resolucao errada: {st['opcoes']}")
        if st["quantidade"] != C.IMAGE_COUNT:
            raise SafetyError(f"Quantidade errada: {st['quantidade']}")
        return st

    # ---------------- opcoes: video ----------------
    def _aria(self, prefix: str) -> str:
        """aria-label do botao de controle (ex.: 'Resolution: 720p', 'Video length: 5\"')."""
        loc = self.page.locator(f'button[aria-label^="{prefix}"]')
        return (loc.first.get_attribute("aria-label") or "") if loc.count() else ""

    def video_state(self) -> dict:
        txt = self.page.locator("body").inner_text()
        return {
            "modelo": self.current_model(),
            "resolucao": self._aria("Resolution"),
            "duracao": self._aria("Video length"),
            "relax": "Relax mode" in txt,
            "credit_free": "Credit-free" in txt,
        }

    def ensure_video_free_mode(self):
        """Garante 720p e o botao infinito em ON (modo Relax, sem credito). Nao assume o estado salvo."""
        if C.VIDEO_RESOLUTION not in self._aria("Resolution"):
            self.page.locator('button[aria-label^="Resolution"]').first.click()
            self._pause(800)
            self.page.get_by_text(C.VIDEO_RESOLUTION, exact=False).first.click()
            self._pause(1200)
        if C.VIDEO_UNLIMITED_MODE:
            tog = self.page.get_by_role("button", name=re.compile(r"^(ON|OFF)$"))
            if tog.count() and tog.first.inner_text().strip().upper() == "OFF":
                print("[video] botao infinito estava OFF: ligando (modo Relax)")
                tog.first.click()
                self._pause(1500)

    def assert_video_ready(self, seconds: int):
        st = self.video_state()
        for _ in range(8):   # o aviso "Credit-free" demora um instante para aparecer
            if st["relax"] and st["credit_free"]:
                break
            self._pause(1000)
            st = self.video_state()
        if C.VIDEO_MODEL.lower() not in st["modelo"].lower():
            raise SafetyError(f"Modelo errado: {st['modelo']}")
        if C.VIDEO_RESOLUTION not in st["resolucao"]:
            raise SafetyError(f"Resolucao errada: {st['resolucao']} (so 720p e sem credito)")
        if f'{seconds}"' not in st["duracao"]:
            raise SafetyError(f"Duracao errada: {st['duracao']} (esperado {seconds}s)")
        if not (st["relax"] and st["credit_free"]):
            raise SafetyError("Modo sem credito NAO ativo (Relax/Credit-free ausente): abortado.")
        return st

    def set_video_seconds(self, seconds: int):
        if f'{seconds}"' in self._aria("Video length"):
            return
        self.page.locator('button[aria-label^="Video length"]').first.click()
        self._pause(800)
        self.page.get_by_text(f'{seconds}"', exact=True).last.click()
        self._pause(800)
        if f'{seconds}"' not in self._aria("Video length"):
            raise SafetyError(f"Nao consegui fixar a duracao em {seconds}s")

    # ---------------- gerar ----------------
    def generate_image(self, prompt: str, refs: list[Path], dry_run: bool = True,
                       out_name: str = "imagem") -> dict:
        self._open(IMG_URL)
        self.configure_image()
        for r in refs:
            self.add_reference_image(r)
        self.set_prompt(prompt)
        st = self.assert_image_ready()
        self.page.screenshot(path=str(C.WORK_DIR / "ultimo_estado_imagem.png"))
        if dry_run:
            return {"dry_run": True, **st}
        cost, raw = self.image_cost()
        print(f"[custo lido na tela] {cost} creditos | popup: {raw!r}")
        if cost is None:
            # 1.5K nao mostra preco na tela. Autorizado pelo usuario: teto assumido = preco do 2K (40).
            print("[aviso] custo nao visivel para 1.5K; seguindo com teto assumido de 40 creditos (nao verificado)")
        elif cost > C.IMAGE_MAX_CREDITS:
            raise SafetyError(f"Custo {cost} fora do limite ({C.IMAGE_MAX_CREDITS}): abortado, nada gerado.")
        spent0 = self.credits_spent()
        print("[creditos] gastos antes:", spent0)
        before = self._top_card_src()
        print("[gerando] card mais alto antes:", (before or "")[-40:])
        self._n_prompt_cards = self._count_prompt_cards(prompt)
        self._kill_popups()
        gens = [b for b in self.page.get_by_role("button", name=re.compile(r"^Generate")).all()
                if b.is_visible() and b.bounding_box() and b.bounding_box()["y"] > 450 and b.bounding_box()["x"] < 410]
        if not gens:
            raise SafetyError("Botao Generate (de baixo) nao encontrado.")
        gens[-1].click()
        self._pause(2500)
        self._prompt_key = prompt[:25]
        res = self._wait_and_download_image(before, out_name)
        res["creditos"] = self._spent_delta(spent0)
        return res

    def _spent_delta(self, spent0):
        """Creditos gastos desde spent0 (o contador do site as vezes atualiza com atraso: le ate 3 vezes)."""
        if spent0 is None:
            return None
        val = None
        for k in range(2):
            self._pause(1500 if k == 0 else 4000)
            s1 = self.credits_spent()
            if s1 is not None:
                val = s1 - spent0
                if val > 0:
                    break
        print("[creditos] gastos nesta geracao:", val)
        return val

    def _click_generate(self):
        """Clica no Generate de BAIXO do painel (o primeiro "Generate" da pagina e a aba do topo)."""
        gens = [b for b in self.page.get_by_role("button", name=re.compile(r"^Generate")).all()
                if b.is_visible() and b.bounding_box() and b.bounding_box()["y"] > 450 and b.bounding_box()["x"] < 410]
        if not gens:
            raise SafetyError("Botao Generate (de baixo) nao encontrado.")
        gens[-1].click()
        self._pause(2500)

    def _count_prompt_cards(self, prompt: str) -> int:
        """1 se o card do TOPO do historico (cabecalho y<260) comeca com o prompt, senao 0.
        (contar todos os cards nao serve: a lista e virtualizada e muda com a rolagem)"""
        key = prompt[:25]
        return int(self.page.evaluate("""(k) => [...document.querySelectorAll('*')].some(e => e.children.length === 0
            && (e.textContent||'').trim().startsWith(k) && e.getBoundingClientRect().x > 420
            && e.getBoundingClientRect().y > 100 && e.getBoundingClientRect().y < 260)""", key))

    def _top_card(self):
        """(src, locator) da imagem do card MAIS ALTO do historico (o mais novo). Rola tudo para o topo."""
        self.page.evaluate("""() => { for (const e of document.querySelectorAll('*'))
            if (e.scrollTop > 0) e.scrollTop = 0; window.scrollTo(0, 0); }""")
        # mouse para fora do historico: com o cursor em cima, o card troca a miniatura <img> por um player <video>
        # e o card novo ficava invisivel para o robo (erro real: "Video nao ficou pronto em 30 min" com o video pronto)
        self._kill_popups()
        self.page.mouse.move(60, 680)
        self._pause(1200)
        meds = self.page.locator("img, video")
        best, best_y = None, 1e9
        for k in range(min(meds.count(), 60)):
            im = meds.nth(k)
            bb = im.bounding_box()
            if bb and bb["x"] > 420 and bb["width"] > 150 and bb["height"] > 150 and bb["y"] < best_y:
                best, best_y = im, bb["y"]
        if best is None:
            return None, None
        src = best.evaluate("e => e.tagName === 'VIDEO' ? (e.poster || e.currentSrc || e.src) : e.getAttribute('src')")
        return src, best

    def _creations_ok(self) -> bool:
        """True se a tela e a do projeto logado, com a aba 'Creations' (historico) visivel."""
        try:
            if self.page.get_by_text("Sign up", exact=True).count() and \
                    self.page.get_by_text("Log in", exact=True).count():
                return False
            cr = self.page.get_by_text("Creations", exact=True)
            return cr.count() > 0 and cr.first.is_visible() and \
                self._project_name() == getattr(C, "PROJECT_NAME", self._project_name())
        except Exception:
            return False

    def _top_card_src(self):
        return self._top_card()[0]

    def image_cost(self):
        """Abre o menu de resolucao e le o custo em creditos mostrado para a opcao selecionada."""
        if self._new_img_layout():
            self._new_img_buttons()[1][2].click()
        else:
            row, _ = self._option_row()
            row[-1].click()
        self._pause(900)
        raw = self.page.evaluate("""() => {
            const c = [...document.querySelectorAll('*')].filter(e => /\\b1K\\b/.test(e.innerText||'')
                && /\\b2K\\b/.test(e.innerText||'') && (e.innerText||'').length < 120);
            c.sort((a, b) => a.innerText.length - b.innerText.length);
            return c.length ? c[0].innerText : ''; }""")
        self.page.keyboard.press("Escape")
        self._pause(500)
        nums = re.findall(r"\d+", raw.replace("1.5K", "").replace("1K", "").replace("2K", "").replace("4K", ""))
        cost = int(nums[-1]) if nums else None
        return cost, raw

    def _wait_and_download_image(self, before_src, out_name, timeout_min=10):
        C.WORK_DIR.mkdir(exist_ok=True)
        t0 = time.time()
        i = 0
        target = None
        while time.time() - t0 < timeout_min * 60:
            self._pause(4000)
            i += 1
            src, im = self._top_card()
            if i % 4 == 0:
                self.page.screenshot(path=str(C.WORK_DIR / f"espera_img_{i:03d}.png"))
            # novo = a imagem do card mais alto MUDOU e ja carregou de verdade
            grew = self._count_prompt_cards(self._prompt_key) > 0   # card do topo e o do nosso prompt
            if grew and im is not None and src and src != before_src and \
                    im.evaluate("e => e.complete && e.naturalWidth > 300"):
                target = im
                print(f"[imagem nova pronta apos {int(time.time()-t0)}s]")
                break
        if target is None:
            raise SafetyError("Imagem nova nao apareceu/carregou no tempo limite.")
        self._pause(1500)
        self.page.screenshot(path=str(C.WORK_DIR / "img_pronta_lista.png"))
        self._kill_popups()
        target.click()
        self._pause(3500)
        self.page.screenshot(path=str(C.WORK_DIR / "img_visualizador.png"))
        btns = [b.strip() for b in self.page.eval_on_selector_all(
            "button", "els=>els.filter(e=>e.offsetParent!==null).map(e=>(e.innerText||e.getAttribute('aria-label')||'').trim())")]
        print("[botoes no visualizador]", [b for b in btns if b][:40])
        dl = self.page.get_by_role("button", name=re.compile(r"^(PNG|JPG|JPEG|WEBP)\b", re.I))
        if not dl.count():
            raise SafetyError("Botao de download da imagem nao localizado (veja img_visualizador.png).")
        with self.page.expect_download(timeout=60000) as d:
            dl.first.click()
        f = d.value
        dest = C.WORK_DIR / (out_name + Path(f.suggested_filename).suffix)
        f.save_as(str(dest))
        import hashlib
        h = hashlib.sha256(dest.read_bytes()).hexdigest()
        for other in C.WORK_DIR.glob(f"*{dest.suffix}"):
            if other != dest and other.stat().st_size == dest.stat().st_size and \
                    hashlib.sha256(other.read_bytes()).hexdigest() == h:
                dest.unlink()
                raise SafetyError(f"Download duplicado de {other.name}: o robo pegou o item errado.")
        return {"arquivo": str(dest), "bytes": dest.stat().st_size, "segundos": int(time.time() - t0)}

    def generate_video(self, start_image: Path, prompt: str, negative: str, seconds: int,
                       dry_run: bool = True, out_name: str = "video") -> dict:
        self._open(VID_URL)
        self.ensure_model(C.VIDEO_MODEL)
        self.set_video_seconds(seconds)
        self.set_start_image(start_image)
        self.ensure_video_free_mode()
        self.set_prompt(prompt, negative)
        try:
            st = self.assert_video_ready(seconds)
        except SafetyError:
            self.page.screenshot(path=str(C.WORK_DIR / "falha_video_estado.png"))   # para eu ver o que a tela mostrava
            raise
        self.page.screenshot(path=str(C.WORK_DIR / "ultimo_estado_video.png"))
        if dry_run:
            return {"dry_run": True, **st}
        # ultima conferencia ANTES de clicar: modo sem credito precisa estar ativo
        st = self.assert_video_ready(seconds)
        spent0 = self.credits_spent()
        print("[creditos] gastos antes:", spent0)
        before = self._top_card_src()
        print("[video] estado:", st)
        # Erro real 2026-11-29: o Generate abria o aviso "You've reached your generation limit" (o modo sem credito
        # aceita poucos videos ao mesmo tempo). NUNCA troca para creditos: fecha o aviso e espera a vaga.
        t_lim = time.time()
        tent = 0
        while True:
            tent += 1
            st = self.assert_video_ready(seconds)          # modo sem credito conferido antes de CADA clique
            self._kill_popups()
            print(f"[video] clicando em Generate (Relax mode, sem credito)... tentativa {tent}")
            self._click_generate()
            ok = limit = False
            for _ in range(12):                            # ate ~60s para o card novo aparecer
                if self._limit_modal():
                    limit = True
                    break
                self._kill_popups()
                if self._gen_started(before):
                    ok = True
                    break
                self._pause(5000)
            if ok:
                print("[video] geracao iniciada (card novo no topo)")
                break
            self.page.screenshot(path=str(C.WORK_DIR / f"falha_inicio_video_{min(tent, 9)}.png"))
            self._close_modal()
            if limit:
                esp = int(time.time() - t_lim)
                if esp > C.VIDEO_TIMEOUT_MIN * 60:
                    raise SafetyError(f"Limite de videos simultaneos do modo sem credito: esperei {esp // 60} min e "
                                      "nao abriu vaga (ha outros videos gerando na conta). Nada foi gerado nem gasto.")
                print(f"[video] limite de geracoes simultaneas (sem credito): esperando vaga... ({esp}s)")
                self._pause(60000)
                continue
            if tent >= 2:
                raise SafetyError("O Generate do video nao iniciou nada no Magnific (2 tentativas; veja "
                                  "falha_inicio_video_2.png). Nada foi gerado: use Tentar de novo.")
            print("[video] o Generate nao iniciou nada; fechando popups e tentando de novo")
        res = self._wait_and_download_video(before, out_name)
        res["creditos"] = self._spent_delta(spent0)
        return res

    def _wait_and_download_video(self, before_src, out_name):
        import hashlib
        C.WORK_DIR.mkdir(exist_ok=True)
        t0 = time.time()
        i = 0
        lost = 0
        while time.time() - t0 < C.VIDEO_TIMEOUT_MIN * 60:
            self._pause(C.POLL_SECONDS * 1000)
            i += 1
            try:
                # erro real (2026-11-29): no meio da espera a pagina caiu na tela publica do Video Generator
                # ("Log in / Sign up", sem a lista Creations); o robo clicou num template e baixou o item errado.
                # So procura o card com a lista do projeto na tela; senao recarrega a pagina do video.
                if not self._creations_ok():
                    print("[video] lista Creations sumiu (tela publica/deslogada) -> recarregando a pagina")
                    self.page.screenshot(path=str(C.WORK_DIR / f"espera_vid_sumiu_{i:03d}.png"))
                    self.page.goto(VID_URL, wait_until="domcontentloaded")
                    self._pause(6000)
                    self._cookies()
                    if not self._creations_ok():
                        lost += 1
                        if lost >= 3:
                            raise SafetyError("Magnific DESLOGOU durante a espera do video (o video continua sendo "
                                              "gerado la). Faca login e use /retomar.")
                        continue
                lost = 0
                src, im = self._top_card()
                if i % 6 == 0:
                    self.page.screenshot(path=str(C.WORK_DIR / f"espera_vid_{i:03d}.png"))
                    print(f"[video] aguardando... {int(time.time()-t0)}s | novo card: {bool(src and src != before_src)}")
                if not (im is not None and src and src != before_src):
                    continue
                self._kill_popups()
                im.click()
                self._pause(3500)
                mp4 = self.page.get_by_role("button", name=re.compile(r"^MP4\b"))
                has_video = self.page.locator("video").count() > 0
                if mp4.count() and has_video:
                    dur = self.page.locator("video").first.evaluate("v => v.duration || 0")
                    if dur and dur > 1:
                        print(f"[video] pronto apos {int(time.time()-t0)}s (duracao {dur:.1f}s)")
                        with self.page.expect_download(timeout=120000) as d:
                            mp4.first.click()
                        f = d.value
                        dest = C.WORK_DIR / (out_name + ".mp4")
                        f.save_as(str(dest))
                        h = hashlib.sha256(dest.read_bytes()).hexdigest()
                        for other in C.WORK_DIR.glob("*.mp4"):
                            if other != dest and other.stat().st_size == dest.stat().st_size and \
                                    hashlib.sha256(other.read_bytes()).hexdigest() == h:
                                dest.unlink()
                                raise SafetyError(f"Download duplicado de {other.name}.")
                        return {"arquivo": str(dest), "bytes": dest.stat().st_size,
                                "segundos": int(time.time() - t0), "duracao_video": round(dur, 2)}
                self.page.keyboard.press("Escape")   # ainda na fila: fecha o visualizador e espera
                self._pause(800)
            except SafetyError:
                raise
            except Exception as e:
                print("[video] tentativa falhou, segue esperando:", str(e)[:100])
        raise SafetyError(f"Video nao ficou pronto em {C.VIDEO_TIMEOUT_MIN} min.")
