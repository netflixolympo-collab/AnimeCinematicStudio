# AnimeCinematicStudio

Estúdio automatizado de animação **anime 3D cinematográfico de fantasia sombria**, feito para ser dirigido pelo Claude Code.
Primeira série: **YAMIKAZE — O Selo Partido**, um universo original e independente.
A história é escrita em arquivos YAML; a pipeline em Python monta cada plano no **Blender (como biblioteca, sem interface)**,
anima personagens **com esqueleto de verdade** (não só imagens com movimento de câmera), renderiza e monta o vídeo com ffmpeg.

> Estado atual: **Fase 3.1 concluída, aguardando aprovação** — compatibilidade de modelos VRM (`docs/fase3_1/`). Fase 3: biblioteca de movimentos (`docs/fase3/`). Fase 2 aprovada (bíblia em `docs/bible/BIBLIA.md`). Ver `docs/fase3/`. Nenhum episódio foi produzido (cada fase precisa de aprovação, ver `docs/ROADMAP.md`).

## Como funciona

```
story/*.yaml  ──validar──►  pipeline (Python + bpy)  ──►  Blender monta o plano  ──►  EEVEE renderiza  ──►  ffmpeg  ──►  out/*.mp4
 (bíblia, personagens,         schema.py                 cenário, personagem VRM,       PNGs                grade de cor,
  cenários, planos)                                       animação, câmera, luzes                             concatenação
```

- **Personagens consistentes:** cada personagem é um único arquivo `.vrm` em `assets/characters/`, importado em todo plano.
- **Animação real:** ciclos procedurais aplicados osso a osso (caminhada, respiração, gesto de conjurar), expressões e piscadas
  pelas *shape keys* do próprio VRM, corpo animado "em 2s" como no anime.
- **Visual:** materiais MToon (toon) dos personagens, cel-shading no cenário, contorno Line Art, luz de lua de três quartos
  com recorte violeta, grade de cor "dark_fantasy".

## Começar

| Onde | Comando |
|---|---|
| Nuvem (Linux, sem GPU) | `scripts/cloud/setup.sh` |
| Windows (GTX 1660 Super) | `powershell -ExecutionPolicy Bypass -File scripts\windows\setup.ps1` — ver `docs/WINDOWS.md` |

```bash
uv run python -m pipeline validate story/tests/tech_test.yaml
uv run python -m pipeline render   story/tests/tech_test.yaml --shot SHOT-T01 --still 60   # um quadro
uv run python -m pipeline render   story/tests/tech_test.yaml                              # todos os planos
uv run python -m pipeline assemble story/tests/tech_test.yaml                              # junta os planos
uv run python -m pipeline story-check                                         # valida bíblia e continuidade
uv run python -m pipeline bible                                               # gera docs/bible/
uv run pytest -q
```

Perfis de render (em `story/series_bible.yaml`): `preview` (480×270, nuvem) e `final` (1920×1080, GPU).

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `story/world/` | Universo (mitologia, poderes, facções) e identidade visual global |
| `story/characters/` | Fichas de personagem (status: tecnico / proposta / aprovado) |
| `story/locations/` | Cenários |
| `story/arcs/` | Temporadas, arcos e episódios |
| `story/continuity.yaml` | Regras de continuidade |
| `story/tests/` | Planos de teste técnico da pipeline |
| `docs/bible/` | Bíblia legível e painel de paletas — GERADOS por `python -m pipeline bible` |
| `assets/` | Modelos `.vrm`, futuros cenários `.blend`, biblioteca de ações |
| `pipeline/` | Código: esquema, rig, movimentos, visual, cenário, câmera, montagem |
| `third_party/io_scene_vrm/` | Add-on VRM para Blender (MIT), versão fixada — ver `docs/CREDITOS.md` |
| `scripts/` | Setup e render para nuvem e Windows |
| `docs/` | Arquitetura, roadmap, guia Windows, limitações da nuvem, créditos |
| `out/` | Renders (não versionados) |

## Créditos
Personagem de teste: **Seed-san model by VirtualCast, Inc.** (VRM Public License 1.0). Detalhes em `docs/CREDITOS.md`.
