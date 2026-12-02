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
| `motion.py` | Ciclos procedurais: `idle`, `walk`, `cast`; piscadas |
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

## Próximas extensões previstas
IK de pés (sem deslizar), spring bones (cabelo/roupa), biblioteca de ações em `.blend`/BVH, Piper TTS + Rhubarb lip sync,
cenários `.blend` feitos à mão, pós-produção (bloom/glare via compositor), Remotion opcional para títulos.
