"""Testes rápidos (não precisam de Blender): esquema e continuidade da história de teste."""
from pathlib import Path

import pytest
from pydantic import ValidationError

from pipeline import ROOT, schema

TECH = ROOT / "story" / "tests" / "tech_test.yaml"


def test_tech_test_is_valid():
    assert schema.validate_all(TECH) == []


def test_expression_out_of_range_rejected():
    with pytest.raises(ValidationError):
        schema.Shot(id="SHOT-X", description="", location="temple_ruins", frames=10,
                    characters=[{"id": "seed_san", "expressions": [{"frame": 99, "expression": "happy"}]}],
                    camera={"start": {"position": [0, -3, 1], "target": [0, 0, 1]}})


def test_unknown_character_reported(tmp_path: Path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(TECH.read_text(encoding="utf-8").replace("id: seed_san", "id: ninguem"), encoding="utf-8")
    assert any("ninguem" in p for p in schema.validate_all(bad))
