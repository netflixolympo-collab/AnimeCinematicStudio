"""Mede planos sem renderizar.

python tools/measure_shot.py <shots.yaml> [SHOT-ID ...] [--no-secondary] [--model caminho.vrm] [--equivalent-speed]

--model             troca, SÓ EM MEMÓRIA, o modelo da dublê pelos planos de teste (nada é gravado)
--equivalent-speed  escala as velocidades pela raiz da escala do corpo (mesma marcha relativa ao tamanho)
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import analysis, build_shot, compat, schema  # noqa: E402


def measure(shot, bible, secondary=True, model=None, equivalent=False):
    shot = shot.model_copy(deep=True)
    chars = schema.load_characters()
    scale = 1.0
    if model:
        chars["seed_san"] = chars["seed_san"].model_copy(update={"model": str(Path(model).resolve())})
        scale = compat.check_model(model).facts.get("escala_vs_dubla", 1.0)
    for ch in shot.characters:
        ch.secondary_motion = secondary
        if equivalent:
            for a in ch.actions:
                if a.speed:
                    a.speed *= math.sqrt(scale)
    t0 = time.time()
    scene = build_shot.build(shot, bible, chars, schema.load_locations(), bible.render_profiles["preview"],
                             ROOT / "out" / "_measure")
    build_s = time.time() - t0
    perf = next(iter(build_shot._PERF.values()))
    import bpy

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    from pipeline.rig import HUMANOID

    ext = arm.data.vrm_addon_extension.vrm1.humanoid.human_bones
    bones = {n: getattr(ext, n).node.bone_name for n in HUMANOID
             if getattr(ext, n, None) and getattr(ext, n).node.bone_name}
    rep = analysis.analyze(scene, arm, bones, planted=perf.planted, ignore_step_frames=perf.impact_frames).as_dict()
    rep["build_s"] = round(build_s, 1)
    rep["knee_check"] = perf.knee_check
    rep["pole_angle"] = perf.pole_angle
    rep["warnings"] = perf.warnings
    sec = dict(perf.secondary)
    en = sec.pop("energy", [])
    if en:
        sec["energy_peak"] = round(max(en), 2)
        sec["energy_last10"] = round(sum(en[-10:]) / 10, 3)
    sec.pop("audit", None)
    rep["secondary"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in sec.items()}
    return rep


if __name__ == "__main__":
    args, flags, model = [], set(), None
    it = iter(sys.argv[1:])
    for a in it:
        if a == "--model":
            model = next(it)
        elif a.startswith("--"):
            flags.add(a)
        else:
            args.append(a)
    shots = schema.load_shots(Path(args[0]))
    want = set(args[1:])
    bible = schema.load_bible()
    for s in shots.shots:
        if want and s.id not in want:
            continue
        r = measure(s, bible, "--no-secondary" not in flags, model, "--equivalent-speed" in flags)
        print("REPORT", s.id, json.dumps(r, ensure_ascii=False), flush=True)
