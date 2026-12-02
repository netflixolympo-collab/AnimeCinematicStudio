# Transferir para o Windows (GTX 1660 Super)

## 1. Instalar (uma vez)
1. Atualize o driver NVIDIA (versão recente, Studio ou Game Ready).
2. Abra o **PowerShell** e clone o repositório:
   ```powershell
   cd $HOME\Documents
   git clone https://github.com/<seu-usuario>/AnimeCinematicStudio.git
   cd AnimeCinematicStudio
   ```
   (Sem git? `winget install Git.Git` e reabra o PowerShell.)
3. Rode o setup (instala git, uv, ffmpeg via winget; Python 3.13 e Blender 5.3 como `bpy` dentro de `.venv`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\windows\setup.ps1
   ```

## 2. Testar
```powershell
scripts\windows\render.ps1 -Shot SHOT-T01 -Still 60                 # 1 quadro preview
scripts\windows\render.ps1 -Profile final -Shot SHOT-T01 -Still 60  # 1 quadro 1080p na GPU
scripts\windows\render.ps1 -Profile final                           # os 3 planos em 1080p + montagem
```
Resultado em `out\TECH-TEST\final\`. Anote o tempo por quadro que aparece no log (vamos usar para planejar episódios).

## 3. Abrir no Blender com interface (opcional)
- `winget install BlenderFoundation.Blender` (use a versão 5.3 ou superior — a 5.2 LTS pode não abrir arquivos salvos pela 5.3).
- Renderize com `-SaveBlend` e abra `out\...\SHOT-T01\SHOT-T01.blend`.
- Para editar personagens VRM no Blender com interface, instale o add-on VRM pelo menu
  *Edit → Preferences → Get Extensions → "VRM format"*.

## Fase 3 no Windows
```powershell
uv run python -m pipeline render story\tests\motion_lib.yaml --profile final   # demonstrações de movimento em 1080p
uv run python tools\measure_shot.py story\tests\motion_lib.yaml              # métricas (não precisa de GPU)
uv run pytest -q                                                              # inclui os testes de movimento
```

## Fase 3.1 no Windows (compatibilidade de modelos)
```powershell
uv run python tools\fetch_test_models.py                     # baixa o 2º modelo de teste (não vai para o Git)
uv run python -m pipeline check-model caminho\do\modelo.vrm   # verifica qualquer VRM antes de usar
uv run pytest -q tests\test_compat.py                         # bateria de compatibilidade (~17 min na nuvem)
```
Ao exportar do VRoid Studio para este projeto: **VRM 1.0**, T-pose, sem alterar escala, licença própria e
colisores nas roupas soltas — ver `docs/fase3_1/REQUISITOS_DE_MODELO.md`.

## Notas sobre a GTX 1660 Super (6 GB)
- EEVEE é o motor principal (rápido, ideal para toon).
- Cycles também funciona via CUDA/OptiX (sem núcleos RT, então mais lento); é detectado automaticamente.
- Se faltar VRAM em 1080p: reduza `eevee_samples` no perfil `final` ou desligue `volumetrics`.
- Caminhos no código usam `pathlib`, então funcionam no Windows sem mudanças.
