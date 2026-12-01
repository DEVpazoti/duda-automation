# duda-automation: vídeos de afiliado TikTok Shop gerados por IA

Bot de Telegram que transforma o **print de um produto de roupa** em um **vídeo vertical de vendas** (sem fala),
com uma modelo/modelo IA fazendo selfie no espelho vestindo o produto.
Tudo é gerado no site **Magnific** (magnific.com), controlado por automação de navegador (Playwright).
Os prompts são escritos pelo **Claude Code em modo headless** (`claude -p`), usando o plano do usuário (sem API paga).

> Leia este arquivo inteiro antes de mexer no projeto. As seções "Regras de segurança" e
> "Erros reais já resolvidos" existem porque cada item ali já deu problema de verdade.

---

## 1. Fluxo completo (o que acontece quando o usuário manda /gerar)

```
Telegram /gerar
  -> escolhe personagem: Duda (-> cenário Provador ou Quarto) | Rikelme
  -> escolhe base 1/2/3 (só Duda; Rikelme tem base única)
  -> usuário manda o print do produto (base 3: foto das COSTAS primeiro, depois da FRENTE)
  -> crop.py recorta o print (tira barras pretas/legenda) e amplia
  -> pipeline.gen_prompts: `claude -p` lê regras + exemplos + imagem do produto e devolve JSON
       {seedream, kling, negative_extra}
  -> Magnific Seedream 5.5 (imagem 1.5K, 9:16, refs: image1 = base do personagem, image2 = produto)
  -> bot manda a imagem no Telegram (+ créditos gastos)  [Aprovar ✅] [Refazer 🔄]
       Refazer -> usuário escreve o que está errado -> claude -p revisa o prompt -> gera de novo
  -> Magnific Kling 2.5 (vídeo 720p, Relax mode = SEM crédito; imagem aprovada = start image)
  -> ffmpeg (video_post.py): corta 0.05s do início, 1.10x de velocidade, 60fps, CRF 14, sem metadados
  -> bot manda o vídeo (+ créditos gastos, esperado 0)  [Gostei ✅] [Não gostei ❌]
       Não gostei -> usuário comenta -> claude -p revisa o prompt do Kling -> refaz SÓ o vídeo
  -> arquivo final em output/<jobid>_final.mp4
```

**Base 3 (Duda)** = 2 segmentos de 5s: `costas` (base 3) + `frente` (base 1). Cada um tem a sua imagem e o seu vídeo;
o ffmpeg (`process_dual`) junta 3s das costas + 5s da frente.
**Bases 1 e 2 / Rikelme** = 1 segmento `main` de 10s.

---

## 2. Arquivos principais

| Arquivo | O que faz |
|---|---|
| `bot.py` | Bot do Telegram (python-telegram-bot 22). Comandos, botões, máquina de estados da tarefa (`job`), envio de imagem/vídeo, retry de rede (`tg_retry`). |
| `pipeline.py` | Funções síncronas do fluxo: recorte, geração/revisão de prompts via `claude -p`, travas fixas por personagem (`CHAR_LOCKS`), chamadas ao Magnific em **uma thread dedicada** (Playwright sync), ffmpeg. |
| `magnific.py` | Automação do site Magnific (Playwright, perfil persistente). Configura modelo/resolução/proporção, sobe referências, escreve prompt/negative, **confere tudo na tela antes do Generate**, espera o card novo, baixa o arquivo, lê créditos. |
| `config.py` | Configuração central (projeto, modelos, resolução, timeouts, limite de créditos). O robô confere esses valores na tela. |
| `video_post.py` | Pós-processamento ffmpeg (`process_single`, `process_dual`). Saturação desligada (`USE_COLOR = False`). |
| `crop.py` | Recorte do print da loja (`crop_product`), ampliação (`enhance`), divisão frente/costas. |
| `login.py` | Abre o navegador com o perfil `profile/` para o usuário logar no Magnific **manualmente**. |
| `check_login.py` | Só leitura: confere se o perfil está logado. |
| `recover_job.py` | Recupera um vídeo já pronto no Magnific quando o bot falhou/morreu na espera: baixa o card do topo (confere o prompt), roda ffmpeg, manda no Telegram. Uso: `python recover_job.py <jobid> [segmento]`. |
| `continuar_job.py` | Continua um job de onde parou (gera só os vídeos que faltam, junta e envia). |
| `iniciar_bot.bat` | Atalho do Windows para rodar o bot numa janela própria (log em `work/bot.log`). |
| `regras_prompts.md` | Regras de prompt da **Duda (provador)**. Lidas a cada geração. |
| `personagens/<nome>/regras.md` | Regras de prompt de cada personagem (`duda_quarto`, `rikelme`). Lidas a cada geração. |
| `personagens/<nome>/exemplos.md` | Exemplo aprovado + **"Negative base"** do personagem (o código extrai a linha `Negative base ...:`). |
| `work/rascunhos_prompts.md` | Exemplos aprovados da Duda (provador). |

