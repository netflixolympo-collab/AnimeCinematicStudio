"""Testes da bíblia da série: consistência atual + o validador detecta erros de continuidade."""
import shutil
from pathlib import Path

import pytest
import yaml

import pipeline
from pipeline import bible, schema


def test_story_is_consistent():
    assert bible.validate_story() == []


def test_documents_generate(tmp_path: Path):
    md = bible.write_markdown(tmp_path / "B.md")
    svg = bible.write_palette_svg(tmp_path / "p.svg")
    text = md.read_text(encoding="utf-8")
    assert "Akane Shiranami" in text and "EP12" in text
    assert svg.read_text(encoding="utf-8").startswith("<svg")


def test_phase2_approved_without_3d_models():
    """Fase 2 aprovou conceitos, não modelos: nenhum personagem da série tem modelo 3D ainda."""
    chars = schema.load_characters()
    series = [c for c in chars.values() if c.status != "tecnico"]
    assert series and all(c.status in ("aprovado", "proposta") for c in series)
    assert all(c.approval for c in series if c.status == "aprovado")
    assert all(c.model is None and not c.model_approval for c in series)
    assert bible.load_universe().approval and bible.load_seasons()[0].approval


@pytest.fixture
def story_copy(tmp_path, monkeypatch):
    dst = tmp_path / "story"
    shutil.copytree(pipeline.STORY, dst)
    monkeypatch.setattr(bible, "STORY", dst)
    monkeypatch.setattr(schema, "STORY", dst)
    return dst


def _edit(path: Path, fn):
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def test_unknown_continuity_key_detected(story_copy):
    _edit(story_copy / "arcs" / "season_01.yaml",
          lambda d: d["episodes"][5]["continuity_events"].append({"character": "akane", "key": "tatuagem", "change": "x"}))
    assert any("tatuagem" in p for p in bible.validate_story())


def test_technical_standin_rejected_in_series(story_copy):
    _edit(story_copy / "arcs" / "season_01.yaml", lambda d: d["episodes"][0]["characters"].append("seed_san"))
    assert any("dublê" in p for p in bible.validate_story())


def test_bad_palette_color_rejected(story_copy):
    _edit(story_copy / "characters" / "akane.yaml", lambda d: d["visual"]["palette"].update(cachecol="vermelho"))
    assert any("inválida" in p for p in bible.validate_story())


def test_model_without_model_approval_rejected(story_copy):
    _edit(story_copy / "characters" / "oboro.yaml",
          lambda d: d.update(model="assets/characters/seed_san/seed_san.vrm"))
    assert any("model_approval" in p for p in bible.validate_story())


def test_revised_protagonists_keep_history():
    """Akane e Haru: v2 aprovada sem apagar o histórico (v1 proposta/aprovada, revisão, decisões, aprovação v2)."""
    chars = schema.load_characters()
    for cid in ("akane", "haru"):
        c = chars[cid]
        assert c.status == "aprovado" and "v2 aprovada" in c.approval
        assert len(c.approval_history) >= 5 and "aprovada" in c.approval_history[1]
        assert "decisões da autora" in c.approval_history[-2] and "v2 APROVADA" in c.approval_history[-1]
        assert c.review_notes == []  # C1–C5 decididos


def test_duo_balance_rule_registered():
    rules = " ".join(bible.load_continuity().rules["dupla"])
    assert "romance declarado" in rules and "aprendem um com o outro" in rules
