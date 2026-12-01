# Regras de prompt — videos de afiliado TikTok Shop (modelo IA "Duda")

Publico: mulheres de 18 a 29 anos, Brasil. Video de VENDAS, sem fala.
(Este arquivo e a fonte das regras. Vamos aperfeicoando com o tempo.)

## Regras gerais (novas)
### Imagens (Seedream)
0. REGRA CRITICA (teste do biquini, 2026-11-24: peito e bumbum saíram menores que na base):
   as proporcoes e o VOLUME do corpo da modelo com o produto devem ser IGUAIS aos da imagem base,
   em todas as partes (busto, parte de tras, coxas, cintura). A roupa segue as curvas existentes e
   nunca comprime, achata ou afina. No prompt: descrever como "same volume / fullness / roundness /
   full thighs / narrow waist as image 1", SEM palavras de corpo banidas (bust, butt, hips).
1. Corpo da modelo com o produto = MESMAS proporcoes da imagem base.
2. Caimento do produto bom na modelo.
3. O mais importante: cada detalhe da roupa, por menor que seja, IGUAL ao produto de referencia.

### Videos (Kling)
1. Video continuo, nunca "morto": movimento o tempo todo.
2. Ela se aproxima um pouco do espelho, estica o produto, passa a mao nele, etc.
3. Base 3 (de costas, 3s): so passa a mao no bumbum POR CIMA do produto.
4. Movimentos e produto nao podem parecer IA.
5. Produto nao pode ser elastico ao ponto de esticar demais.
6. Mostrar o produto claramente.

## Regras detalhadas (do fluxo anterior)
### Modelo base (Duda)
Selfie no espelho sem rosto: celular azul royal cobrindo o rosto, oculos redondos prateados,
colar duplo de diamantes (sem pingente), pulseira de diamantes, aneis finos, unhas azul royal,
cabelo longo escuro cacheado, chinelo rosa-nude. Provador com cortina azul-acinzentada,
paredes brancas, piso de madeira clara. Corpo inteiro ate o chinelo, borda de cima cortando rosto/celular.
- Base 1 = de frente (botoes, estampa, argolas, lacos, cintas).
- Base 2 = de lado, vista de tras (peito a ESQUERDA, costas a DIREITA, celular na mao esquerda da imagem,
  mao livre nas costas do short). Shorts, saias, costas abertas.
- Base 3 = completamente de costas (revisado pelo usuario; antes era espelho da base 2).

### Seedream
- Estrutura: "Same woman, pose, framing, fitting room, phone, jewelry, nails, hair and flip-flops as image 1.
  Keep her body exactly as in image 1: same hourglass silhouette, same proportions and same volume in every part,
  the same fullness and roundness of her chest and of her lower back side, the same full thighs and the same narrow
  waist. The clothes follow her existing curves and never compress, flatten, reduce or slim any part of her body.
  Change only her clothes to the [produto] from image 2, with the exact same design: [cada peca, cada detalhe
  com QUANTIDADE exata: ONE bow, FOUR buttons...]. [linha de caimento]. Use image 2 only as a clothing
  reference; ignore the woman, background and text in image 2. Real smartphone photo, sharp, vertical 9:16, no text."
- Descrever CADA braco/manga (pele x tecido), principalmente o braco do celular.
- Caimento: leve -> "drapes softly over her curves, natural soft folds";
  justo -> "fits snugly, hugging her curves, no wrinkles or gaps".
- Base 1: mover a mao livre para a LATERAL do quadril (nunca na frente).
- Bases 2/3: reforcar "same side view seen from behind"; mao nas costas da peca.
- Moderacao: sem palavras de corpo (bust, butt, hips); "swim set" em vez de "bikini";
  peca vazada -> "worn over a matching swim set".
- Cordoes/lacos: sempre "short ends".
- Limite do campo de prompt: 2500 caracteres (mirar em <= 2490).

### Kling (estrutura "acoes primeiro")
1. Cabecalho curto: "She is moving every second, never still: her free hand rubs, slides and pulls the outfit
   the whole video, she sways and pops her hip constantly. The hand holding the phone stays in front of her face."
2. "Actions in this exact order:" no MAXIMO 6 etapas, cada uma com segundos, verbos repetidos e quantidade de vezes.
3. Regras curtas: mao livre sempre na LATERAL ou COSTAS da roupa (nunca barriga/peito, nunca no ar, nunca caida);
   exactly two arms; face never visible; no digital zoom; never turns her full back to the mirror
   (EXCETO base 3, que ja esta de costas).
4. OUTFIT lock curto no final + "Design and body exactly as in the image".
Estrutura padrao (10s, bases 1 e 2): gancho em movimento; esticada da parte de baixo (cos na lateral, ~3-4 cm);
"Only this:" anda ate o espelho, celular na cintura, close do produto; esticada da parte de cima (~2-3 cm);
"Only this:" torce so os ombros ~20 graus (NUNCA girar o corpo, NUNCA mostrar as costas nas bases 1 e 2: o Kling exagera o giro, ela
vira de costas inteira e o video bug/parece IA - erro real observado 2x); "Only this:" volta a pose inicial (ultimo frame = primeiro).
REGRA DURA bases 1/2: nenhum passo pede "turns"/"gira" mais que 20 graus; a pose nunca passa de 3/4.
Nunca mandar tocar em botao, fivela, laco ou cordao.

### Negative padrao (~600-900 chars)
arm hanging down, arm resting at her side, hand frozen on her hip, akimbo pose, static pose, standing still,
posing, slow motion, hand waving in the air, hand on belly, hand on chest, full back to the mirror, facing the wall,
spinning, turning the wrong way, design changing, color changing, stiff fabric, boxy fit, fabric pulled far,
thinner body, body proportions changing, face visible, digital zoom, camera moving on its own, three arms,
extra hand, deformed hands, grainy skin, blurry, text, watermark
+ itens especificos do produto (botoes extras, laco desamarrando etc.)

## Aprendizados do 1o teste real (biquini, base 2, Kling 2.5 10s, 2026-11-25)
OK: produto fiel em todos os frames (flor dourada, borda azul, cos azul, laco com pontas curtas visivel quando
ela vira de frente), rosto nunca visivel, celular sempre na frente do rosto, movimento continuo, 2 bracos.
ERROS:
1. NAO FECHOU O LOOP: comecou de perfil (base 2) e terminou de FRENTE. Pedido: ultimo frame = primeiro.
2. Girou demais e cedo: ja estava de 3/4 aos ~4s e de frente aos ~6s. Pedido: so ~30 graus aos 8-9s.
3. Mao livre foi para a barriga/cos frontal por volta de 5s (punho fechado perto da barriga): contra a regra.
CORRECOES a aplicar nos prompts de bases 1/2 (a testar):
- passo do giro: "she never faces the mirror straight, stays in side view the whole video, only twists her
  shoulders slightly, about 20 degrees"; e no passo final repetir "she is back in the exact starting side pose".
- negative: + facing the mirror, front view, turning to face the camera, fist, clenched hand, hand near belly.

## Conflitos a resolver (me diga)
- "Nunca de costas para o espelho" (antigo) x base 3 completamente de costas (novo).
- Antigo: video unico de 10s com giro de ~60 graus. Base 3: dois videos de 5s (costas e frente) unidos.
- "Nao pode ser elastico" x antigo "esticada de 3-4 cm": manter o esticar curto e pequeno.
