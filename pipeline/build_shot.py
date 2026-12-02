"""Monta um plano completo no Blender a partir do YAML: cenário, personagens, animação, câmera, luz."""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import bpy
from mathutils import Euler, Vector

from . import camera as camera_mod
from . import location as location_mod
from . import look, motion
from .blender_env import fresh_scene
from .rig import VrmCharacter
from .schema import CharacterInShot, RenderProfile, SeriesBible, Shot

TRANSITION = 6  # frames de mistura entre expressões


def _active_action(ch: CharacterInShot, f: int, frames: int):
    cur = None
    for a in ch.actions:
        if a.start <= f <= (a.end or frames):
            cur = a
    return cur


def _animate_body(c: VrmCharacter, ch: CharacterInShot, shot: Shot, fps: int, on_twos: bool):
    arm = c.armature
    face = math.radians(ch.facing_deg)
    fwd = Euler((0, 0, face)).to_matrix() @ Vector((0, -1, 0))
    pos = Vector((*ch.position, 0))
    walk_t = 0.0
    step = 2 if on_twos else 1
    frames = list(range(1, shot.frames + 1, step))
    if frames[-1] != shot.frames:
        frames.append(shot.frames)
    prev_f = 1
    for f in range(1, shot.frames + 1):
        a = _active_action(ch, f, shot.frames)
        t = (f - 1) / fps
        if a and a.type == "walk" and f > prev_f:
            pos += fwd * (a.speed / fps)
            walk_t += 1 / fps
        prev_f = f
        if f not in frames:
            continue
        if a is None or a.type == "idle":
            motion.idle(c, t, seed=hash(ch.id) % 7)
        elif a.type == "walk":
            motion.walk(c, walk_t, speed=a.speed)
        elif a.type == "cast":
            motion.cast(c, (f - a.start) / fps, ((a.end or shot.frames) - a.start) / fps)
        elif a.type == "look":
            motion.idle(c, t)
            k = min(1.0, (f - a.start) / 12)
            c.set_rot("head", motion.axis_q("z", a.look_yaw_deg * k))
        c.key_pose(f)
        arm.location = pos
        arm.rotation_euler = (0, 0, face)
        arm.keyframe_insert("location", frame=f)
        arm.keyframe_insert("rotation_euler", frame=f)
    if on_twos:
        for o in (arm,):
            for fc in camera_mod._fcurves(o):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


def _expression_weights(ch: CharacterInShot, f: int) -> dict[str, float]:
    keys = sorted(ch.expressions, key=lambda k: k.frame)
    cur, prev, start = "neutral", None, 1
    cur_w, prev_w = 1.0, 0.0
    for k in keys:
        if k.frame <= f:
            prev, prev_w = cur, cur_w
            cur, cur_w, start = k.expression, k.weight, k.frame
    mix = min(1.0, (f - start) / TRANSITION) if prev is not None else 1.0
    out: dict[str, float] = {}
    out[cur] = out.get(cur, 0) + cur_w * mix
    if prev is not None and mix < 1:
        out[prev] = out.get(prev, 0) + prev_w * (1 - mix)
    return out


def _animate_face(c: VrmCharacter, ch: CharacterInShot, shot: Shot, fps: int):
    blinks = motion.blink_frames(shot.frames, fps, seed=hash(ch.id) % 1000) if ch.blink else set()
    used: set[tuple[str, str]] = set()
    names = ["happy", "angry", "sad", "relaxed", "surprised", "blink", "aa", "oh", "ih"]
    targets = {n: c.expression_targets(n) for n in names}
    for n in names:
        for mesh, key, _ in targets[n]:
            used.add((mesh, key))
    for f in range(1, shot.frames + 1):
        vals = {mk: 0.0 for mk in used}
        weights = _expression_weights(ch, f)
        if f in blinks:
            weights["blink"] = 1.0
        for a, b in ch.talking:
            if a <= f <= b:
                # placeholder de fala até o lip sync (Rhubarb): alterna vogais
                cyc = ((f - a) // 3) % 4
                weights[["aa", "oh", "ih", "aa"][cyc]] = [0.9, 0.6, 0.5, 0.3][cyc]
        for n, w in weights.items():
            for mesh, key, bw in targets.get(n, []):
                vals[(mesh, key)] = min(1.0, vals[(mesh, key)] + w * bw)
        for (mesh, key), v in vals.items():
            kb = c.shape_key(mesh, key)
            if kb is not None:
                kb.value = v
                kb.keyframe_insert("value", frame=f)


def build(shot: Shot, bible: SeriesBible, chars: dict, locs: dict, profile: RenderProfile, outdir: Path):
    scene = fresh_scene()
    look.setup_render(scene, profile, bible.style, shot.frames, str(outdir / "frames"))
    loc = locs[shot.location]
    look.setup_world(scene, loc.lighting, loc.fog_density, profile.volumetrics)
    env = location_mod.build(loc, scene)
    if profile.line_art:
        look.add_line_art(scene, env)

    actors = {}
    for ch in shot.characters:
        c = VrmCharacter(ch.id, str(chars[ch.id].model_path()))
        _animate_body(c, ch, shot, bible.style.fps, bible.style.animate_on_twos)
        _animate_face(c, ch, shot, bible.style.fps)
        actors[ch.id] = c

    follow = actors[shot.camera.follow].armature if shot.camera.follow else None
    camera_mod.build(shot.camera, scene, shot.frames, follow)
    scene.frame_set(1)
    return scene


def render(scene, outdir: Path, still: int | None = None):
    outdir.mkdir(parents=True, exist_ok=True)
    if still is not None:
        scene.frame_set(still)
        scene.render.filepath = str(outdir / f"still_{still:04d}.png")
        bpy.ops.render.render(write_still=True)
        return scene.render.filepath
    bpy.ops.render.render(animation=True)
    frames = outdir / "frames"
    if scene.frame_step > 1:  # preenche os quadros pulados repetindo o anterior
        last = None
        for f in range(scene.frame_start, scene.frame_end + 1):
            p = frames / f"{f:04d}.png"
            if p.exists():
                last = p
            elif last is not None:
                shutil.copyfile(last, p)
    return str(frames)


def save_blend(outdir: Path, name: str):
    outdir.mkdir(parents=True, exist_ok=True)
    p = outdir / f"{name}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(p), compress=True)
    return p
