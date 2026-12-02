# Biblioteca de movimentos (Fase 3)

Os movimentos são **ações** declaradas no YAML de um plano (`characters[].actions`). O ator procedural
(`pipeline/performer.py`) transforma as ações em: trajetória do corpo → **passos planejados** (pés presos ao chão) →
**IK** nas pernas → camadas de tronco/braços → keyframes. Nada é desenhado à mão; tudo é reproduzível.

> Testado com a dublê técnica **Seed-san** no palco `test_stage` (chão quadriculado de 50 cm).
> Planos de demonstração: `story/tests/motion_lib.yaml`.

## Ações

| `type` | O que faz | Parâmetros |
|---|---|---|
| `idle` | Respiração, peso alternando, cabeça viva | — |
| `walk` | Caminhada com aceleração, passos proporcionais à perna, parada com ajuste de pés | `speed` (m/s, padrão 1,2), `path` [[x,y],…] (para no último ponto) |
| `run` | Corrida com fase de voo, inclinação, braços dobrados | `speed` (padrão 3,6), `path` |
| `turn` | Giro no lugar com passinhos; olhar e tronco antecipam | `to_yaw_deg` (0 = olhando para −Y) |
| `look` | Olhar distribuído: cabeça 50%, pescoço 30%, tronco 20%, com suavização | `look_at` [x,y,z] **ou** `look_yaw_deg`/`look_pitch_deg` |
| `jump` | Antecipação agachada, impulso, voo balístico real (h, g), pouso com absorção | `height` (m), `distance` (m para frente) |
| `pick` | Aproxima se preciso, agacha, mão por IK até o objeto, pega e levanta | `prop` |
| `place` | Agacha, mão leva o objeto, solta; o objeto assenta com gravidade | `prop`, `place_at` [x,y,z] (apoio da base) |
| `sit` | Contrapeso do tronco, quadril desce até o assento, pés ficam plantados | `seat` (id do objeto assento) |
| `stand` | Inclina para frente (transfere peso), quadril sobe e avança | — |
| `gesture` | Gestos de braço/cabeça | `name`: `wave`, `point`, `nod`, `shrug`, `bow` |
| `attack` | Golpe com antecipação, impacto rápido, continuação e recuperação + avanço | `distance` (avanço, padrão 0,35 m) |
| `dodge` | Esquiva: pé da direção primeiro, corpo junto, outro pé logo depois | `direction`: `left`/`right`/`back`/`forward` |
| `hit` | Reação a golpe: tranco, cabeça chicoteia, dois passos de recuo, recupera a guarda | `direction` (de onde veio o golpe) |
| `cast` | Gesto de conjurar (mantido da Fase 1) | — |

Ações sem `end` vão até o início da próxima. `walk`/`run` consecutivos viram **uma cadeia contínua** (não freia entre eles).

## Objetos de cena (`props`) para testes
`box` (caixa), `blade` (lâmina; `held_by` + `hand` = já começa na mão), `seat` (assento), `orb` (esfera luminosa).

## Física secundária
- Usa as **spring bones do próprio VRM** (cabelo, acessórios) pelo simulador do add-on VRM — não reimplementado.
- A simulação é **assada** frame a frame (render confiável), com o corpo interpolado durante a simulação.
- Cadeias extras (tecido solto, cordas, futuramente cachecol/mangas) são declaradas na ficha técnica:
  ```yaml
  secondary_chains:
    - {name: BagRopeL, bones: [bag_rope_L, bag_rope_L.001, bag_rope_L.002], stiffness: 0.6, drag: 0.35, gravity: 1.0}
  ```
- Auditoria automática: juntas de comprimento ~0 (instáveis) ficam fora da simulação e são reportadas.
- `secondary_motion: false` num personagem do plano desliga a física (mais rápido para testes).

## Como os problemas clássicos foram resolvidos
| Problema | Solução |
|---|---|
| Pé deslizando | Pés não são animados por rotação: planejamos **onde cada pé pousa** e ele fica preso até o próximo passo; pernas por IK |
| Pé atravessando o chão / quina do pé | Calcanhar sobe girando na **bola do pé**; pousa girando no **calcanhar**; a trajetória do passo começa e termina exatamente nessas poses |
| Peso / equilíbrio | Quadril desloca lateralmente sobre o pé de apoio; altura limitada pelo alcance real das pernas e suavizada |
| Joelho "estalando" | Folga de IK (perna nunca 100% reta em movimento: singularidade); polo calibrado por modelo |
| Transições bruscas | Camadas com entrada/saída suaves + filtro temporal 1-2-3-2-1; andar↔correr misturados pela velocidade |
| Estilo anime | Corpo em 2s (12 poses/s) com câmera e física suaves; quadros de impacto preservados sem filtro |

## Ferramentas
- `python tools/measure_shot.py <shots.yaml> [SHOT-ID…] [--no-secondary]` — métricas sem renderizar.
- `python tools/pose_sheet.py <shots.yaml> <SHOT-ID> f1,f2,… saida.png` — folha de poses rápida.
- `python -m pipeline render story/tests/motion_lib.yaml` — demonstrações em vídeo.
