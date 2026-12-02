"""AnimeCinematicStudio: pipeline de produção de anime 3D a partir de arquivos de história (YAML)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORY = ROOT / "story"
ASSETS = ROOT / "assets"
OUT = ROOT / "out"
THIRD_PARTY = ROOT / "third_party"
