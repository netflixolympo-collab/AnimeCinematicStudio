"""Movimento secundário (Fase 3): cabelo e partes soltas via spring bones do VRM.

NÃO reimplementa física: usa o simulador do add-on VRM (VRMC_springBone: rigidez, arrasto, gravidade,
colisores de esfera/cápsula). O add-on simula em tempo real ao trocar de frame; para render confiável
(frames fora de ordem, render em paralelo) nós "assamos": avançamos frame a frame, chamamos o
simulador em passos de 1/60 s e gravamos as rotações resultantes como keyframes.

Extras deste módulo:
- limite de ângulo por junta (evita oscilação exagerada e atravessamento extremo);
- pré-aquecimento (warm-up) para o cabelo já começar assentado no frame 1;
- adicionar cadeias extras (ex.: cordas da mochila do Seed-san, futuramente mangas/cachecol).
"""
from __future__ import annotations

import bpy

from .rig import VrmCharacter


def _handler_module():
    from io_scene_vrm.editor.spring_bone1 import handler  # type: ignore

    return handler


MIN_BONE_LEN = 0.001  # m: ossos menores que isso deixam a simulação instável (divisão por ~0)


def audit_springs(c: VrmCharacter) -> dict:
    """Auditoria do rig de física: juntas degeneradas (comprimento ~0) e cadeias sem colisor."""
    sb = c.armature.data.vrm_addon_extension.spring_bone1
    bones = c.armature.data.bones
    degenerate, no_colliders = [], []
    for spring in sb.springs:
        names = [j.node.bone_name for j in spring.joints if j.node.bone_name]
        if any(bones[n].length < MIN_BONE_LEN for n in names if n in bones):
            degenerate.append(spring.vrm_name)
        if len(spring.collider_groups) == 0:
            no_colliders.append(spring.vrm_name)
    return {"springs": len(sb.springs), "degenerate": degenerate, "no_colliders": no_colliders}


def spring_joint_bones(c: VrmCharacter, skip_springs: set[str] | None = None) -> list[str]:
    sb = c.armature.data.vrm_addon_extension.spring_bone1
    out = []
    for spring in sb.springs:
        if skip_springs and spring.vrm_name in skip_springs:
            continue
        for j in spring.joints:
            if j.node.bone_name and j.node.bone_name not in out:
                out.append(j.node.bone_name)
    return out


def add_chain_as_spring(c: VrmCharacter, name: str, bone_names: list[str], stiffness=1.0, drag=0.4,
                        gravity=0.6, hit_radius=0.02, collider_groups: list[str] | None = None):
    """Registra uma cadeia de ossos existente como spring (ex.: cordas soltas). Retorna False se faltar osso."""
    if not all(b in c.armature.data.bones for b in bone_names):
        return False
    sb = c.armature.data.vrm_addon_extension.spring_bone1
    spring = sb.springs.add()
    spring.vrm_name = name
    for b in bone_names:
        j = spring.joints.add()
        j.node.bone_name = b
        j.stiffness, j.drag_force, j.gravity_power, j.hit_radius = stiffness, drag, gravity, hit_radius
    for g in sb.collider_groups:
        if collider_groups is None or g.vrm_name in collider_groups:
            ref = spring.collider_groups.add()
            ref.collider_group_name = g.name
    return True


def tune(c: VrmCharacter, drag_min: float = 0.35, stiffness_scale: float = 1.0):
    """Arrasto mínimo (amortecimento) para o retorno ao repouso não 'quicar' demais."""
    sb = c.armature.data.vrm_addon_extension.spring_bone1
    for spring in sb.springs:
        for j in spring.joints:
            j.drag_force = max(j.drag_force, drag_min)
            j.stiffness *= stiffness_scale