Scripts `explore*.py`, `probe_*.py`, `download_*.py`, `baixar_topo.py`, `run_*.py`, `rescue_job.py`, `send_final.py`,
`dryrun_image.py`, `test_*.py`, `make_quarto_examples.py`: utilitários antigos de investigação/recuperação pontual.
Não fazem parte do fluxo do bot. Leia o docstring antes de rodar; vários clicam no site.

### Pastas
| Pasta | Conteúdo |
|---|---|
| `bases/` | Imagens base dos personagens. Duda provador: `duda_base_1/2`, `duda_base-3`. Duda quarto: `duda_base_v2_1/2/3`. Rikelme: `rikelme_base`. (`pipeline.find_base` escolhe pelo nome.) |
| `personagens/` | Regras e exemplos por personagem (ver acima). |
| `work/` | Tudo temporário: `job_<id>/job.json` (estado da tarefa), recortes do produto, imagens e vídeos baixados, screenshots de diagnóstico (`espera_*.png`, `falha_*.png`, `ultimo_estado_*.png`), `bot.log`. |
| `output/` | Vídeos finais (`<jobid>_final.mp4`). |
| `profile/` | Perfil do Chromium com a **sessão logada do Magnific**. Não apagar. Só um processo pode usá-lo por vez. |
| `roupas_prontas/` | Imagens editadas pelo usuário para usar com `/pronta` (pula a geração da imagem = sem crédito). |
| `imagens_que_devem_ser_corrigidas/` | Exemplos de erros que o usuário mostrou (referência para ajustar regras). |
| `saturacao/`, `shots/`, `test/` | Referências antigas (calibração de cor, screenshots de exploração). |

### Arquivos sensíveis
- `.env`: `TELEGRAM_TOKEN=...`. **Nunca exibir/commitar.** (`work/bot.log` antigo pode conter linhas com o token; o log do `httpx` foi silenciado para não gravar mais.)
- `owner.json`: `chat_id` do dono. O primeiro `/start` registra o dono; outros usuários são ignorados.

---

## 3. Comandos do Telegram

| Comando / botão | Efeito |
|---|---|
| `/start` | Registra o dono (1ª vez) ou cumprimenta. |
| `/gerar` | Começa uma tarefa nova (personagem -> cenário/base -> foto do produto). |
| `/retomar` | Carrega a última tarefa do disco e oferece **só a etapa que falta** (imagem N, gerar vídeo, gerar o que falta, finalizar no ffmpeg ou reenviar o final). Nunca refaz o que já foi aprovado/baixado. |
| `/pronta [1\|2] [nome]` | Usa a imagem mais recente de `roupas_prontas/` como imagem aprovada do segmento e segue para os vídeos. |
| `/cancelar` | Esquece a tarefa em memória (o que já está rodando no Magnific termina lá). |
| `/testar` | Reenvia o vídeo mais recente de `output/` para testar os botões finais. |
| Botão `retry:<job>:vid` / `retry:<job>:imgN` | "Tentar de novo": repete só a etapa que falhou. |

Estado da tarefa (`job["stage"]`): `await_char` -> `await_scene` -> `await_base` -> `await_photo1` -> `busy` ->
`img_approve` -> (`await_photo2` na base 3) -> `busy` -> `vid_approve` -> `done`; `error` em falha;
`await_comment` / `await_comment_img` esperando o texto do "refazer".
O `job.json` guarda segmentos (`kind`, `base`, `seconds`, `product`, `prompts`, `image`, `video`, `tries`,
`cred_img`, `cred_vid`) e `final`.

---

## 4. Como rodar

Requisitos (já instalados neste notebook):
- Python 3.12 com venv em `.venv` (python-telegram-bot 22.8, playwright 1.65, pillow, numpy, python-dotenv).
- Chromium do Playwright: `.venv/Scripts/python -m playwright install chromium`.
- **ffmpeg/ffprobe no PATH** (instalado via `winget install Gyan.FFmpeg`).
- **Claude Code CLI** (`claude`) no PATH e logado: é ele que escreve os prompts.
- Sessão do Magnific logada em `profile/` (rodar `login.py` com o bot desligado se deslogar).

Iniciar:
- Clique duplo em `iniciar_bot.bat` (janela própria; feche a janela para desligar), **ou**
- pelo Git Bash:
  ```bash
  cd /c/project/duda-automation
  export PATH="/c/Users/guilh/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe/ffmpeg-9.1-full_build/bin:$PATH" PYTHONIOENCODING=utf-8
  ./.venv/Scripts/python.exe -u bot.py 2>&1 | tee -a work/bot.log
  ```
  O bot está no ar quando o log mostra `Application started`.

