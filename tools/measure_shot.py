"""Mede planos sem renderizar: python tools/measure_shot.py <shots.yaml> [SHOT-ID ...] [--no-secondary]"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import analysis, build_shot, schema  # noqa: E402


def measure(shot, bible, secondary=True):
    if not secondary:
        for ch in shot.characters:
            ch.secondary_motion = False
    t0 = time.time()
    scene = build_shot.build(shot, bible, schema.load_characters(), schema.load_locations(),
                             bible.render_profiles["preview"], ROOT / "out" / "_measure")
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
    sec = dict(perf.secondary)
    en = sec.pop("energy", [])
    if en:
        sec["energy_peak"] = round(max(en), 2)
        sec["energy_last10"] = round(sum(en[-10:]) / 10, 3)
        sec["energy_curve_every8"] = en[::8]
    rep["secondary"] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in sec.items()}
    return rep


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    shots = schema.load_shots(Path(args[0]))
    want = set(args[1:])
    bible = schema.load_bible()
    for s in shots.shots:
        if want and s.id not in want:
            continue
        print("REPORT", s.id, json.dumps(measure(s, bible, "--no-secondary" not in sys.argv), ensure_ascii=False), flush=True)
