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
HEX = r"^#[0-9a-fA-F]{6}$"
Status = Literal["tecnico", "proposta", "aprovado"]
# tecnico  = dublê só para testes da pipeline (não aparece na série)
# proposta = ficha apresentada, aguardando aprovação; não tem modelo 3D definitivo
# aprovado = CONCEITO aprovado (narrativa + visual). O modelo 3D final é aprovado à parte (model_approval)


class Ability(Strict):
    name: str
    description: str
    visual_fx: str  # como a habilidade aparece na tela (cor, forma, som)


class CharacterVisual(Strict):
    silhouette: str  # o que torna a silhueta reconhecível mesmo em preto
    hair: str
    eyes: str
    outfit: str
    accessories: list[str] = []
    props: list[str] = []  # armas/objetos que precisam ser modelados à parte (Blender)
    palette: dict[str, str] = {}  # nome -> #RRGGBB
    signature_pose: str = ""
    signature_expression: str = ""
    motion_style: str = ""  # como se move (para a biblioteca de movimentos)
    vroid_notes: str = ""  # instruções para montar no VRoid Studio
    references: list[str] = []  # referências artísticas (estilo, não cópia)

    @model_validator(mode="after")
    def _hex(self):
        import re

        for k, v in self.palette.items():
            if not re.match(HEX, v):
                raise ValueError(f"cor '{k}' inválida: {v} (use #RRGGBB)")
        return self


class SpringChain(Strict):
    """Cadeia de ossos extra com física (tecido solto, cordas, cachecol, mangas)."""
    name: str
    bones: list[str]
    stiffness: float = 1.0
    drag: float = 0.4
    gravity: float = 0.6
    hit_radius: float = 0.02
    category: Literal["hair", "skirt", "sleeve", "scarf", "accessory"] | None = None


class Character(Strict):
    id: str
    name: str
    status: Status = "proposta"
    approval: str = ""  # registro da aprovação vigente do conceito
    approval_history: list[str] = []  # todas as propostas, aprovações e revisões, em ordem
    review_notes: list[str] = []  # pendências/conflitos que aguardam decisão da autora
    model: str | None = None  # caminho relativo à raiz do projeto (.vrm)
    model_approval: str = ""  # registro da aprovação do MODELO 3D (separada da ficha)
    credit: str = ""
    license: str = ""
    role: str = ""
    character_class: Literal["ninja", "mago", "nenhuma", "corrompido", "espirito"] = "nenhuma"
    alias: str = ""
    age: str = ""
    faction: str = ""
    height_m: float = 1.5
    personality: list[str] = []
    backstory: str = ""
    motivation: str = ""
    fear: str = ""
    arc: str = ""  # arco pessoal na temporada
    abilities: list[Ability] = []
    relationships: dict[str, str] = {}  # id de outro personagem -> relação
    voice: str = ""
    visual: CharacterVisual | None = None
    default_expression: str = "neutral"
    continuity: dict[str, str] = {}  # travas: coisas que NUNCA mudam sem evento registrado
    secondary_chains: list[SpringChain] = []  # física extra além das spring bones do próprio VRM
    spring_categories: dict[str, Literal["hair", "skirt", "sleeve", "scarf", "accessory"]] = {}  # cadeia -> categoria

    def model_path(self) -> Path | None:
        return ROOT / self.model if self.model else None


class Location(Strict):
    id: str
    name: str
    status: Status = "proposta"
    approval: str = ""
    generator: Literal["procedural_ruins", "test_stage", "planejado"] = "planejado"
    seed: int = 7
    lighting: Literal["moonlit", "ember_dusk"] = "moonlit"
    lighting_mood: str = ""  # preset narrativo de story/world/look.yaml
    fog_density: float = 0.02
    region: str = ""
    description: str = ""
    landmarks: list[str] = []
    palette: dict[str, str] = {}
    continuity: dict[str, str] = {}


# ---------- Planos ----------
class ExpressionKey(Strict):
    frame: int
    expression: str  # neutral, happy, angry, sad, relaxed, surprised
    weight: float = 1.0


ActionType = Literal["idle", "walk", "run", "turn", "look", "jump", "pick", "place", "sit", "stand",
                     "gesture", "attack", "dodge", "hit", "cast"]


class CharacterAction(Strict):
    type: ActionType
    start: int = 1
    end: int | None = None
    speed: float | None = None  # walk/run: m/s (padrão 1.2 / 3.6)
    path: list[Vec2] = []  # walk/run: pontos a seguir; para no último
    to_yaw_deg: float | None = None  # turn: direção final (0 = olhando para -Y)
    look_at: Vec3 | None = None  # look: ponto no mundo
    look_yaw_deg: float = 0.0  # look: ângulo relativo ao corpo (se não houver look_at)
    look_pitch_deg: float = 0.0
    height: float = 0.45  # jump: altura do salto (m)
    distance: float = 0.0  # jump/attack: avanço (m)
    direction: Literal["left", "right", "back", "forward"] = "left"  # dodge / hit
    name: str = "wave"  # gesture: wave | point | nod | shrug | bow
    prop: str | None = None  # pick/place: id do objeto
    place_at: Vec3 | None = None  # place: onde soltar
    seat: str | None = None  # sit: id do assento


class Prop(Strict):
    """Objeto de cena simples para testes (caixa, lâmina, assento, esfera)."""
    id: str
    kind: Literal["box", "blade", "seat", "orb"]
    position: Vec3 = (0.0, 0.0, 0.0)
    size: Vec3 = (0.2, 0.2, 0.2)
    yaw_deg: float = 0.0
    held_by: str | None = None  # id do personagem que segura desde o início (ex.: lâmina)
    hand: Literal["left", "right"] = "right"


class CharacterInShot(Strict):
    id: str
    position: Vec2 = (0.0, 0.0)
    facing_deg: float = 0.0  # 0 = olhando para -Y (para a câmera padrão)
    actions: list[CharacterAction] = [CharacterAction(type="idle")]
    expressions: list[ExpressionKey] = []
    blink: bool = True
    talking: list[tuple[int, int]] = []  # intervalos de frames com boca animada (placeholder até o lip sync)
    secondary_motion: bool = True  # física de cabelo/partes soltas (spring bones), assada frame a frame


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
    props: list[Prop] = []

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
        mp = c.model_path()
        if mp is not None and not mp.exists():
            problems.append(f"personagem {c.id}: modelo não encontrado: {c.model}")
    seen = set()
    for s in shots.shots:
        if s.id in seen:
            problems.append(f"{s.id}: id duplicado")
        seen.add(s.id)
        if s.location not in locs:
            problems.append(f"{s.id}: cenário desconhecido '{s.location}'")
        elif locs[s.location].generator == "planejado":
            problems.append(f"{s.id}: cenário '{s.location}' ainda é só planejado (sem gerador/arquivo)")
        for c in s.characters:
            if c.id not in chars:
                problems.append(f"{s.id}: personagem desconhecido '{c.id}'")
            elif chars[c.id].model is None:
                problems.append(f"{s.id}: '{c.id}' ainda não tem modelo 3D (status: {chars[c.id].status})")
            for k in c.expressions:
                if k.expression not in EXPRESSIONS:
                    problems.append(f"{s.id}: expressão desconhecida '{k.expression}'")
        if s.camera.follow and s.camera.follow not in {c.id for c in s.characters}:
            problems.append(f"{s.id}: câmera segue '{s.camera.follow}', que não está no plano")
    if "preview" not in bible.render_profiles:
        problems.append("series_bible: falta o perfil de render 'preview'")
    return problems
