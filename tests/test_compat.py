"""Fase 3.1 — compatibilidade de modelos VRM.

Modelos usados (nenhum é personagem da série):
  seed       dublê técnica (repositório)
  twist      VRM1_Constraint_Twist_Sample (pixiv, feito no VRoid) — baixado para assets/_external/ por
             tools/fetch_test_models.py; se ausente, os testes dele são PULADOS (com o motivo)
  seed_x0.8  manequim de teste 1,18 m (gerado na hora, não versionado)
  seed_x1.4  manequim de teste 2,06 m (gerado na hora, não versionado)
"""
import json
import math
import struct
from pathlib import Path

import pytest

from pipeline import ROOT, compat, schema

bpy = pytest.importorskip("bpy")

from pipeline import analysis, build_shot  # noqa: E402
from pipeline.rig import HUMANOID, VrmCharacter  # noqa: E402

SEED = ROOT / "assets" / "characters" / "seed_san" / "seed_san.vrm"
TWIST = ROOT / "assets" / "_external" / "VRM1_Constraint_Twist_Sample.vrm"
LIB = ROOT / "story" / "tests" / "motion_lib.yaml"


# ------------------------------------------------------------------ modelos
@pytest.fixture(scope="session")
def models(tmp_path_factory):
    import sys

    sys.path.insert(0, str(ROOT / "tests"))
    import model_variants

    d = tmp_path_factory.mktemp("variantes")
    out = {"seed": SEED, "seed_x0.8": model_variants.make_scaled(SEED, 0.8, d / "seed_x0.8.vrm"),
           "seed_x1.4": model_variants.make_scaled(SEED, 1.4, d / "seed_x1.4.vrm")}
    if TWIST.exists():
        out["twist"] = TWIST
    return out


MODEL_IDS = ["seed", "twist", "seed_x0.8", "seed_x1.4"]


def _model(models, mid):
    if mid not in models:
        pytest.skip(f"modelo '{mid}' indisponível: rode `python tools/fetch_test_models.py`")
    return models[mid]


# ------------------------------------------------------------------ GLB sob medida (casos de recusa)
def _rewrite_glb(src: Path, dst: Path, edit):
    data = src.read_bytes()
    jlen = struct.unpack("<I", data[12:16])[0]
    j = json.loads(data[20:20 + jlen])
    edit(j)
    jb = json.dumps(j, separators=(",", ":")).encode()
    jb += b" " * ((4 - len(jb) % 4) % 4)
    rest = data[20 + jlen:]
    out = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(jb) + len(rest)) + struct.pack("<I4s", len(jb), b"JSON") + jb + rest
    dst.write_bytes(out)
    return dst


@pytest.mark.parametrize("mid", MODEL_IDS)
def test_compatible_models_pass_checker(models, mid):
    rep = compat.check_model(_model(models, mid))
    assert rep.ok, rep.text()
    assert "blink" in rep.facts["expressoes"]
    assert rep.facts["cadeias_fisica"] > 0 and rep.facts["colisores"] > 0


def test_checker_measures_proportions(models):
    small = compat.check_model(_model(models, "seed_x0.8")).facts
    big = compat.check_model(_model(models, "seed_x1.4")).facts
    assert abs(small["altura_m"] - 1.175) < 0.02 and abs(big["altura_m"] - 2.056) < 0.02
    assert abs(big["escala_vs_dubla"] - 1.4) < 0.02


def test_refuses_vrm0(tmp_path):
    def to_vrm0(j):
        ext = j["extensions"]
        ext["VRM"] = {"meta": {"title": "x"}, "humanoid": {"humanBones": []}}
        ext.pop("VRMC_vrm")
    bad = _rewrite_glb(SEED, tmp_path / "v0.vrm", to_vrm0)
    rep = compat.check_model(bad)
    assert not rep.ok and "VRM0_NAO_SUPORTADO" in rep.codes(compat.ERRO)
    assert "VRM 1.0" in rep.text()


