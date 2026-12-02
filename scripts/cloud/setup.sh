#!/usr/bin/env bash
# Setup no ambiente de nuvem (Linux, sem GPU). EEVEE roda via Mesa (llvmpipe, renderização por software).
set -euo pipefail
cd "$(dirname "$0")/../.."
if command -v apt-get >/dev/null; then
  apt-get update -qq && apt-get install -y -qq libegl1 libgl1-mesa-dri libegl-mesa0 libgles2 ffmpeg >/dev/null
fi
command -v uv >/dev/null || { echo "instale o uv: https://docs.astral.sh/uv/"; exit 1; }
uv sync
uv run python -c "import bpy; print('Blender', bpy.app.version_string)"
uv run pytest -q
