# Fase 3 — Relatório técnico: biblioteca de movimentos e naturalidade

Dublê técnica: **Seed-san** (sem modelos definitivos, sem personagens da série, sem alteração da história).
Base aprovada: Fase 2 (`d08b145`).

## 1. Auditoria da infraestrutura existente (início da fase)
| Item | Situação encontrada | Decisão |
|---|---|---|
| Blender `bpy` 5.3 + add-on VRM + EEVEE por software | Funcionando | Mantido |
| Esquema/validação de planos, montagem ffmpeg, câmera, cenário | Funcionando | Mantidos e estendidos |
| Corpo (Fase 1): pernas animadas por rotação, raiz andando em linha reta | **Pés deslizavam ~27 cm/quadro (4,3 m no total) e atravessavam o chão 5,2 cm** | Substituído por motor com pés presos + IK |
| Física de cabelo | Inexistente; o add-on VRM já tem simulador de spring bones com colisores | **Reaproveitado** (não reimplementado) |
| Métricas de qualidade | Inexistentes | Criado `analysis.py` |

Linha de base medida no plano T02 da Fase 1 (caminhada): deslizamento máx. 27 cm/quadro, total 434–465 cm, sola −5,2 cm.

## 2. O que foi implementado
- **Ator procedural** (`performer.py`): 15 ações (`idle, walk, run, turn, look, jump, pick, place, sit, stand, gesture[5], attack, dodge, hit, cast`).
- **Planejador de passos** (`locomotion.py`): passos orientados a eventos; tamanho/ritmo do passo pela velocidade e pelo
  comprimento da perna; andar↔correr numa cadeia contínua com parâmetros misturados; ajuste de pés ao parar.
- **IK**: pernas com alvo + polo (ângulo de polo calibrado automaticamente por modelo); braços com influência animada.
- **Contato**: calcanhar gira na bola do pé (saída) e no calcanhar (pouso); trajetória do passo começa/termina nessas poses.
- **Peso/equilíbrio**: quadril sobre o pé de apoio, altura limitada pelo alcance e suavizada (envelope mínimo + média).
- **Transições**: camadas com entrada/saída, filtro 1-2-3-2-1 nas rotações, quadros de impacto intencionais preservados.
- **Objetos**: lâmina na mão, pegar/carregar/colocar com gravidade ao soltar, assento.
- **Física secundária** (`secondary.py`): spring bones do VRM assadas; corpo interpolado durante a simulação;
  auditoria de juntas degeneradas; cadeias extras pela ficha técnica.
- **Medição** (`analysis.py`, `tools/measure_shot.py`, `tools/pose_sheet.py`) e **palco técnico** com grade de 50 cm.

## 3. Problemas encontrados e corrigidos durante a fase (com evidência)
| # | Sintoma medido | Causa | Correção |
|---|---|---|---|
| 1 | Coxa girando 169° em 1 quadro | Pé de trás preso no início; alvo fora de alcance | Planejador orientado a eventos, 1º passo curto |
| 2 | Ponta do pé −3,8 cm no chão | Passo recomeçava da pose de pé plano | Trajetória parte da pose de toe-off exata |
| 3 | Quadril descendo 8–16 cm ao andar | Passo longo demais para a perna (0,73 m) | Passo proporcional à perna |
| 4 | Andar→correr freava até parar | Trechos planejados separadamente | Cadeia contínua de locomoção |
| 5 | Braço "teleportando" no quadro 101 | Primeiro quadro de trecho encadeado sem velocidade | Correção de intervalo |
| 6 | Esquiva com quadril a 50 cm do chão | Pé de trás saía tarde demais | Novo tempo dos pés na esquiva |
| 7 | Joelho instável ao pousar | Perna 100% reta (singularidade do IK) | Folga de IK proporcional à velocidade |
| 8 | Cabelo vibrando sem parar (2–4°/quadro parado) | Física recebia o corpo "em 2s" (degraus) | Corpo interpolado durante a simulação |
| 9 | Mechas com 151° de desvio | Ossos de **comprimento zero** no modelo Seed-san | Auditoria automática exclui juntas degeneradas |
| 10 | Caixa solta no ar | Alcance e semântica de `place_at` | Aproximação pelo alcance, apoio da base, gravidade |

