"""Bíblia da série: modelos, validação cruzada e geração de documentos legíveis.

Fonte da verdade: story/world/*.yaml, story/characters, story/locations, story/arcs, story/continuity.yaml.
Saída gerada (não editar à mão): docs/bible/BIBLIA.md e docs/bible/paletas.svg.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, model_validator

from . import ROOT, STORY
from .schema import HEX, Ability, _load_yaml, load_characters, load_locations

DOCS = ROOT / "docs" / "bible"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _check_hex(d: dict[str, str], where: str):
    for k, v in d.items():
        if not re.match(HEX, v):
            raise ValueError(f"{where}: cor '{k}' inválida: {v}")


# ---------------- universo ----------------
class ClassInfo(Strict):
    name: str
    philosophy: str
    techniques: list[Ability]
    color_code: str
    animation_language: str


class ComboInfo(Strict):
    name: str
    description: str
    visual_fx: str


class PowerSystem(Strict):
    centelha: str
    classes: dict[str, Any]
    gameplay_note: str = ""

    @model_validator(mode="after")
    def _classes(self):
        for k in ("ninja", "mago"):
            if k not in self.classes:
                raise ValueError(f"power_system.classes precisa de '{k}'")
            ClassInfo(**self.classes[k])
        if "combo" in self.classes:
            ComboInfo(**self.classes["combo"])
        return self


class Faction(Strict):
    id: str
    name: str
    type: str
    summary: str
    symbol: str
    colors: list[str]

    @model_validator(mode="after")
    def _c(self):
        _check_hex({str(i): c for i, c in enumerate(self.colors)}, f"facção {self.id}")
        return self


class Creature(Strict):
    id: str
    name: str
    description: str
    tiers: list[str] = []
    visual_rule: str = ""


class Universe(Strict):
    approval: str = ""
    working_title: str
    ip_notice: str
    format: dict[str, Any]
    premise: str
    themes: list[str]
    tone: list[str]
    mythology: dict[str, str]
    timeline: list[dict[str, str]]
    power_system: PowerSystem
    factions: list[Faction]
    creatures: list[Creature]
    glossary: dict[str, str]


# ---------------- visual ----------------
class Look(Strict):
    approval: str = ""
    style_summary: str
    global_palette: dict[str, str]
    color_rules: list[str]
    region_palettes: dict[str, dict[str, str]]
    lighting_moods: dict[str, dict[str, str]]
    art_references: list[str]
    camera_language: list[str]
    vfx_rules: list[str]
    frame_formats: dict[str, str]

    @model_validator(mode="after")
    def _c(self):
        _check_hex(self.global_palette, "global_palette")
        for r, p in self.region_palettes.items():
            _check_hex(p, f"região {r}")
        return self


# ---------------- temporada ----------------
class ContinuityEvent(Strict):
    character: str | None = None
    location: str | None = None
    key: str
    change: str

    @model_validator(mode="after")
    def _one(self):
        if (self.character is None) == (self.location is None):
            raise ValueError("evento de continuidade precisa de 'character' OU 'location'")
        return self


class Showcase(Strict):
    class_: Literal["ninja", "mago", "ambos", "vilao"]
    skills: list[str]
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    def __init__(self, **data):
        if "class" in data:
            data["class_"] = data.pop("class")
        super().__init__(**data)


class Episode(Strict):
    id: str
    arc: str
    title: str
    logline: str
    beats: list[str]
    characters: list[str]
    locations: list[str]
    showcase: Showcase
    hook: str
    continuity_events: list[ContinuityEvent] = []


class Arc(Strict):
    id: str
    title: str
    episodes: list[str]
    goal: str


class Season(Strict):
    approval: str = ""
    season: int
    title: str
    episode_length_s: int
    summary: str
    arcs: list[Arc]
    episodes: list[Episode]


class Continuity(Strict):
    approval: str = ""
    rules: dict[str, list[str]]
    threads_state: dict[str, dict[str, Any]]


# ---------------- carregar + validar ----------------
def load_universe() -> Universe:
    return Universe(**_load_yaml(STORY / "world" / "universe.yaml"))


def load_look() -> Look:
    return Look(**_load_yaml(STORY / "world" / "look.yaml"))


def load_seasons() -> list[Season]:
    return [Season(**_load_yaml(p)) for p in sorted((STORY / "arcs").glob("season_*.yaml"))]


def load_continuity() -> Continuity:
    return Continuity(**_load_yaml(STORY / "continuity.yaml"))


def validate_story() -> list[str]:
    """Checagens cruzadas entre universo, fichas, cenários, temporada e continuidade."""
    problems: list[str] = []
    try:
        uni, look, seasons, _ = load_universe(), load_look(), load_seasons(), load_continuity()
        chars, locs = load_characters(), load_locations()
    except Exception as exc:  # erro de esquema: mostra e para
        return [f"esquema: {exc}"]

    factions = {f.id for f in uni.factions}
    if len(factions) != len(uni.factions):
        problems.append("facções com id duplicado")
    for c in chars.values():
        if c.faction and c.faction not in factions:
            problems.append(f"{c.id}: facção desconhecida '{c.faction}'")
        for other in c.relationships:
            if other not in chars:
                problems.append(f"{c.id}: relação com personagem desconhecido '{other}'")
        if c.status == "proposta" and c.model:
            problems.append(f"{c.id}: é proposta e já tem modelo — aprovar a ficha antes de criar o personagem")
        if c.status == "aprovado" and not c.approval:
            problems.append(f"{c.id}: aprovado sem registro de aprovação (campo approval)")
        if c.status == "aprovado" and c.model and not c.model_approval:
            problems.append(f"{c.id}: tem modelo 3D sem aprovação do modelo (model_approval) — conceito aprovado não é modelo aprovado")
        if c.status != "tecnico" and c.visual is None:
            problems.append(f"{c.id}: ficha sem identidade visual")
    for loc in locs.values():
        if loc.lighting_mood and loc.lighting_mood not in look.lighting_moods:
            problems.append(f"cenário {loc.id}: lighting_mood desconhecido '{loc.lighting_mood}'")
        if loc.region and loc.region not in look.region_palettes:
            problems.append(f"cenário {loc.id}: região desconhecida '{loc.region}'")

    for s in seasons:
        ep_ids = [e.id for e in s.episodes]
        if len(set(ep_ids)) != len(ep_ids):
            problems.append(f"temporada {s.season}: episódios duplicados")
        arc_ids = {a.id for a in s.arcs}
        listed = [e for a in s.arcs for e in a.episodes]
        if sorted(listed) != sorted(ep_ids):
            problems.append(f"temporada {s.season}: episódios dos arcos não batem com a lista de episódios")
        for e in s.episodes:
            if e.arc not in arc_ids:
                problems.append(f"{e.id}: arco desconhecido '{e.arc}'")
            for cid in e.characters:
                if cid not in chars:
                    problems.append(f"{e.id}: personagem desconhecido '{cid}'")
                elif chars[cid].status == "tecnico":
                    problems.append(f"{e.id}: '{cid}' é dublê técnica e não pode entrar na série")
            for lid in e.locations:
                if lid not in locs:
                    problems.append(f"{e.id}: cenário desconhecido '{lid}'")
            for ev in e.continuity_events:
                if ev.character:
                    if ev.character not in chars:
                        problems.append(f"{e.id}: evento de personagem desconhecido '{ev.character}'")
                    elif ev.key not in chars[ev.character].continuity:
                        problems.append(f"{e.id}: '{ev.key}' não é uma trava de continuidade de {ev.character}")
                    elif ev.character not in e.characters:
                        problems.append(f"{e.id}: evento muda {ev.character}, que não está no episódio")
                else:
                    if ev.location not in locs:
                        problems.append(f"{e.id}: evento em cenário desconhecido '{ev.location}'")
                    elif ev.key not in locs[ev.location].continuity:
                        problems.append(f"{e.id}: '{ev.key}' não é uma trava de continuidade de {ev.location}")
    return problems


# ---------------- documentos gerados ----------------
def _swatches(p: dict[str, str]) -> str:
    return " ".join(f"`{k} {v}`" for k, v in p.items())


def write_markdown(out: Path = DOCS / "BIBLIA.md") -> Path:
    uni, look, seasons, cont = load_universe(), load_look(), load_seasons(), load_continuity()
    chars = {k: c for k, c in load_characters().items() if c.status != "tecnico"}
    locs = {k: v for k, v in load_locations().items() if v.status != "tecnico"}
    L: list[str] = []
    a = L.append
    a(f"# {uni.working_title} — Bíblia da Série\n")
    a("> Documento GERADO a partir de `story/` (`python -m pipeline bible`). Não edite aqui: edite os YAML.\n")
    a(f"**Propriedade:** {uni.ip_notice}  \n**Status:** {uni.approval or 'proposta, aguardando aprovação.'}\n")
    a("## 1. Formato\n")
    for k, v in uni.format.items():
        a(f"- **{k}:** {v if not isinstance(v, list) else ', '.join(map(str, v))}")
    a("\n## 2. Premissa\n\n" + uni.premise.strip() + "\n")
    a("**Temas:**\n" + "\n".join(f"- {t}" for t in uni.themes) + "\n")
    a("**Tom:**\n" + "\n".join(f"- {t}" for t in uni.tone) + "\n")
    a("## 3. Mitologia\n")
    for k, v in uni.mythology.items():
        a(f"### {k.replace('_', ' ').capitalize()}\n{v.strip()}\n")
    a("### Linha do tempo\n| Era | Evento |\n|---|---|")
    for t in uni.timeline:
        a(f"| {t['era']} | {t['event']} |")
    ps = uni.power_system
    a("\n## 4. Sistema de poder\n\n" + ps.centelha.strip() + "\n")
    for key in ("ninja", "mago"):
        ci = ClassInfo(**ps.classes[key])
        a(f"### {ci.name}\n*{ci.philosophy}*\n\n| Técnica | O que faz | Na tela |\n|---|---|---|")
        for t in ci.techniques:
            a(f"| {t.name} | {t.description} | {t.visual_fx} |")
        a(f"\n- **Cores:** {ci.color_code}\n- **Animação:** {ci.animation_language}\n")
    if "combo" in ps.classes:
        co = ComboInfo(**ps.classes["combo"])
        a(f"### {co.name}\n{co.description}\n\n*Na tela:* {co.visual_fx}\n")
    if ps.gameplay_note:
        a(f"> {ps.gameplay_note}\n")
    a("## 5. Facções e criaturas\n")
    for f in uni.factions:
        a(f"- **{f.name}** ({f.type}) — {f.summary} *Símbolo:* {f.symbol} — {' '.join(f'`{c}`' for c in f.colors)}")
    for cr in uni.creatures:
        a(f"- **{cr.name}** — {cr.description} Níveis: {', '.join(cr.tiers)}. *Regra visual:* {cr.visual_rule}")
    a("\n## 6. Elenco (fichas)\n")
    for c in chars.values():
        v = c.visual
        a(f"### {c.name} — {c.role}\n\n**Status:** `{c.status}` — {c.approval}\n")
        a(f"| | |\n|---|---|\n| Classe | {c.character_class} |\n| Apelido | {c.alias} |\n| Idade / altura | {c.age} / {c.height_m:.2f} m |"
          f"\n| Facção | {c.faction} |\n| Personalidade | {', '.join(c.personality)} |\n| Voz | {c.voice} |\n")
        a(f"**História:** {c.backstory.strip()}\n\n**Quer:** {c.motivation}  \n**Teme:** {c.fear}  \n**Arco:** {c.arc}\n")
        if c.abilities:
            a("| Habilidade | O que faz | Na tela |\n|---|---|---|")
            for ab in c.abilities:
                a(f"| {ab.name} | {ab.description} | {ab.visual_fx} |")
            a("")
        if c.relationships:
            a("**Relações:** " + "; ".join(f"*{k}*: {r}" for k, r in c.relationships.items()) + "\n")
        if v:
            a(f"**Identidade visual**\n- Silhueta: {v.silhouette}\n- Cabelo: {v.hair}\n- Olhos: {v.eyes}\n- Roupa: {v.outfit}")
            if v.accessories:
                a(f"- Acessórios: {'; '.join(v.accessories)}")
            if v.props:
                a(f"- Props (Blender): {'; '.join(v.props)}")
            a(f"- Pose-assinatura: {v.signature_pose}\n- Expressão-assinatura: {v.signature_expression}\n- Movimento: {v.motion_style}"
              f"\n- Montagem (VRoid/Blender): {v.vroid_notes}\n- Referências: {'; '.join(v.references)}\n- Paleta: {_swatches(v.palette)}\n")
        if c.approval_history:
            a("**Histórico de aprovação:**\n" + "\n".join(f"- {h}" for h in c.approval_history) + "\n")
        if c.review_notes:
            a("> ⚠️ **Pendências para decisão da autora:**\n" + "\n".join(f"> - {n}" for n in c.review_notes) + "\n")
        if c.continuity:
            a("**Travas de continuidade:**\n" + "\n".join(f"- *{k}*: {r}" for k, r in c.continuity.items()) + "\n")
    a("## 7. Cenários\n")
    for loc in locs.values():
        a(f"### {loc.name}\n**Status:** `{loc.status}`\n\n{loc.description}\n\n- Iluminação: {loc.lighting_mood}\n- Marcos: {'; '.join(loc.landmarks)}"
          f"\n- Paleta: {_swatches(loc.palette)}\n- Construção: {'procedural (já existe)' if loc.generator != 'planejado' else 'planejado (fase 4)'}\n")
    a("## 8. Identidade visual global\n\n" + look.style_summary.strip() + "\n")
    a("**Paleta global:** " + _swatches(look.global_palette) + "\n")
    a("**Regras de cor:**\n" + "\n".join(f"- {r}" for r in look.color_rules) + "\n")
    a("**Iluminação (moods):**\n\n| Mood | Luz principal | Recorte | Névoa | Uso |\n|---|---|---|---|---|")
    for k, m in look.lighting_moods.items():
        a(f"| {k} | {m.get('key','')} | {m.get('rim','')} | {m.get('fog','')} | {m.get('use','')} |")
    a("\n**Referências artísticas:**\n" + "\n".join(f"- {r}" for r in look.art_references) + "\n")
    a("**Linguagem de câmera:**\n" + "\n".join(f"- {r}" for r in look.camera_language) + "\n")
    a("**Efeitos (VFX):**\n" + "\n".join(f"- {r}" for r in look.vfx_rules) + "\n")
    for s in seasons:
        a(f"## 9. Temporada {s.season}: {s.title}\n\n{s.summary.strip()}\n\nEpisódios de ~{s.episode_length_s} s.\n")
        for arc in s.arcs:
            a(f"### Arco {arc.id} — {arc.title}\n*{arc.goal}*\n")
            for e in (e for e in s.episodes if e.arc == arc.id):
                a(f"#### {e.id} — {e.title}\n{e.logline}\n")
                a("\n".join(f"{i}. {b}" for i, b in enumerate(e.beats, 1)))
                a(f"\n- Personagens: {', '.join(e.characters)}\n- Cenários: {', '.join(e.locations)}"
                  f"\n- Técnica em destaque: {e.showcase.class_} → {', '.join(e.showcase.skills)}\n- Gancho: {e.hook}")
                for ev in e.continuity_events:
                    a(f"- **Continuidade:** {ev.character or ev.location}.{ev.key} → {ev.change}")
                a("")
    a("## 10. Regras de continuidade\n")
    for grp, rules in cont.rules.items():
        a(f"**{grp.capitalize()}**\n" + "\n".join(f"- {r}" for r in rules) + "\n")
    a("**Estado dos Oito Fios:**\n" + "\n".join(f"- {k}: {v}" for k, v in cont.threads_state.items()) + "\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(L), encoding="utf-8")
    return out


def write_palette_svg(out: Path = DOCS / "paletas.svg") -> Path:
    """Painel com a paleta de cada personagem e região (para conferir no celular)."""
    look = load_look()
    rows: list[tuple[str, dict[str, str]]] = [("GLOBAL", look.global_palette)]
    rows += [(c.name.split(" (")[0], c.visual.palette) for c in load_characters().values() if c.visual and c.status != "tecnico"]
    rows += [(f"Região: {k}", v) for k, v in look.region_palettes.items()]
    sw, rh, lw = 92, 70, 230
    width = lw + sw * max(len(p) for _, p in rows) + 20
    h = rh * len(rows) + 20
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" font-family="sans-serif">',
             f'<rect width="100%" height="100%" fill="#0b0f24"/>']
    for i, (label, pal) in enumerate(rows):
        y = 10 + i * rh
        parts.append(f'<text x="12" y="{y + 30}" fill="#f4ecd8" font-size="15">{escape(label)}</text>')
        for j, (k, col) in enumerate(pal.items()):
            x = lw + j * sw
            parts.append(f'<rect x="{x}" y="{y}" width="{sw - 6}" height="42" rx="6" fill="{col}" stroke="#c9d2ea" stroke-width="0.5"/>')
            parts.append(f'<text x="{x}" y="{y + 56}" fill="#c9d2ea" font-size="10">{escape(k)}</text>')
            parts.append(f'<text x="{x}" y="{y + 67}" fill="#7a7a80" font-size="9">{col}</text>')
    parts.append("</svg>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    return out