Reiniciar com segurança:
1. Confira no `job.json` mais recente (`work/job_*/`) que `stage` **não** é `busy` (senão há geração em andamento).
2. Pare o processo e confirme que não sobrou nenhum `python ... bot.py` (só um processo pode usar `profile/`).
3. Inicie de novo.
- Mudanças em `.py` exigem reinício. Mudanças em `regras*.md` / `exemplos.md` **não** (são relidas a cada geração).

Quando rodado pelo Claude Code em segundo plano, o Claude Code pode **matar o bot se a memória do PC ficar baixa**
(aviso "stopped because the system is running low on memory"). Para evitar: rodar pelo `iniciar_bot.bat`
ou abrir o Claude Code com `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1`. Notebook suspenso = internet cai = bot perde a espera.

---

## 5. Regras de segurança (NÃO quebrar)

1. **Créditos são dinheiro do usuário.** Imagem Seedream 1.5K custa ~45 créditos. Vídeo Kling 2.5 720p em **Relax mode** é grátis.
   - Nunca clicar em Generate em teste. Use `dry_run=True` (padrão de `generate_image/generate_video`) ou scripts só-leitura.
   - Não regenerar imagens "para testar": o usuário reclama do gasto. Se uma imagem já foi gerada e o download falhou, **recupere** (baixe o card do topo conferindo o prompt) em vez de gerar outra.
   - O vídeo só é gerado se `assert_video_ready` confirmar na tela: modelo Kling 2.5, 720p, duração certa, Relax ON e "credit-free". Isso é conferido **antes de cada clique** em Generate.
   - Se aparecer "You've reached your generation limit", o bot **espera vaga** (até `VIDEO_TIMEOUT_MIN`). **Nunca** trocar para "switching to credits".
   - `IMAGE_MAX_CREDITS = 45`: aborta se o custo lido na tela for maior (1.5K não mostra preço; segue com teto assumido).
2. **Projeto do Magnific**: tudo é gerado no projeto `Videos-Automatico` (`ensure_project`). O projeto ativo é global da conta: se o usuário usar o site em paralelo (ex.: "Personal project"), o bot troca de volta sozinho e confirma o nome antes de gerar.
3. **Download conferido**: o arquivo baixado é comparado por SHA-256 com todos os outros em `work/`; se for duplicado, é apagado e dá erro ("Download duplicado"), porque o robô pegou o card errado.
4. **Não expor** `.env` / token do Telegram. Não mandar dados do usuário para serviços externos.

---

## 6. Como os prompts são feitos

- `pipeline.gen_prompts(base, produto, note, character)` monta um texto com **regras** (`rules_text`) + **exemplos** (`examples_text`) + a tarefa, e roda
  `claude -p --allowedTools Read` (o Claude lê a imagem do produto). Resposta: JSON `{seedream, kling, negative_extra}`.
- Limite de cada prompt: `PROMPT_MAX_CHARS = 2490` (campo do site aceita 2500), descontando o espaço das travas fixas (`max_chars`).
- Negative do vídeo = `Negative base` do `exemplos.md` + `negative_extra` + trava fixa. `Magnific.fit_negative` deduplica e corta pelo **começo** (o fim é preservado), limite ~1950.
- `revise_image_prompt` / `revise_video_prompts`: reescrevem o prompt com o comentário do usuário (botões Refazer / Não gostei).
- **Seedream não entende negação**: escrever "no X"/"without X" faz ele DESENHAR X. Para evitar algo, descreva o jeito CERTO. Só o Kling tem campo negative.
- **Travas fixas por personagem** (`CHAR_LOCKS` em `pipeline.py`): frases/termos que o código acrescenta no fim de todo prompt, sem depender do gerador lembrar.
  Hoje: Rikelme, para **nunca aparecer marca de mamilo na camisa** (frase positiva de tecido grosso/fosco/liso no Seedream e no Kling + termos no negative).
- Personagens: `duda` (provador; regras em `regras_prompts.md`, exemplos em `work/rascunhos_prompts.md`), `duda_quarto` (quarto; exportado sem saturação extra), `rikelme` (homem, base única, 10s).
  Para adicionar um personagem: imagem em `bases/`, pasta `personagens/<chave>/` com `regras.md` e `exemplos.md` (com linha `Negative base ...:`), e registrar em `CHARACTERS` / `SINGLE_BASE` / `find_base` / botões do `bot.py`.

---

## 7. Como o robô do Magnific funciona (magnific.py)