## 4. Resultados (medidos no pose avaliado, depois do IK)
| Plano | Movimento | Pé apoiado desliza (máx.) | Sola acima do chão quando apoiada (máx.) | Sola mais baixa | Pops isolados | Mão no tronco / joelhos cruzados |
|---|---|---|---|---|---|---|
| M01-WALK | Caminhada | 0.03 cm | 0.59 cm | +0.43 cm | 0 | 0 / 0 |
| M02-RUN | Corrida (aceleração/parada) | 0.04 cm | 0.61 cm | +0.32 cm | 1 | 0 / 0 |
| M03-TURNS | Curvas + giro 180° | 0.14 cm | 0.62 cm | +0.44 cm | 0 | 0 / 0 |
| M04-JUMP | Salto e aterrissagem | 0.07 cm | 0.55 cm | +0.40 cm | 0 | 0 / 0 |
| M05-LOOK-GESTURE | Olhar + 5 gestos | 0.00 cm | 0.55 cm | +0.54 cm | 0 | 0 / 0 |
| M06-PICK-PLACE | Pegar e colocar | 0.11 cm | 0.54 cm | +0.36 cm | 0 | 0 / 0 |
| M07-SIT-STAND | Sentar e levantar | 0.02 cm | 0.67 cm | +0.47 cm | 0 | 0 / 0 |
| M08-COMBAT | Golpe, esquiva, tranco, golpe | 0.08 cm | 0.56 cm | +0.38 cm | 1 | 0 / 0 |
| M09-TRANSITIONS | Andar→correr→andar→girar→saltar→gesto | 0.14 cm | 0.58 cm | +0.37 cm | 1 | 0 / 0 |

**Comparação com a linha de base (Fase 1):** deslizamento máximo **27 cm/quadro → 0,14 cm** (pior plano);
sola atravessando o chão **−5,2 cm → nenhuma** (a sola mais baixa fica 0,32 cm acima do chão).

**Pops isolados restantes (3 eventos, 1 quadro animado cada):** canela na arrancada da corrida (M02, f23),
coxa no início da esquiva (M08, f49) e coxa na retração antes do pouso na corrida (M09, f75). São giros rápidos
de perna (~370–600°/s), plausíveis fisicamente; ficam documentados e limitados pelos testes (≤ 2 por plano).
Quadros de impacto de golpe/tranco são intencionais e não contam.

**Critérios dos testes automatizados:** pé apoiado < 0,5 cm; flutuação < 1,5 cm; sola > −0,5 cm; zero pops nos
movimentos suaves; ≤ 2 nos rápidos; mão fora do tronco; joelhos sem cruzar.

## 5. Física de cabelo e roupas
| Plano | Pico de movimento do cabelo/cordas (°/quadro) | Média dos últimos 10 quadros | Maior desvio do repouso | Acionamentos da trava |
|---|---|---|---|---|
| M01-WALK | 2.7 | 0.1 | 18° | 0 |
| M02-RUN | 5.7 | 1.1 | 55° | 0 |
| M03-TURNS | 4.9 | 0.0 | 28° | 0 |
| M04-JUMP | 6.8 | 0.1 | 47° | 0 |
| M05-LOOK-GESTURE | 3.5 | 2.1 | 30° | 0 |
| M06-PICK-PLACE | 2.8 | 0.2 | 26° | 0 |
| M07-SIT-STAND | 2.6 | 0.1 | 24° | 0 |
| M08-COMBAT | 13.7 | 0.5 | 66° | 0 |
| M09-TRANSITIONS | 6.9 | 0.1 | 55° | 0 |

- **Inércia e retorno ao repouso**: o cabelo e as cordas reagem ao movimento (picos de 2,6–13,7°/quadro) e voltam a
  ~0,1°/quadro quando o corpo para (M05 termina ainda em movimento — a reverência vai até o último quadro).
- **Oscilação exagerada**: com as cordas ajustadas (rigidez 1,6, arrasto 0,65), **nenhum** acionamento da trava de 80°.
- **Atravessamento**: as spring bones usam os 8 colisores do modelo (corpo/pernas). A franja do Seed-san **não tem
  colisores no modelo** (auditoria) — documentado como limitação do modelo de teste.
- **Juntas instáveis**: `FrontHairF` e `FrontHairG` têm ossos de comprimento zero no modelo; a auditoria as exclui.
- **Roupas**: o Seed-san não tem saia/mangas soltas; "tecido solto" testado com as cordas da mochila (cadeias extras).
- **Simulação de pano (Cloth)** do Blender não foi usada: cara em CPU e difícil de controlar; spring bones cobrem
  cabelo, fitas, cordas, cachecol e mangas (o VRoid exporta essas cadeias).

## 6. Limitações (honestas)
- **Dublê técnica**: Seed-san tem roupa justa, sem saia/mangas soltas; tecido solto foi testado com as cordas da mochila.
  O cachecol da Akane e as mangas do Haru exigirão cadeias de ossos no modelo (o VRoid exporta "balanço" de cabelo e roupa).
- **Franja sem colisores** no modelo de teste: em movimentos bruscos pode atravessar o rosto. Modelos definitivos devem ter colisores na cabeça.
- **Interpenetração** é verificada por aproximação de ossos (mão no tronco, joelhos cruzando), não por malha.
- **Picos de perna em alta velocidade** (corrida/esquiva): poucos quadros com giro rápido de canela/coxa, plausíveis
  fisicamente (~370–600°/s); limitados a ≤ 2 por plano nos testes.
