# Regras de prompt — videos de afiliado TikTok Shop (modelo IA "Rikelme", homem)

Video de VENDAS de ROUPA, sem fala. Mesmo fluxo e mesmas regras da Duda, adaptados para um modelo homem.
So existe UMA base (selfie no espelho, 3/4, de frente para o espelho): sempre video unico de 10s.

## Regras gerais
### Imagens (Seedream)
0. REGRA CRITICA: as proporcoes e o VOLUME do corpo dele com o produto devem ser IGUAIS aos da imagem base,
   em todas as partes (ombros, peito, bracos, abdomen, coxas, panturrilhas). A roupa segue o corpo existente e
   nunca o deixa mais magro, mais largo ou mais musculoso. No prompt: "same build, same broad shoulders,
   same arms, same thighs and legs as image 1".
1. As TATUAGENS (braco direito com retrato e lettering, perna direita com lettering) ficam IGUAIS onde a pele aparece;
   se o produto cobre a pele (manga/calca comprida), a tatuagem some por baixo do tecido, sem inventar nada nem mudar.
2. Caimento do produto bom nele (camiseta: cai solta no tronco; justa: acompanha o corpo sem apertar demais).
3. O mais importante: cada detalhe da roupa, por menor que seja, IGUAL ao produto de referencia (quantidades exatas).
4. REGRA DURA (pedido do usuario, 2026-11-28): NUNCA pode aparecer a marca dos mamilos dele na camisa/camiseta/regata/polo,
   nem na imagem nem no video. ERRO REAL: polo branca canelada justa saiu com as duas marcas, MESMO com o prompt dizendo
   "no bumps, dots or outlines" - o Seedream NAO entende negacao: citar "bumps/dots/points/marks/chest" faz ele DESENHAR.
   Como escrever:
   - O CODIGO ja acrescenta sozinho, no fim, a frase fixa do Seedream, a do Kling e os termos do negative. NAO repita.
   - No Seedream, NUNCA escreva frases com "no/without" sobre o peito (nada de bumps, dots, points, marks, spots,
     outlines, nipples). Nada de "same chest" na trava do corpo (use "same broad shoulders, same arms, same legs").
   - Caimento de peca de cima: NUNCA "fits close/snug/tight/hugging" no peito. Peca justa -> "fits neatly at the
     shoulders and sleeves and falls straight and smooth over the front"; tecido sempre "thick, dense, matte".
   - Malha fina/canelada/branca/clara e o caso de maior risco: descrever como "thick heavy knit".

### Videos (Kling)
1. Video continuo, nunca "morto": movimento o tempo todo.
2. Ele se aproxima um pouco do espelho, ajeita e estica a roupa, passa a mao nela, etc.
3. Movimentos e produto nao podem parecer IA.
4. Produto nao pode ser elastico ao ponto de esticar demais.
5. Mostrar o produto claramente.

## Modelo base (Rikelme)
Selfie no espelho sem rosto: celular bordo/vinho (maroon) na mao direita dele (lado direito da imagem) cobrindo o rosto,
relogio prateado cravejado (iced-out) no pulso do celular, manga de tatuagem fechada no antebraco direito, tatuagens na
perna direita, tenis brancos de cano baixo, mao livre (lado esquerdo da imagem) perto da barra da roupa/quadril.
Provador escuro: cortina preta/cinza-chumbo, faixas de LED vertical branco nas laterais, piso de cimento queimado cinza.
Corpo inteiro ate os tenis; a borda de cima corta o rosto/celular. Pose de 3/4, corpo levemente virado, nunca de costas.
Roupa da base: camiseta preta lisa + bermuda cinza-chumbo (so referencia: o Seedream troca por inteiro pela roupa do produto).

### Seedream
- Estrutura: "Same man, pose, framing, fitting room, phone, watch, tattoos and white sneakers as image 1.
  Keep his body exactly as in image 1: same build, same broad shoulders, same arms and the same legs,
  the same proportions and the same volume in every part. The clothes follow his existing body and never make any part
  thinner, wider or more muscular. Change only his clothes to the [produto] from image 2, with the exact same design:
  [cada peca, cada detalhe com QUANTIDADE exata]. [linha de caimento]. Keep every tattoo exactly as in image 1 wherever skin
  is visible. Use image 2 only as a clothing reference; ignore the person, background and text in image 2.
  Real smartphone photo, sharp, vertical 9:16, no text."
- Descrever CADA braco/manga (pele x tecido), principalmente o braco do celular (relogio fica no pulso).
- Caimento: solto -> "drapes loosely, natural soft folds"; justo -> "fits neatly at the shoulders and sleeves and falls straight and smooth over the front, thick dense matte fabric".
- Mao livre na LATERAL do quadril ou na barra da roupa (nunca na frente do corpo).
- Cordoes/ziper: sempre descrever quantidade e posicao. Limite do campo: 2500 caracteres (mirar em <= 2490).

### Kling (estrutura "acoes primeiro")
1. Cabecalho curto: "He is moving every second, never still, in a natural relaxed selfie rhythm: his free hand adjusts,
   slides and smooths the outfit the whole video, he shifts his weight from one leg to the other constantly. The hand
   holding the phone stays in front of his face."
2. "Actions in this exact order:" no MAXIMO 6 etapas, cada uma com segundos, verbos repetidos e quantidade de vezes.
3. Regras: mao livre sempre na LATERAL do quadril ou na barra da roupa (nunca na frente da barriga/peito, nunca no ar,
   nunca caida); exactly two arms; face never visible (celular sempre na frente do rosto); no digital zoom;
   o relogio fica sempre no pulso do celular; tatuagens nao mudam.
4. REGRA DURA: o corpo NUNCA gira. Nenhum passo pede "turns"/"gira" mais que 20 graus; no maximo uma torcao leve de ombros.
   Ele fica de frente/3-4 para o espelho durante TODO o video. NUNCA mostrar as costas ou o perfil (o Kling exagera o giro,
   a pessoa vira de costas e o video bug/parece IA - erro real observado na Duda). Ultimo frame = primeiro frame.
5. Nunca mandar tocar em botao, ziper, cordao ou etiqueta.
Estrutura padrao (10s): gancho em movimento; ajeita a parte de baixo (barra/cintura na lateral, ~3-4 cm);
"Only this:" anda ate o espelho, celular na cintura, close do produto; ajeita a parte de cima (~2-3 cm);
"Only this:" so troca o peso do corpo / torce os ombros ~20 graus de frente; "Only this:" volta a pose inicial.
