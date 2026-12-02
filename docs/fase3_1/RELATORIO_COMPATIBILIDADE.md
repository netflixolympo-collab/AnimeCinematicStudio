# Fase 3.1 — Relatório de compatibilidade de modelos VRM

Objetivo: tornar o motor da Fase 3 compatível e **verificável** com diferentes humanoides VRM antes dos personagens
definitivos. Dublê técnica: Seed-san. Segundo modelo: **VRM1_Constraint_Twist_Sample** (pixiv, feito no VRoid;
modelo de TESTE, fora do repositório). Manequins de teste por escala: 1,18 m e 2,06 m (gerados na hora).
Nenhum personagem da série foi criado; história e bíblia intocadas.

## 1. O que foi feito
| Etapa | Entrega |
|---|---|
| Verificador VRM | `pipeline/compat.py` + `python -m pipeline check-model`: arquivo, versão (só VRM 1.0), licença, ossos, T-pose, frente, escala, proporções, rosto, física, colisores. Roda antes de toda animação |
| Erros reais | Falha ao ativar o add-on mostra a causa; importação cancelada explica o motivo (licença/formato) |
| Pés pela malha | `analysis.FootMesh`: vértice da sola acompanhado ao longo do apoio; sem medidas fixas |
| Física por categoria | cabelo, saia, manga, cachecol, acessório; limite sincronizado com o simulador; **3 subpassos uniformes** |
| IK e proporções | Calibração contínua do joelho (15°→1°) com verificação; distâncias proporcionais à perna; velocidade por semelhança dinâmica |
| Testes | `tests/test_compat.py` (45 casos) parametrizados por 4 modelos + casos de recusa + 2 personagens |

## 2. Antes × depois
| Problema (auditoria) | Antes | Depois | Evidência |
|---|---|---|---|
| C1/C2 VRM 0.x perdia rosto e física em silêncio | aceito, sem aviso | **recusado** com instrução de reexportar como 1.0 | `test_refuses_vrm0`, `test_incompatible_model_is_refused_before_animation` |
| C3 trava da física no 2º modelo (corrida) | 524 ativações | 13 (saia empurrada pela coxa) | `metricas.json`, `test_twist_run_physics_no_longer_fights_limits` |
| — vibração de alta frequência (2º modelo, corrida) | 2.843 | 32 | idem |
| — vibração (Seed-san, corrida / salto) | 382 / 104 | 0 / 3 | `metricas.json` |
| C4 medição dos pés no 2º modelo | "3,07 cm flutuando" (falso) | 0,00 cm (malha) | `test_motion_per_model[...-twist]` |
| I1 erro do add-on engolido | "operador não encontrado" | causa real exibida | `test_addon_activation_error_shows_real_cause` |
| I2 medidas fixas em metros | testadas só 1,47–1,65 m | proporcionais; testado 1,18–2,06 m | `test_motion_per_model[...seed_x0.8/1.4]` |
| I3 joelho com 4 ângulos | sem verificação | contínuo + verificação (desvio ≤ 2 mm) | `knee_check` em todos os testes |
| I4 testes só com o Seed-san | 0 de compatibilidade | 45 (44 passam + 1 falha esperada documentada) | `tests/test_compat.py` |
| I5 licença | só "CANCELLED" | causa explicada; campos VRM 1.0 conferidos; licença personalizada pede revisão | testes de licença |
| I6 cadeias sem colisor | invisível | **AVISO** no verificador | `test_twist_sleeves_without_colliders_are_reported` |

