# Arquitetura

## Princípio: produção como código
Tudo que define o filme está em texto versionado (`story/`). A pipeline é determinística: o mesmo YAML gera o mesmo plano.
Isso permite que o Claude edite histórias, revise, re-renderize e compare — sem depender de interface gráfica.

## Módulos (`pipeline/`)
| Módulo | Responsabilidade |
|---|---|
| `schema.py` | Modelos pydantic da bíblia, personagens, cenários e planos; `validate_all` faz checagens de continuidade |
| `blender_env.py` | Cena limpa + ativação do add-on VRM incorporado |
| `rig.py` | `VrmCharacter`: importa VRM, mapeia ossos humanoides, converte rotações do espaço de repouso para o osso, lê expressões |
| `performer.py` | **Ator (Fase 3)**: ações → trajetória → passos → IK de pernas/braços → camadas → keyframes; objetos na mão |
| `locomotion.py` | **Planejador de passos (Fase 3)**: raiz em cadeia, passos orientados a eventos, pés presos ao chão |
| `clips.py` | **Clipes de tronco/cabeça/braços (Fase 3)** por ação, olhar distribuído, gestos, combate |
| `secondary.py` | **Física secundária (Fase 3)**: spring bones do VRM assadas frame a frame, auditoria, cadeias extras |
| `analysis.py` | **Métricas (Fase 3 / 3.1)**: pés medidos pela malha deformada, pops, interpenetração aproximada |
| `compat.py` | **Verificador de compatibilidade VRM (Fase 3.1)**: arquivo, licença, ossos, T-pose, escala, rosto, física |
| `motion.py` | Piscadas |
| `look.py` | Render (EEVEE/Cycles, GPU automática), céu, lua, preenchimento, recorte, névoa, cel-shading, Line Art |
| `location.py` | Cenário procedural "ruínas do templo" (semente fixa) |
| `camera.py` | Lente, movimento com easing, alvo, câmera na mão (ruído), profundidade de campo, seguir personagem |
| `build_shot.py` | Junta tudo: monta, anima corpo (em 2s) e rosto, renderiza, salva `.blend` |
| `assemble.py` | ffmpeg: frames → mp4 com grade, concatenação, folha de contato |
| `__main__.py` | CLI `validate / render / assemble` |

## Consistência de personagem
1. Um arquivo por personagem; todo plano importa o mesmo arquivo.
2. Movimentos e expressões são definidos de forma independente do modelo (espaço humanoide VRM + ligações de expressão),
   então trocar a dublê Seed-san pelo elenco definitivo do VRoid não exige reescrever planos.
3. `continuity` na ficha do personagem guarda estados fixos (figurino, ferimentos), checados pelo validador (a ampliar).

## Motor de movimento (Fase 3)
Ver `docs/fase3/BIBLIOTECA_DE_MOVIMENTOS.md` e `docs/fase3/RELATORIO_TECNICO.md`.

## Compatibilidade de modelos (Fase 3.1)
Todo VRM passa por `compat.py` antes de animar (`python -m pipeline check-model <vrm>`). Ver
`docs/fase3_1/RELATORIO_COMPATIBILIDADE.md` e `docs/fase3_1/REQUISITOS_DE_MODELO.md`.

## Próximas extensões previstas
Biblioteca de ações capturadas (BVH/mocap livre) como camada opcional, Piper TTS + Rhubarb lip sync,
cenários `.blend` feitos à mão, pós-produção (bloom/glare via compositor), Remotion opcional para títulos.
