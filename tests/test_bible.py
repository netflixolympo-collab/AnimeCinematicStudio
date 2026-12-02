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


def test_proposals_cannot_be_used_in_shots():
    chars = schema.load_characters()
    assert all(c.model is None for c in chars.values() if c.status == "proposta")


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