## 3. Métricas finais por modelo (pés pela malha; física com os ajustes desta fase)
| Modelo | Plano | Pé apoiado desliza | Sola mais baixa (malha) | Pops | Joelho fora do plano | Física: vibração | Física: travas |
|---|---|---|---|---|---|---|---|
| Seed-san 1,47 m | M01-WALK | 0.03 cm | -0.25 cm | 0 | 2 mm | 0 | 0 |
| Seed-san 1,47 m | M02-RUN | 0.04 cm | -0.30 cm | 1 | 2 mm | 4 | 0 |
| Seed-san 1,47 m | M03-TURNS | 0.14 cm | -0.25 cm | 0 | 2 mm | 0 | 0 |
| Seed-san 1,47 m | M04-JUMP | 0.07 cm | -0.22 cm | 0 | 2 mm | 3 | 0 |
| Seed-san 1,47 m | M05-LOOK-GESTURE | 0.00 cm | -0.06 cm | 0 | 2 mm | 0 | 0 |
| Seed-san 1,47 m | M06-PICK-PLACE | 0.18 cm | -0.24 cm | 0 | 2 mm | 1 | 0 |
| Seed-san 1,47 m | M07-SIT-STAND | 0.02 cm | -0.13 cm | 0 | 2 mm | 0 | 0 |
| Seed-san 1,47 m | M08-COMBAT | 0.08 cm | -0.25 cm | 1 | 2 mm | 20 | 0 |
| Seed-san 1,47 m | M09-TRANSITIONS | 0.14 cm | -0.31 cm | 1 | 2 mm | 0 | 0 |
| 2º modelo (VRoid) 1,65 m | M01-WALK | 0.00 cm | -0.01 cm | 0 | 2 mm | 0 | 0 |
| 2º modelo (VRoid) 1,65 m | M02-RUN | 0.00 cm | -0.01 cm | 0 | 2 mm | 32 | 13 |
| 2º modelo (VRoid) 1,65 m | M03-TURNS | 0.00 cm | -0.01 cm | 0 | 2 mm | 6 | 0 |
| 2º modelo (VRoid) 1,65 m | M04-JUMP | 0.00 cm | -0.01 cm | 0 | 2 mm | 26 | 10 |
| 2º modelo (VRoid) 1,65 m | M05-LOOK-GESTURE | 0.00 cm | -0.00 cm | 0 | 2 mm | 4 | 0 |
| 2º modelo (VRoid) 1,65 m | M06-PICK-PLACE | 0.00 cm | -0.01 cm | 0 | 2 mm | 32 | 3 |
| 2º modelo (VRoid) 1,65 m | M07-SIT-STAND | 0.00 cm | -0.05 cm | 0 | 2 mm | 10 | 0 |
| 2º modelo (VRoid) 1,65 m | M08-COMBAT | 0.00 cm | -0.01 cm | 1 | 2 mm | 48 | 16 |
| 2º modelo (VRoid) 1,65 m | M09-TRANSITIONS | 0.00 cm | -0.01 cm | 0 | 2 mm | 45 | 18 |
| Manequim 1,18 m (vel. equivalente) | M01-WALK | 0.02 cm | -0.20 cm | 0 | 1 mm | 0 | 0 |
| Manequim 1,18 m (vel. equivalente) | M02-RUN | 0.02 cm | -0.24 cm | 5 | 1 mm | 0 | 0 |
| Manequim 1,18 m (vel. equivalente) | M04-JUMP | 0.06 cm | -0.17 cm | 0 | 1 mm | 2 | 0 |
| Manequim 1,18 m (vel. equivalente) | M06-PICK-PLACE | 0.13 cm | -0.20 cm | 0 | 1 mm | 1 | 0 |
| Manequim 1,18 m (vel. equivalente) | M07-SIT-STAND | 0.03 cm | -0.13 cm | 0 | 1 mm | 0 | 0 |
| Manequim 1,18 m (vel. equivalente) | M08-COMBAT | 0.11 cm | -0.21 cm | 1 | 1 mm | 18 | 0 |
| Manequim 2,06 m (vel. equivalente) | M01-WALK | 0.06 cm | -0.34 cm | 0 | 2 mm | 0 | 0 |
| Manequim 2,06 m (vel. equivalente) | M02-RUN | 0.09 cm | -0.42 cm | 1 | 2 mm | 6 | 0 |
| Manequim 2,06 m (vel. equivalente) | M04-JUMP | 0.10 cm | -0.30 cm | 0 | 2 mm | 0 | 0 |
| Manequim 2,06 m (vel. equivalente) | M06-PICK-PLACE | 0.15 cm | -0.34 cm | 0 | 2 mm | 0 | 0 |
| Manequim 2,06 m (vel. equivalente) | M07-SIT-STAND | 0.05 cm | -0.23 cm | 0 | 2 mm | 0 | 0 |
| Manequim 2,06 m (vel. equivalente) | M08-COMBAT | 0.10 cm | -0.35 cm | 2 | 2 mm | 21 | 0 |

Arquivo completo: `docs/fase3_1/metricas.json`. Reproduzir: `python tools/measure_shot.py story/tests/motion_lib.yaml --model <vrm> [--equivalent-speed]`.