- Movimentos são **procedurais** (sem captura de movimento). Para atuação muito específica, uma fase futura pode
  adicionar clipes capturados (BVH livre) como camada opcional.
- Nuvem sem GPU: demonstrações em 400×225; render final só no Windows.

## 7. Arquivos
**Criados:** `pipeline/performer.py`, `pipeline/locomotion.py`, `pipeline/clips.py`, `pipeline/secondary.py`,
`pipeline/analysis.py`, `tools/measure_shot.py`, `tools/pose_sheet.py`, `story/tests/motion_lib.yaml`,
`story/locations/test_stage.yaml` (técnico), `tests/test_motion.py`, `docs/fase3/*`.

**Modificados:** `pipeline/build_shot.py` (ator + física + objetos), `pipeline/schema.py` (ações, objetos, cadeias extras,
cenário técnico), `pipeline/rig.py` (dedos dos pés), `pipeline/camera.py` (seguir trajetória suave), `pipeline/location.py`
(palco), `pipeline/assemble.py` (dimensões pares), `pipeline/bible.py` (ignora itens técnicos), `pipeline/motion.py`
(só piscadas), `story/characters/seed_san.yaml` (cadeias extras, técnico), `story/series_bible.yaml` (perfil `demo`),
docs (arquitetura, limitações, Windows, roadmap), `CLAUDE.md`, `README.md`.

**Não modificados:** fichas narrativas, cenários aprovados, mitologia, temporada, continuidade (`story-check` OK e
`docs/bible/` idêntico).

## 8. Testes
`uv run pytest -q` → **37 testes passando** (12 da história/bíblia + 25 de movimento no Blender, ~6 min na nuvem).
`python -m pipeline story-check` → OK. `python -m pipeline validate story/tests/motion_lib.yaml` → OK.
Métricas completas: `docs/fase3/metricas.json`.

## 9. Demonstrações
Em `docs/fase3/demos/` (400×224, perfil `demo`, renderizadas na CPU da nuvem em ~50 min; corpo em 2s, câmera e física suaves):

| Arquivo | Duração | O que mostra |
|---|---|---|
| `MOTION-LIB.mp4` | 54 s | Todas as demonstrações em sequência |
| `SHOT-M01-WALK.mp4` | 5,0 s | Caminhada: arranque, passada, parada com ajuste de pés (grade de 50 cm) |
| `SHOT-M02-RUN.mp4` | 4,6 s | Corrida com aceleração, voo, braços dobrados e desaceleração |
| `SHOT-M03-TURNS.mp4` | 7,1 s | Caminho em curva e giro de 180° no lugar |
| `SHOT-M04-JUMP.mp4` | 2,7 s | Antecipação, salto balístico, absorção no pouso |
| `SHOT-M05-LOOK-GESTURE.mp4` | 9,0 s | Olhar em 2 direções; aceno, apontar, sim, dar de ombros, reverência |
| `SHOT-M06-PICK-PLACE.mp4` | 4,3 s | Agacha, pega a caixa, carrega e coloca em outro lugar |
| `SHOT-M07-SIT-STAND.mp4` | 5,0 s | Senta com contrapeso, fica sentada, levanta |
| `SHOT-M08-COMBAT.mp4` | 6,3 s | Golpe, esquiva, tranco e recuperação, golpe final (com lâmina) |
| `SHOT-M09-TRANSITIONS.mp4` | 10,4 s | Andar→correr→andar→parar→girar→saltar→acenar sem cortes |

Folhas de contato: `*_sheet.png`. No Windows, a mesma lista renderiza em 1080p com `--profile final`.

**Observação sobre o combate:** a coreografia funciona (antecipação, impacto, continuação, recuperação), mas a
*leitura visual* do golpe ainda é tímida — rastro da lâmina, *impact frames*, câmera de combate e efeitos são
escopo da Fase 4 (visual).

## Errata (descoberta na Fase 3.1)
1. **Vibração de alta frequência na física**: a simulação rodava a 60 Hz com 2 e 3 subpassos alternados por quadro
   (24 fps), o que gerava vibração (sentido do cabelo alternando a cada quadro). A saída gravada "em 2s" amostrava a
   cada 2 quadros e **escondia** isso das métricas desta fase. Medido depois: Seed-san 104 (salto) e 382 (corrida)
   inversões rápidas. Corrigido na Fase 3.1 (subpassos uniformes + amortecimento por categoria): 3 e 0.
2. **Medição dos pés por ossos** usava medidas fixas do pé do Seed-san (calcanhar/dedo). Os números desta fase
   para o Seed-san continuam válidos, mas a ferramenta não servia para outros modelos. A Fase 3.1 mede pela malha
   deformada (Seed-san: sola mais baixa −0,25 cm pela malha, em vez de +0,32 cm estimado por ossos).
