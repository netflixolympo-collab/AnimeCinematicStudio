"""Monta um plano completo no Blender a partir do YAML: cenário, personagens, animação, câmera, luz."""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import bpy

from . import camera as camera_mod
from . import location as location_mod
from . import look, motion, performer, secondary
from .blender_env import fresh_scene
from .rig import VrmCharacter
from .schema import CharacterInShot, RenderProfile, SeriesBible, Shot

TRANSITION = 6  # frames de mistura entre expressões
_PERF: dict = {}  # últimas performances montadas (usado por testes e medições)


def _make_props(shot: Shot, scene) -> dict:
    """Objetos simples de teste (não são assets da série)."""
    objs = {}
    for p in shot.props:
        if p.kind == "orb":
            bpy.ops.mesh.primitive_uv_sphere_add(radius=p.size[0] / 2, location=p.position)
        elif p.kind == "blade":
            bpy.ops.mesh.primitive_cube_add(size=1, location=p.position)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1, location=p.position)
        o = bpy.context.active_object
        o.name = f"PROP_{p.id}"
        if p.kind == "blade":
            o.scale = (0.025, 0.012, 0.42)  # lâmina ao longo do Z local
            o.data.materials.append(look.toon_material(f"blade_{p.id}", (0.78, 0.82, 0.92), 0.35))
        elif p.kind == "seat":
            o.scale = p.size
            o.data.materials.append(look.toon_material(f"seat_{p.id}", (0.30, 0.20, 0.14), 0.35))
        elif p.kind == "box":
            o.scale = p.size
            o.data.materials.append(look.toon_material(f"box_{p.id}", (0.75, 0.55, 0.25), 0.35))
        else:
            o.data.materials.append(look.emissive_material(f"orb_{p.id}", (0.45, 0.25, 1.0), 6))
        o.rotation_euler = (0, 0, math.radians(p.yaw_deg))
        if p.kind == "blade":
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        objs[p.id] = o
    return objs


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

    props = _make_props(shot, scene)
    specs = {p.id: p for p in shot.props}
    actors, performances = {}, {}
    on_twos = bible.style.animate_on_twos
    for ch in shot.characters:
        c = VrmCharacter(ch.id, str(chars[ch.id].model_path()))
        performances[ch.id] = performer.perform(scene, c, ch, shot, bible.style.fps, on_twos, props, specs)
        _animate_face(c, ch, shot, bible.style.fps)
        if ch.secondary_motion:
            for chain in chars[ch.id].secondary_chains:
                ok = secondary.add_chain_as_spring(c, chain.name, chain.bones, chain.stiffness, chain.drag,
                                                   chain.gravity, chain.hit_radius)
                if not ok:
                    print(f"[secondary] cadeia {chain.name} ignorada: ossos não encontrados em {ch.id}")
            overrides = {chain.name: chain.category for chain in chars[ch.id].secondary_chains if chain.category}
            overrides.update(chars[ch.id].spring_categories)
            secondary.tune(c, overrides)
            performances[ch.id].secondary = secondary.bake(scene, c, 1, shot.frames, bible.style.fps, on_twos=on_twos)
        actors[ch.id] = c
    _PERF.clear()
    _PERF.update(performances)

    follow = actors[shot.camera.follow].armature if shot.camera.follow else None
    path = performances[shot.camera.follow].timeline.root if shot.camera.follow else None
    camera_mod.build(shot.camera, scene, shot.frames, follow, follow_path=path)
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
