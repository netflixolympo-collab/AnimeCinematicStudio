"""Fase 3 — testes da biblioteca de movimentos (montam cada plano no Blender sem renderizar).

Critérios (medidos no pose AVALIADO, depois do IK):
  - pé que deveria estar apoiado desliza < 0,5 cm e não flutua > 1,5 cm;
  - nenhuma sola atravessa o chão mais que 0,5 cm;
  - nenhum "pop" (pico isolado de rotação) nos movimentos suaves; nos de perna muito rápida (corrida,
    esquiva) no máximo 2 picos, documentados no relatório;
  - mão não entra no tronco, joelhos não se cruzam;
  - cabelo responde ao movimento e assenta depois (energia final baixa), sem juntas instáveis.
"""
from pathlib import Path

import pytest

from pipeline import ROOT, schema

bpy = pytest.importorskip("bpy")

from pipeline import analysis, build_shot  # noqa: E402
from pipeline.rig import HUMANOID  # noqa: E402

LIB = ROOT / "story" / "tests" / "motion_lib.yaml"
_cache: dict = {}


def _build(shot_id: str, secondary: bool = False):
    key = (shot_id, secondary)
    if key in _cache:
        return _cache[key]
    shot = next(s for s in schema.load_shots(LIB).shots if s.id == shot_id)
    for ch in shot.characters:
        ch.secondary_motion = secondary
    bible = schema.load_bible()
    scene = build_shot.build(shot, bible, schema.load_characters(), schema.load_locations(),
                             bible.render_profiles["preview"], ROOT / "out" / "_tests")
    perf = next(iter(build_shot._PERF.values()))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    hb = arm.data.vrm_addon_extension.vrm1.humanoid.human_bones
    bones = {n: getattr(hb, n).node.bone_name for n in HUMANOID if getattr(hb, n, None) and getattr(hb, n).node.bone_name}
    rep = analysis.analyze(scene, arm, bones, planted=perf.planted, ignore_step_frames=perf.impact_frames)
    out = {"scene": scene, "perf": perf, "arm": arm, "rep": rep, "shot": shot}
    _cache.clear()  # a cena Blender é única: guarda só a última
    _cache[key] = out
    return out


SMOOTH = ["SHOT-M01-WALK", "SHOT-M03-TURNS", "SHOT-M04-JUMP", "SHOT-M05-LOOK-GESTURE",
          "SHOT-M06-PICK-PLACE", "SHOT-M07-SIT-STAND"]
FAST = ["SHOT-M02-RUN", "SHOT-M08-COMBAT", "SHOT-M09-TRANSITIONS"]


@pytest.mark.parametrize("shot_id", SMOOTH + FAST)
def test_feet_contact(shot_id):
    rep = _build(shot_id)["rep"]
    assert max(rep.planted_slide_max_cm.values()) < 0.5, rep.planted_slide_max_cm
    assert max(rep.planted_float_max_cm.values()) < 1.5, rep.planted_float_max_cm
    assert rep.min_sole_z_cm > -0.5, (rep.min_sole_z_cm, rep.min_sole_where)
    assert rep.hand_in_torso_frames == 0 and rep.knee_cross_frames == 0


@pytest.mark.parametrize("shot_id", SMOOTH)
def test_no_pops_in_smooth_motion(shot_id):
    rep = _build(shot_id)["rep"]
    assert rep.pops == [], rep.pops


@pytest.mark.parametrize("shot_id", FAST)
def test_fast_motion_pops_bounded(shot_id):
    rep = _build(shot_id)["rep"]
    distinct = {p.split(":")[0].split("@")[0] + "@" + str(int(p.split("@")[1].split(":")[0]) // 2) for p in rep.pops}
    assert len(distinct) <= 2, rep.pops


def test_walk_run_chain_never_stops_between_segments():
    tl = _build("SHOT-M09-TRANSITIONS")["perf"].timeline
    assert min(tl.speed[f] for f in range(20, 140)) > 0.5  # andar -> correr -> andar sem frear até zero


def test_walk_actually_moves_and_stops():
    d = _build("SHOT-M01-WALK")
    tl = d["perf"].timeline
    assert (tl.root[1] - tl.root[120]).length > 3.5
    assert tl.speed[120] < 0.01


def test_pick_and_place_moves_the_box():
    d = _build("SHOT-M06-PICK-PLACE")
    scene, box = d["scene"], bpy.data.objects["PROP_caixa"]
    scene.frame_set(1)
    start = box.matrix_world.translation.copy()
    scene.frame_set(45)
    carried = box.matrix_world.translation.copy()
    scene.frame_set(104)
    end = box.matrix_world.translation.copy()
    assert carried.z > start.z + 0.3, "a caixa deveria estar na mão, levantada"
    target = d["shot"].characters[0].actions[2].place_at
    assert ((end.x - target[0]) ** 2 + (end.y - target[1]) ** 2) ** 0.5 < 0.06


def test_sit_puts_hips_on_seat():
    d = _build("SHOT-M07-SIT-STAND")
    scene, arm = d["scene"], d["arm"]
    hips = arm.pose.bones[next(b for b in ("hips",) if b in arm.pose.bones)]
    scene.frame_set(55)
    z = (arm.matrix_world @ hips.head).z
    assert 0.45 < z < 0.65, z  # assento a 0,44 m


def test_jump_leaves_ground():
    d = _build("SHOT-M04-JUMP")
    assert max(d["perf"].timeline.air) > 0.45


def test_hair_physics_reacts_and_settles():
    d = _build("SHOT-M04-JUMP", secondary=True)
    sec = d["perf"].secondary
    en = sec["energy"]
    assert max(en) > 1.0, "o cabelo deveria reagir ao salto"
    assert sum(en[-8:]) / 8 < 0.3, "o cabelo deveria assentar depois do pouso"
    assert sec["clamped"] == 0
    assert set(sec["audit"]["degenerate"]) == {"FrontHairF", "FrontHairG"}  # ossos de comprimento zero do modelo


def test_extra_chains_from_character_sheet():
    d = _build("SHOT-M04-JUMP", secondary=True)
    names = [s.vrm_name for s in d["arm"].data.vrm_addon_extension.spring_bone1.springs]
    assert "BagRopeL" in names and "BagRopeR" in names