def test_refuses_non_vrm(tmp_path):
    f = tmp_path / "x.vrm"
    f.write_bytes(b"isto nao e um modelo")
    rep = compat.check_model(f)
    assert "ARQUIVO_INVALIDO" in rep.codes(compat.ERRO)


def test_refuses_license_without_modification(tmp_path):
    def no_mod(j):
        j["extensions"]["VRMC_vrm"]["meta"]["modification"] = "prohibited"
    rep = compat.check_model(_rewrite_glb(SEED, tmp_path / "nomod.vrm", no_mod))
    assert "LICENCA_PROIBE_MODIFICACAO" in rep.codes(compat.ERRO)


def test_custom_license_url_requires_human_review(tmp_path):
    # VRM 1.0: o add-on não valida licença; a pipeline avisa para revisão humana (não dá para ler a URL)
    def other(j):
        j["extensions"]["VRMC_vrm"]["meta"]["otherLicenseUrl"] = "https://exemplo.invalido/licenca"
    rep = compat.check_model(_rewrite_glb(SEED, tmp_path / "other.vrm", other))
    assert "LICENCA_PERSONALIZADA" in rep.codes(compat.AVISO), rep.text()


def test_refuses_vrm0_license_requiring_confirmation(tmp_path):
    # VRM 0.x com licença "não editável" é bloqueado pelo próprio add-on; a pipeline já recusa o 0.x antes
    def v0_nd(j):
        j["extensions"]["VRM"] = {"meta": {"licenseName": "CC_BY_ND"}}
        j["extensions"].pop("VRMC_vrm")
    rep = compat.check_model(_rewrite_glb(SEED, tmp_path / "nd.vrm", v0_nd))
    assert "VRM0_NAO_SUPORTADO" in rep.codes(compat.ERRO)


def test_refuses_missing_required_bone(tmp_path):
    def drop(j):
        j["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"].pop("leftLowerLeg")
    rep = compat.check_model(_rewrite_glb(SEED, tmp_path / "semjoelho.vrm", drop))
    assert not rep.ok
    assert rep.codes(compat.ERRO) & {"OSSO_OBRIGATORIO_AUSENTE", "IMPORTACAO_FALHOU"}, rep.text()


def test_refuses_scaled_object_and_apose():
    from pipeline.blender_env import fresh_scene

    fresh_scene()
    c = VrmCharacter("t", str(SEED), check=False)
    c.armature.scale = (1.2, 1.2, 1.2)
    assert "ESCALA_DO_OBJETO" in compat.check_rig(c, compat.CompatReport("t")).codes(compat.ERRO)
    c.armature.scale = (1, 1, 1)
    bpy.context.view_layer.objects.active = c.armature
    bpy.ops.object.mode_set(mode="EDIT")
    eb = c.armature.data.edit_bones[c.bones["left_upper_arm"]]
    length = (eb.tail - eb.head).length
    eb.tail = eb.head + __import__("mathutils").Vector((math.cos(math.radians(45)), 0, -math.sin(math.radians(45)))) * length
    bpy.ops.object.mode_set(mode="OBJECT")
    rep = compat.check_rig(c, compat.CompatReport("t"))
    assert "NAO_ESTA_EM_TPOSE" in rep.codes(compat.ERRO), rep.text()


def test_incompatible_model_is_refused_before_animation(tmp_path):
    def to_vrm0(j):
        j["extensions"]["VRM"] = {"meta": {}}
        j["extensions"].pop("VRMC_vrm")
    bad = _rewrite_glb(SEED, tmp_path / "v0b.vrm", to_vrm0)
    from pipeline.blender_env import fresh_scene

    fresh_scene()
    with pytest.raises(compat.IncompatibleModel) as ei:
        VrmCharacter("t", str(bad))
    assert "VRM0_NAO_SUPORTADO" in str(ei.value)


def test_addon_activation_error_shows_real_cause(monkeypatch):
    import addon_utils

    from pipeline import blender_env

    def broken(*a, **k):
        k["handle_error"](ImportError("módulo struct escondido por struct.py"))
    monkeypatch.setattr(addon_utils, "enable", broken)
    monkeypatch.setattr(bpy.ops.import_scene, "vrm", None, raising=False)
    with pytest.raises(blender_env.AddonError) as ei:
        blender_env.fresh_scene()
    assert "struct" in str(ei.value)


