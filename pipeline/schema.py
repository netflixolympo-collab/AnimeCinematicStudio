"""Esquema dos arquivos de história. Tudo que entra no Blender passa por aqui primeiro."""
from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import ROOT, STORY

Vec2 = tuple[float, float]
Vec3 = tuple[float, float, float]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- Bíblia da série ----------
class Resolution(Strict):
    width: int
    height: int


class RenderProfile(Strict):
    engine: Literal["BLENDER_EEVEE", "CYCLES", "BLENDER_WORKBENCH"] = "BLENDER_EEVEE"
    resolution: Resolution
    eevee_samples: int = 16
    frame_step: int = 1  # >1 só para prévias: renderiza 1 a cada N quadros e repete o anterior
    cycles_samples: int = 64
    volumetrics: bool = True
    line_art: bool = True


class Style(Strict):
    fps: int = 24
    animate_on_twos: bool = True
    view_transform: str = "Standard"
    grade: str = "dark_fantasy"


class SeriesBible(Strict):
    title: str
    logline: str
    tone: list[str]
    style: Style
    palette: dict[str, str]
    render_profiles: dict[str, RenderProfile]
    visual_rules: list[str] = []


# ---------- Personagens e cenários ----------
class Character(Strict):
    id: str
    name: str
    model: str  # caminho relativo à raiz do projeto (.vrm)
    credit: str
    license: str
    role: str = ""
    height_m: float = 1.5
    personality: list[str] = []
    default_expression: str = "neutral"
    continuity: dict[str, str] = {}  # estado fixo: roupa, cicatrizes, arma...

    def model_path(self) -> Path:
        return ROOT / self.model


class Location(Strict):
    id: str
    name: str
    generator: Literal["procedural_ruins"]
    seed: int = 7
    lighting: Literal["moonlit", "ember_dusk"] = "moonlit"
    fog_density: float = 0.02
    description: str = ""


# ---------- Planos ----------
class ExpressionKey(Strict):
    frame: int
    expression: str  # neutral, happy, angry, sad, relaxed, surprised
    weight: float = 1.0


class CharacterAction(Strict):
    type: Literal["idle", "walk", "cast", "look"]
    start: int = 1
    end: int | None = None
    speed: float = 1.0  # walk: metros/segundo
    look_yaw_deg: float = 0.0


class CharacterInShot(Strict):
    id: str
    position: Vec2 = (0.0, 0.0)
    facing_deg: float = 0.0  # 0 = olhando para -Y (para a câmera padrão)
    actions: list[CharacterAction] = [CharacterAction(type="idle")]
    expressions: list[ExpressionKey] = []
    blink: bool = True
    talking: list[tuple[int, int]] = []  # intervalos de frames com boca animada (placeholder até o lip sync)


class CameraKey(Strict):
    position: Vec3
    target: Vec3


class Camera(Strict):
    lens_mm: float = 35.0
    start: CameraKey
    end: CameraKey | None = None
    easing: Literal["linear", "ease"] = "ease"
    handheld: float = 0.0  # amplitude do tremor em metros
    dof_fstop: float | None = None
    follow: str | None = None  # id do personagem a seguir (alvo acompanha os quadris)


class Shot(Strict):
    id: str = Field(pattern=r"^SHOT-[A-Z0-9-]+$")
    description: str
    location: str
    frames: int = Field(gt=0)
    characters: list[CharacterInShot]
    camera: Camera

    @model_validator(mode="after")
    def _frames_in_range(self):
        for c in self.characters:
            for k in c.expressions:
                if not 1 <= k.frame <= self.frames:
                    raise ValueError(f"{self.id}: expressão de {c.id} no frame {k.frame} fora de 1..{self.frames}")
            for a in c.actions:
                end = a.end or self.frames
                if not 1 <= a.start <= end <= self.frames:
                    raise ValueError(f"{self.id}: ação {a.type} de {c.id} com intervalo inválido")
        return self


class ShotList(Strict):
    sequence: str
    shots: list[Shot]


# ---------- Carregamento ----------
def _load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_bible() -> SeriesBible:
    return SeriesBible(**_load_yaml(STORY / "series_bible.yaml"))


def load_characters() -> dict[str, Character]:
    out = {}
    for p in sorted((STORY / "characters").glob("*.yaml")):
        c = Character(**_load_yaml(p))
        out[c.id] = c
    return out


def load_locations() -> dict[str, Location]:
    out = {}
    for p in sorted((STORY / "locations").glob("*.yaml")):
        loc = Location(**_load_yaml(p))
        out[loc.id] = loc
    return out


def load_shots(path: Path) -> ShotList:
    return ShotList(**_load_yaml(path))


EXPRESSIONS = {"neutral", "happy", "angry", "sad", "relaxed", "surprised"}


def validate_all(shots_path: Path) -> list[str]:
    """Valida esquema + continuidade. Retorna lista de problemas (vazia = ok)."""
    problems: list[str] = []
    bible = load_bible()
    chars = load_characters()
    locs = load_locations()
    shots = load_shots(shots_path)
    for c in chars.values():
        if not c.model_path().exists():
            problems.append(f"personagem {c.id}: modelo não encontrado: {c.model}")
    seen = set()
    for s in shots.shots:
        if s.id in seen:
            problems.append(f"{s.id}: id duplicado")
        seen.add(s.id)
        if s.location not in locs:
            problems.append(f"{s.id}: cenário desconhecido '{s.location}'")
        for c in s.characters:
            if c.id not in chars:
                problems.append(f"{s.id}: personagem desconhecido '{c.id}'")
            for k in c.expressions:
                if k.expression not in EXPRESSIONS:
                    problems.append(f"{s.id}: expressão desconhecida '{k.expression}'")
        if s.camera.follow and s.camera.follow not in {c.id for c in s.characters}:
            problems.append(f"{s.id}: câmera segue '{s.camera.follow}', que não está no plano")
    if "preview" not in bible.render_profiles:
        problems.append("series_bible: falta o perfil de render 'preview'")
    return problems