- Navegador **persistente e único**: aberto uma vez e reaproveitado (`pipeline._session`), sempre na mesma thread (`_EXEC`), porque o Playwright sync só funciona na thread que o criou.
- `_open(url)`: abre a página, fecha cookies/pop-ups, aborta se aparecer "Log in / Sign up" (**deslogado**) e garante o projeto.
- `_kill_popups()`: remove pop-ups de marketing (Braze `.ab-iam-root`, ex.: "Up to 62% off") e fecha o "Credit usage" (clica "Not now"). É chamado antes de cada clique importante.
- `ensure_model(name)`: abre o seletor de modelo e escolhe pelo texto (só caixa de busca **visível**, ignorando a busca escondida do banner de cookies).
- Imagem: `configure_image` -> `add_reference_image` (base, produto) -> `set_prompt` -> `assert_image_ready` -> Generate -> `_wait_and_download_image` (o card do topo precisa ter o nosso prompt e uma miniatura nova carregada) -> botão PNG.
- Vídeo: `ensure_model` -> `set_video_seconds` -> `set_start_image` -> `ensure_video_free_mode` -> `set_prompt(prompt, negative)` -> `assert_video_ready` -> Generate (confere em até 60s se o card novo apareceu; trata o aviso de limite) -> `_wait_and_download_video` (espera até 30 min; só olha a lista se a aba "Creations" do projeto estiver na tela, senão recarrega) -> botão MP4.
- `_top_card()`: acha o card mais alto do histórico. Tira o mouse de cima antes (com hover, a miniatura `<img>` vira um `<video>`) e lê `img` e `video` (usa `poster`).
- `credits_spent()`: abre o menu da conta e lê **"Spent N"** (número exato). Créditos de cada geração = depois − antes (`_spent_delta`). Aparece na legenda do Telegram.
- Screenshots de diagnóstico vão para `work/` (`espera_vid_NNN.png`, `falha_*.png`, `img_visualizador.png` etc.). **Olhe-as primeiro quando der erro.**

---

## 8. Erros reais já resolvidos (para não repetir)

| Sintoma | Causa | Correção |
|---|---|---|
| `telegram.error.TimedOut` ao mandar status/vídeo | Timeouts padrão de 5s | Timeouts de 30s no builder + `tg_retry` (3, 6, 12s) |
| `/retomar` dizia "falta só o vídeo" com o vídeo pronto | Mensagem genérica | 4 casos (reenviar / finalizar / gerar o que falta / gerar) |
| Timeout ao escolher modelo; modelo ficava "Auto" | Clicava na busca escondida do banner de cookies; regex com caractere corrompido `\x08` | Só busca visível; regex refeito |
| "Vídeo não ficou pronto em 30 min" com o vídeo pronto | Hover transformava a miniatura em `<video>` | Mouse fora + ler `img, video` |
| Marca de mamilo na camisa do Rikelme | Negação no Seedream + "same chest" + "fits snug" | Frases positivas + `CHAR_LOCKS` + regra 4 em `personagens/rikelme/regras.md` |
| "Download duplicado" (baixou vídeo antigo) | Página caiu na tela pública (sem projeto) e o robô clicou num template | Espera só com a lista "Creations" do projeto na tela; senão recarrega |
| Imagem gerada mas não baixada (timeout no clique) | Pop-up de promoção na frente | `_kill_popups()` |
| "Projeto Videos-Automatico não encontrado" | Usuário usou o site em outro projeto; lista de projetos demorou a carregar | Espera até ~30s, abre a tela "Projects" se preciso |
| Vídeo "travado", nunca começava | Aviso "You've reached your generation limit" (fila do modo grátis cheia) e pop-up "Credit usage" | Confere se o card novo apareceu; espera vaga sem trocar para créditos |
| Bot lento depois das gerações | Leitura de créditos esperava 30s com o visualizador aberto | Fecha o visualizador (Escape), botão visível, timeout 5s |
| "Magnific DESLOGADO" | Sessão expirou | Desligar o bot, `python login.py`, logar à mão, fechar a janela, religar |

---

## 9. Checklist rápido para uma nova sessão de IA

1. Leia este README, `config.py` e as regras do personagem envolvido.
2. Para diagnosticar: veja o fim de `work/bot.log`, o `job.json` mais recente e os screenshots em `work/`.
3. Nunca gere nada para testar (custa créditos). Teste com `dry_run=True` ou leitura.
4. Antes de rodar qualquer script que usa `profile/`, desligue o bot.
5. Recupere o que já foi gerado em vez de gerar de novo (`recover_job.py`, ou baixar o card do topo conferindo o prompt).
6. Mudou `.py`? `python -m py_compile` e reinicie o bot. Mudou `.md` de regras? Não precisa reiniciar.