# ------------------------------------------------------------------ movimento por modelo
_cache: dict = {}


def _run(models, mid, shot_id, secondary=True):
    key = (mid, shot_id, secondary)
    if key in _cache:
        return _cache[key]
    path = _model(models, mid)
    shot = next(s for s in schema.load_shots(LIB).shots if s.id == shot_id).model_copy(deep=True)
    scale = compat.check_model(path).facts["escala_vs_dubla"]
    for ch in shot.characters:
        ch.secondary_motion = secondary
        for a in ch.actions:  # mesma marcha RELATIVA ao tamanho (semelhança dinâmica)
            if a.speed:
                a.speed = a.speed * math.sqrt(scale)
    chars = schema.load_characters()
    chars["seed_san"] = chars["seed_san"].model_copy(update={"model": str(path)})
    bible = schema.load_bible()
    scene = build_shot.build(shot, bible, chars, schema.load_locations(), bible.render_profiles["preview"],
                             ROOT / "out" / "_tests")
    perf = next(iter(build_shot._PERF.values()))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    hb = arm.data.vrm_addon_extension.vrm1.humanoid.human_bones
    bones = {n: getattr(hb, n).node.bone_name for n in HUMANOID if getattr(hb, n, None) and getattr(hb, n).node.bone_name}
    rep = analysis.analyze(scene, arm, bones, planted=perf.planted, ignore_step_frames=perf.impact_frames)
    out = {"scene": scene, "perf": perf, "arm": arm, "rep": rep, "scale": scale}
    _cache.clear()
    _cache[key] = out
    return out


SHOTS = ["SHOT-M01-WALK", "SHOT-M04-JUMP", "SHOT-M06-PICK-PLACE", "SHOT-M07-SIT-STAND", "SHOT-M02-RUN"]


@pytest.mark.parametrize("mid", MODEL_IDS)
@pytest.mark.parametrize("shot_id", SHOTS)
def test_motion_per_model(models, mid, shot_id):
    d = _run(models, mid, shot_id)
    rep, perf = d["rep"], d["perf"]
    assert rep.foot_method == "malha"
    assert max(rep.planted_slide_max_cm.values()) < 0.5, rep.planted_slide_max_cm
    assert max(rep.planted_float_max_cm.values()) < 1.5, rep.planted_float_max_cm
    assert rep.min_sole_z_cm > -0.8, rep.min_sole_z_cm  # malha real (afunda poucos mm na ponta ao sair do chão)
    assert rep.hand_in_torso_frames == 0 and rep.knee_cross_frames == 0
    leg = perf.dims.leg_length
    for side, k in perf.knee_check.items():
        assert k["forward_m"] > 0.08 * leg and abs(k["lateral_m"]) < 0.03 * leg, (side, k)
    events = len(rep.pops) // 2
    if shot_id == "SHOT-M02-RUN" and d["scale"] < 0.9:
        pytest.xfail(f"limitação documentada: corrida de personagem pequeno em 2s tem {events} picos de coxa")
    limit = 2 if shot_id == "SHOT-M02-RUN" else 0
    assert events <= limit, rep.pops


@pytest.mark.parametrize("mid", MODEL_IDS)
def test_face_animates_per_model(models, mid):
    d = _run(models, mid, "SHOT-M01-WALK")
    arm = d["arm"]
    hb = arm.data.vrm_addon_extension.vrm1.expressions.preset.blink
    targets = [(b.node.mesh_object_name, b.index) for b in hb.morph_target_binds]
    assert targets, "sem ligações de piscada"
    scene = d["scene"]
    seen = 0.0
    for f in range(1, 121):
        scene.frame_set(f)
        for mesh, key in targets:
            seen = max(seen, bpy.data.objects[mesh].data.shape_keys.key_blocks[key].value)
    assert seen > 0.9, "a piscada não aconteceu"