def bake(scene, c: VrmCharacter, frame_start: int, frame_end: int, fps: int,
         max_angle_deg: float = 80.0, warmup_s: float = 1.0, on_twos: bool = False) -> dict:
    """Simula e grava keyframes nas juntas de spring. Retorna estatísticas para os testes."""
    h = _handler_module()
    arm = c.armature
    sb = arm.data.vrm_addon_extension.spring_bone1
    audit = audit_springs(c)
    bones = spring_joint_bones(c, set(audit["degenerate"]))  # cadeias degeneradas ficam fora (em repouso)
    for b in bones:
        arm.pose.bones[b].rotation_mode = "QUATERNION"
    rest = {b: arm.pose.bones[b].rotation_quaternion.copy() for b in bones}
    # o handler do add-on também roda em frame_change_pre; desligamos para não simular duas vezes
    removed = [fn for fn in list(bpy.app.handlers.frame_change_pre) if getattr(fn, "__module__", "").endswith("spring_bone1.handler")]
    for fn in removed:
        bpy.app.handlers.frame_change_pre.remove(fn)
    # a física precisa do movimento CONTÍNUO do corpo: com a animação "em 2s" (degraus), o cabelo levaria um
    # tranco a cada 2 frames e nunca assentaria. Durante a simulação interpolamos linearmente; depois volta.
    from .camera import _fcurves

    stepped = []
    for o in [arm] + [ob for ob in bpy.data.objects if ob.name.startswith(f"IK_{c.id}_")]:
        if o.animation_data and o.animation_data.action:
            for fc in _fcurves(o):
                for kp in fc.keyframe_points:
                    if kp.interpolation == "CONSTANT":
                        kp.interpolation = "LINEAR"
                        stepped.append(kp)
    sb.enable_animation = True
    per_bone_max: dict[str, float] = {}
    stats = {"bones": len(bones), "max_deflection_deg": 0.0, "clamped": 0, "energy": [], "audit": audit}
    prev_q = {}
    try:
        ctx = bpy.context
        h.reset_state(ctx)
        scene.frame_set(frame_start)
        for _ in range(int(warmup_s * 60)):
            h.update_pose_bone_rotations(ctx, 1 / 60)
        acc = 0.0
        for f in range(frame_start, frame_end + 1):
            scene.frame_set(f)
            if f > frame_start:
                acc += 60 / fps
                while acc >= 1.0:
                    h.update_pose_bone_rotations(ctx, 1 / 60)
                    acc -= 1.0
            e_sum = 0.0
            for b in bones:
                pb = arm.pose.bones[b]
                qv = pb.rotation_quaternion
                ang = rest[b].rotation_difference(qv).angle * 57.2958
                if ang > max_angle_deg:
                    pb.rotation_quaternion = rest[b].slerp(qv, max_angle_deg / ang)
                    stats["clamped"] += 1
                    ang = max_angle_deg
                stats["max_deflection_deg"] = max(stats["max_deflection_deg"], ang)
                per_bone_max[b] = max(per_bone_max.get(b, 0.0), ang)
                if b in prev_q:
                    dd = prev_q[b].rotation_difference(pb.rotation_quaternion).angle * 57.2958
                    e_sum += min(dd, 360 - dd)
                prev_q[b] = pb.rotation_quaternion.copy()
                if not on_twos or (f - frame_start) % 2 == 0 or f == frame_end:
                    pb.keyframe_insert("rotation_quaternion", frame=f)
            stats["energy"].append(round(e_sum / max(1, len(bones)), 3))  # graus/frame médios das juntas
    finally:
        for kp in stepped:
            kp.interpolation = "CONSTANT"
        stats["per_bone_max"] = {k: round(v, 1) for k, v in sorted(per_bone_max.items(), key=lambda x: -x[1])[:6]}
        sb.enable_animation = False  # a partir daqui valem só os keyframes assados
        for fn in removed:
            bpy.app.handlers.frame_change_pre.append(fn)
    if on_twos:
        from .camera import _fcurves

        for fc in _fcurves(arm):
            if any(f'"{b}"' in fc.data_path for b in bones):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
    return stats

