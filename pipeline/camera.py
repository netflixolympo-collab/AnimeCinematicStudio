"""Câmera cinematográfica: lente, movimento entre duas posições, alvo, tremor de mão e foco."""
from __future__ import annotations

import bpy
from mathutils import Vector

from .schema import Camera


def build(cam: Camera, scene, frames: int, follow_obj=None, follow_path=None):
    data = bpy.data.cameras.new("CAM")
    data.lens = cam.lens_mm
    data.sensor_width = 36
    data.clip_end = 300
    ob = bpy.data.objects.new("CAM", data)
    scene.collection.objects.link(ob)
    scene.camera = ob

    target = bpy.data.objects.new("CAM_target", None)
    scene.collection.objects.link(target)
    if follow_obj is not None and follow_path is None:
        target.parent = follow_obj
    tc = ob.constraints.new("TRACK_TO")
    tc.target = target
    tc.track_axis, tc.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"

    end = cam.end or cam.start
    for f, key in ((1, cam.start), (frames, end)):
        ob.location = key.position
        target.location = key.target
        ob.keyframe_insert("location", frame=f)
        target.keyframe_insert("location", frame=f)
    if follow_path is not None:
        # segue a TRAJETÓRIA planejada (suave), não o esqueleto animado em 2s — câmera sem trancos
        off = Vector(cam.start.target)
        for f in range(1, frames + 1):
            p = follow_path[f]
            target.location = (p.x + off.x, p.y + off.y, off.z)
            target.keyframe_insert("location", frame=f)
    interp = "BEZIER" if cam.easing == "ease" else "LINEAR"
    for o in (ob, target):
        for fc in o.animation_data.action.fcurves if hasattr(o.animation_data.action, "fcurves") else _fcurves(o):
            for kp in fc.keyframe_points:
                kp.interpolation = interp
            if cam.handheld > 0 and o is target:
                n = fc.modifiers.new("NOISE")
                n.scale, n.strength, n.phase = 18, cam.handheld * 2, hash(fc.array_index) % 100

    if cam.dof_fstop:
        data.dof.use_dof = True
        data.dof.focus_object = target
        data.dof.aperture_fstop = cam.dof_fstop
    return ob


def _fcurves(o):
    """Blender 5 usa ações em camadas (slots); este helper acha as F-curves de um objeto."""
    ad = o.animation_data
    act = ad.action
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            cb = strip.channelbag(ad.action_slot)
            if cb:
                out.extend(cb.fcurves)
    return out