## 4. Compatibilidade comprovada (com evidência)
- **VRM 1.0 exportado pelo VRoid** (2º modelo, ossos `J_Bip_*`/`J_Sec_*`): 9 planos da biblioteca, pés presos
  (0,00 cm), joelho calibrado (89°/91°), rosto, física de cabelo/saia/mangas, dois personagens na mesma cena.
- **Proporções**: 1,18 m, 1,47 m, 1,65 m, 2,06 m (perna 0,58–1,02 m) em andar, correr, saltar, pegar/colocar, sentar, combate.
- **Orientações de osso diferentes** (−90°, 89°, 91° de polo): calibração e verificação automáticas.
- **Recusa** de: VRM 0.x, arquivo não-VRM, licença sem modificação, osso obrigatório ausente, objeto escalado,
  fora da T-pose; aviso de licença personalizada.

## 5. NÃO comprovado (honesto)
- **Modelos com proporções não-uniformes** (ex.: pernas muito longas e tronco curto, a Vovó Hisae curvada): os
  manequins são escalas UNIFORMES do Seed-san; o 2º modelo cobre uma proporção diferente (perna 47% da altura vs 50%).
- **Cachecol** (cadeia longa, categoria `scarf`): parâmetros definidos, mas nenhum modelo de teste tem cachecol.
- **Colisores automáticos**: cadeias sem colisor são só avisadas, não corrigidas.
- **Personagens não-humanoides** (Tsumugi): fora do escopo do motor humanoide.
- **Modelos exportados pela própria autora no VRoid**: só serão comprovados quando existirem (fase futura).
- **Render final 1080p no Windows** com esses modelos.

## 6. Problemas ainda existentes
| Gravidade | Problema |
|---|---|
| Importante | Corrida de personagem pequeno (1,18 m) "em 2s": 5 picos de coxa (movimento rápido real em 3 poses por passo). Teste `xfail` estrito. Opção futura: animar em 1s planos rápidos de personagens pequenos |
| Importante | 2º modelo: abas de saia ainda tocam o limite de 130° na corrida/salto (10–18 vezes) e cabelo no impacto do combate (16) — limites sincronizados, sem vibração, mas desvio grande |
| Melhoria | Ações mais longas que seu intervalo no YAML invadem a seguinte (agora com AVISO) |
| Melhoria | Física ainda assentando no fim de alguns planos que terminam em movimento (M05/M06 do 2º modelo) |
| Melhoria | Interpenetração verificada por ossos, não pela malha |

## 7. Recomendação
O motor está **pronto para receber modelos de teste exportados pela autora no VRoid** (VRM 1.0), com verificação
automática e evidências reprodutíveis. Recomendo, antes de declarar prontidão para os personagens **definitivos**:
um ou dois **manequins exportados do VRoid pela própria autora** (sem serem personagens: proporções variadas, uma
saia, um cachecol de teste) passando por `check-model` e `tests/test_compat.py`. Isso cobre os itens não comprovados
do item 5 com os modelos reais do fluxo de produção.

## 8. Demonstrações
Em `docs/fase3_1/demos/` (perfil `demo`, 400×224, renderizadas na CPU da nuvem). O 2º modelo é de **teste**
(pixiv Inc., VRM Public License 1.0 — crédito obrigatório), não é personagem da série.

| Arquivo | Duração | O que mostra |
|---|---|---|
| `FASE3_1-COMPAT.mp4` | 30 s | Todas em sequência |
| `TWIST-M01-WALK.mp4` | 5,0 s | Caminhada do 2º modelo (VRoid): pés presos, saia e cabelo |
| `TWIST-M02-RUN.mp4` | 4,6 s | Corrida: cabelo esvoaçando, saia empurrada pela coxa, sem vibração |
| `TWIST-M08-COMBAT.mp4` | 6,3 s | Golpe, esquiva, tranco, golpe com o 2º modelo |
| `TWIST-M05-LOOK-GESTURE.mp4` | 9,0 s | Olhar e 5 gestos; rosto (piscadas) do 2º modelo |
| `MANEQUIM-1.18m-JUMP.mp4` | 2,7 s | Salto do manequim de 1,18 m (mesma câmera) |
| `MANEQUIM-2.06m-JUMP.mp4` | 2,7 s | Salto do manequim de 2,06 m (altura do Xogum) |

Gerar de novo: `python -m pipeline render story/tests/motion_lib.yaml --profile demo --out-suffix _twist --model assets/_external/VRM1_Constraint_Twist_Sample.vrm --shot ...`
