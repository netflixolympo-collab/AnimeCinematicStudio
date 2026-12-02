# Instruções para o Claude neste projeto

## Preferências da usuária
- Responder em português do Brasil.
- **Ao final de toda resposta, enviar a resposta também dentro de um bloco de código (```` ```markdown ````) para ela copiar pelo celular.**
- Respeitar as etapas de aprovação de `docs/ROADMAP.md`: não avançar de fase nem produzir episódios sem aprovação explícita.
- Não usar serviços pagos ou APIs com custo (ex.: ElevenLabs, geradores de vídeo por IA) sem autorização explícita.
- SIDONIA (`docs/FUTURE_UNIVERSE.md`) é só uma ideia futura: nunca antecipar elementos espaciais em YAMIKAZE, nunca definir
  sobreviventes/destinos e nunca produzir conteúdo dela sem pedido explícito.
- Não presumir acesso ao computador Windows dela; tudo que for para Windows vai como script + instrução.

## Regras técnicas
- A história em `story/` é a fonte da verdade. Mudou a cena? Edite o YAML e re-renderize; nunca edite `.blend` gerado à mão.
- Personagens existem uma única vez (`assets/characters/<id>/`); nunca duplicar/alterar o modelo por plano.
- Rotações de osso são escritas no espaço de repouso do armature (personagem olha para -Y, X = esquerda dele, Z = cima);
  use `VrmCharacter.set_rot` — ver `pipeline/rig.py`.
- Expressões vêm das ligações do VRM (`expression_targets`), não de nomes de shape keys de um modelo específico.
- Blender 5.x usa ações em camadas: para F-curves use `camera._fcurves(obj)`.
- Sempre rodar `uv run python -m pipeline story-check`, `uv run python -m pipeline validate ...` e `uv run pytest -q` antes de renderizar.
- Fichas com `status: proposta` NÃO recebem modelo 3D nem entram em planos.
- `status: aprovado` = CONCEITO aprovado (Fase 2, 02/12/2026). Modelo 3D final precisa de aprovação própria (`model_approval`).
- Mitologia, personagens, cenários e acontecimentos aprovados (story/) só mudam com autorização explícita da autora.
- YAMIKAZE é independente: não conectar a nenhum outro projeto, jogo ou franquia.
- `seed_san` é dublê técnica (`status: tecnico`) e nunca aparece na série.
- Mudou algo em `story/`? Rode `uv run python -m pipeline bible` para regenerar `docs/bible/` (nunca editar esses arquivos à mão).
- Mudança visual permanente de personagem/cenário = `continuity_events` no episódio + trava em `continuity` da ficha.
- Movimento (Fase 3): nunca animar pernas por rotação; usar ações do ator (`performer.py`), que planeja passos
  e resolve pernas por IK. Antes de renderizar movimento novo: `python tools/measure_shot.py` (pés < 0,5 cm, sem pops).
- Física de cabelo/tecido = spring bones do VRM (via `secondary.py`); cadeias extras na ficha técnica (`secondary_chains`).
- Fase 3.1: todo modelo novo passa por `python -m pipeline check-model <vrm>` (só VRM 1.0). Nunca declarar um modelo
  compatível sem rodar `tests/test_compat.py` com ele. Física por categoria (cabelo/saia/manga/cachecol/acessório).
- Modelos de TESTE externos ficam em `assets/_external/` (ignorado pelo Git; `tools/fetch_test_models.py`). Não versionar.
- Na nuvem: só perfis `preview`/`demo`; renderizar um `--still` antes da animação inteira; conferir o quadro visualmente.
- Todo asset de terceiros precisa de licença registrada em `docs/CREDITOS.md`.
- Commits pequenos e frequentes; o ambiente de nuvem é efêmero.