@pytest.mark.parametrize("mid", MODEL_IDS)
def test_secondary_physics_per_model(models, mid):
    d = _run(models, mid, "SHOT-M04-JUMP")
    sec = d["perf"].secondary
    en = sec["energy"]
    assert sec["bones"] > 0
    assert max(en) > 1.0, "física não reagiu ao salto"
    assert sum(en[-8:]) / 8 < 1.0, f"não assentou: {en[-8:]}"
    # vibração de alta frequência (sentido alternando a cada quadro): antes desta fase 104-301 no salto
    assert sec["jitter_flips"] <= 30, sec["jitter_by_category"]
    assert sec["clamped"] <= 15, sec["clamped_by_category"]


def test_twist_run_physics_no_longer_fights_limits(models):
    d = _run(models, "twist", "SHOT-M02-RUN")
    sec = d["perf"].secondary
    assert sec["clamped"] <= 20, sec["clamped_by_category"]  # antes desta fase: 524
    assert sec["jitter_flips"] <= 50, sec["jitter_by_category"]  # antes desta fase: 2843
    assert {"hair", "skirt", "sleeve"} <= set(sec["audit"]["categories"])


def test_twist_sleeves_without_colliders_are_reported(models):
    rep = compat.check_model(_model(models, "twist"))
    assert any(f.code == "CADEIA_SEM_COLISOR" and "TopsUpperArm" in f.message for f in rep.findings)


# ------------------------------------------------------------------ dois personagens
def test_two_different_models_in_one_shot(models):
    from pipeline.schema import Shot

    other = models.get("twist") or models["seed_x1.4"]
    chars = schema.load_characters()
    chars["dublê_b"] = chars["seed_san"].model_copy(update={"id": "dublê_b", "model": str(other), "secondary_chains": []})
    shot = Shot(id="SHOT-COMPAT-MULTI", description="teste", location="test_stage", frames=60,
                characters=[{"id": "seed_san", "position": [0.7, 1.5],
                             "actions": [{"type": "walk", "start": 2, "speed": 1.0, "path": [[0.7, 0]]}],
                             "expressions": [{"frame": 10, "expression": "angry"}]},
                            {"id": "dublê_b", "position": [-0.7, 1.5],
                             "actions": [{"type": "walk", "start": 2, "speed": 1.0, "path": [[-0.7, 0]]}],
                             "expressions": [{"frame": 10, "expression": "happy"}]}],
                camera={"start": {"position": [4, -3, 1.3], "target": [0, 0.5, 0.8]}})
    bible = schema.load_bible()
    scene = build_shot.build(shot, bible, chars, schema.load_locations(), bible.render_profiles["preview"],
                             ROOT / "out" / "_tests")
    perfs = dict(build_shot._PERF)
    assert set(perfs) == {"seed_san", "dublê_b"}
    for cid, perf in perfs.items():
        arm = bpy.data.objects[f"CHR_{cid}"]
        hb = arm.data.vrm_addon_extension.vrm1.humanoid.human_bones
        bones = {n: getattr(hb, n).node.bone_name for n in HUMANOID if getattr(hb, n, None) and getattr(hb, n).node.bone_name}
        rep = analysis.analyze(scene, arm, bones, planted=perf.planted)
        assert max(rep.planted_slide_max_cm.values()) < 0.5, (cid, rep.planted_slide_max_cm)
        scene.frame_set(40)
        ex = arm.data.vrm_addon_extension.vrm1.expressions.preset
        want, other_expr = (ex.angry, ex.happy) if cid == "seed_san" else (ex.happy, ex.angry)
        on = [bpy.data.objects[b.node.mesh_object_name].data.shape_keys.key_blocks[b.index].value for b in want.morph_target_binds]
        off = [bpy.data.objects[b.node.mesh_object_name].data.shape_keys.key_blocks[b.index].value for b in other_expr.morph_target_binds]
        assert max(on) > 0.8 and max(off, default=0) < 0.2, (cid, on, off)
