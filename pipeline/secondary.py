"""Movimento secundário (Fase 3): cabelo e partes soltas via spring bones do VRM.

NÃO reimplementa física: usa o simulador do add-on VRM (VRMC_springBone: rigidez, arrasto, gravidade,
colisores de esfera/cápsula). O add-on simula em tempo real ao trocar de frame; para render confiável
(frames fora de ordem, render em paralelo) nós "assamos": avançamos frame a frame, chamamos o
simulador em passos de 1/60 s e gravamos as rotações resultantes como keyframes.

Extras deste módulo:
- CATEGORIAS por cadeia (Fase 3.1): cabelo, saia, manga, cachecol, acessório — cada uma com amortecimento,
  rigidez e limite angular próprios. Detectadas pelo nome (convenção VRoid: Hair, Skirt, TopsUpperLeg,
  TopsUpperArm/Sleeve, Muffler/Scarf, Bust…) ou definidas na ficha técnica;
- limite angular SINCRONIZADO com o simulador: ao limitar uma junta, a posição da ponta também é escrita no
  estado interno do add-on (senão a simulação continua de onde estava e o limite "briga" com ela = tremulação);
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

# Parâmetros por categoria. drag_min = amortecimento mínimo; stiffness_scale multiplica a rigidez do modelo;
# limit = desvio máximo (graus) em relação ao repouso — alto o bastante para movimento legítimo (saia empurrada
# pela coxa, cabelo esvoaçando na corrida), servindo só como proteção contra explosão numérica.
CATEGORIES = {
    # cabelo: amortecimento 0,75 medido como o ponto em que a tremulação por colisão com a cabeça some
    # (2º modelo, corrida: 615 -> 21 inversões rápidas) mantendo reação visível (pico ~5,5°/quadro)
    "hair": {"drag_min": 0.75, "stiffness_scale": 1.3, "limit": 120.0},
    "skirt": {"drag_min": 0.50, "stiffness_scale": 1.0, "limit": 130.0},
    "sleeve": {"drag_min": 0.40, "stiffness_scale": 1.0, "limit": 110.0},
    "scarf": {"drag_min": 0.30, "stiffness_scale": 0.8, "limit": 160.0},
    "accessory": {"drag_min": 0.40, "stiffness_scale": 1.0, "limit": 100.0},
}
_RULES = [  # (trecho do nome, categoria) — primeira que casar vence; nomes comparados em minúsculas
    ("hair", "hair"), ("bang", "hair"), ("ponytail", "hair"),
    ("skirt", "skirt"), ("upperleg", "skirt"), ("tops_leg", "skirt"), ("coat", "skirt"),
    ("sleeve", "sleeve"), ("upperarm", "sleeve"), ("lowerarm", "sleeve"),
    ("scarf", "scarf"), ("muffler", "scarf"), ("mufla", "scarf"), ("cachecol", "scarf"),
]


def categorize(name: str, overrides: dict[str, str] | None = None) -> str:
    if overrides and name in overrides:
        return overrides[name]
    low = name.lower()
    for key, cat in _RULES:
        if key in low:
            return cat
    return "accessory"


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
    cats: dict[str, int] = {}
    for spring in sb.springs:
        cat = categorize(spring.vrm_name, getattr(c, "spring_categories", None))
        cats[cat] = cats.get(cat, 0) + 1
    return {"springs": len(sb.springs), "degenerate": degenerate, "no_colliders": no_colliders, "categories": cats}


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


def tune(c: VrmCharacter, overrides: dict[str, str] | None = None) -> dict[str, str]:
    """Ajuste POR CATEGORIA (amortecimento mínimo e rigidez). Retorna {cadeia: categoria}."""
    sb = c.armature.data.vrm_addon_extension.spring_bone1
    c.spring_categories = overrides or {}
    chosen = {}
    for spring in sb.springs:
        cat = categorize(spring.vrm_name, overrides)
        p = CATEGORIES[cat]
        chosen[spring.vrm_name] = cat
        for j in spring.joints:
            j.drag_force = max(j.drag_force, p["drag_min"])
            j.stiffness *= p["stiffness_scale"]
    return chosen


def _joint_index(c: VrmCharacter, skip: set[str]) -> dict[str, tuple]:
    """osso -> (categoria, junta seguinte do simulador) para sincronizar o estado ao limitar."""
    sb = c.armature.data.vrm_addon_extension.spring_bone1
    out = {}
    for spring in sb.springs:
        if spring.vrm_name in skip:
            continue
        cat = categorize(spring.vrm_name, getattr(c, "spring_categories", None))
        joints = list(spring.joints)
        for i, j in enumerate(joints):
            if j.node.bone_name:
                nxt = joints[i + 1] if i + 1 < len(joints) else None
                out.setdefault(j.node.bone_name, (cat, nxt))
    return out


def bake(scene, c: VrmCharacter, frame_start: int, frame_end: int, fps: int,
         max_angle_deg: float | None = None, warmup_s: float = 1.0, on_twos: bool = False,
         substeps: int | None = 3) -> dict:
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
    stats = {"bones": len(bones), "max_deflection_deg": 0.0, "clamped": 0, "energy": [], "audit": audit,
             "clamped_by_category": {}, "max_by_category": {}, "jitter_flips": 0, "jitter_by_category": {}}
    last_defl: dict[str, float] = {}
    last_vel: dict[str, float] = {}
    last_vel2: dict[str, float] = {}
    jidx = _joint_index(c, set(audit["degenerate"]))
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
                if substeps:  # passo UNIFORME: mesmo número de subpassos em todo quadro
                    for _ in range(substeps):
                        h.update_pose_bone_rotations(ctx, 1 / (fps * substeps))
                else:  # comportamento anterior: 60 Hz fixo (2 ou 3 subpassos alternados a 24 fps)
                    acc += 60 / fps
                    while acc >= 1.0:
                        h.update_pose_bone_rotations(ctx, 1 / 60)
                        acc -= 1.0
            e_sum = 0.0
            clamped_now = []
            for b in bones:
                pb = arm.pose.bones[b]
                qv = pb.rotation_quaternion
                ang = rest[b].rotation_difference(qv).angle * 57.2958
                ang = min(ang, 360.0 - ang)
                cat, nxt = jidx.get(b, ("accessory", None))
                limit = max_angle_deg if max_angle_deg is not None else CATEGORIES[cat]["limit"]
                stats["max_by_category"][cat] = round(max(stats["max_by_category"].get(cat, 0.0), ang), 1)
                # TREMULAÇÃO = vibração de alta frequência: o sentido alterna em quadros CONSECUTIVOS (+,-,+)
                # com amplitude > 1,5°/quadro. Um balanço amortecido (inverte a cada meio ciclo) não conta.
                if b in last_defl:
                    vel = ang - last_defl[b]
                    v1, v2 = last_vel.get(b), last_vel2.get(b)
                    if v1 is not None and v2 is not None and vel * v1 < 0 and v1 * v2 < 0 \
                            and min(abs(vel), abs(v1), abs(v2)) > 1.5:
                        stats["jitter_flips"] += 1
                        stats["jitter_by_category"][cat] = stats["jitter_by_category"].get(cat, 0) + 1
                    if v1 is not None:
                        last_vel2[b] = v1
                    last_vel[b] = vel
                last_defl[b] = ang
                if ang > limit:
                    pb.rotation_quaternion = rest[b].slerp(qv, limit / ang)
                    stats["clamped"] += 1
                    stats["clamped_by_category"][cat] = stats["clamped_by_category"].get(cat, 0) + 1
                    clamped_now.append((b, nxt))
                    ang = limit
                stats["max_deflection_deg"] = max(stats["max_deflection_deg"], ang)
                per_bone_max[b] = max(per_bone_max.get(b, 0.0), ang)
                if b in prev_q:
                    dd = prev_q[b].rotation_difference(pb.rotation_quaternion).angle * 57.2958
                    e_sum += min(dd, 360 - dd)
                prev_q[b] = pb.rotation_quaternion.copy()
                if not on_twos or (f - frame_start) % 2 == 0 or f == frame_end:
                    pb.keyframe_insert("rotation_quaternion", frame=f)
            stats["energy"].append(round(e_sum / max(1, len(bones)), 3))  # graus/frame médios das juntas
            if clamped_now:  # sincroniza: a ponta limitada vira o estado do simulador (sem velocidade "fantasma")
                bpy.context.view_layer.update()
                for b, nxt in clamped_now:
                    if nxt is None:
                        continue
                    tail = arm.matrix_world @ arm.pose.bones[b].tail
                    st = nxt.animation_state
                    st.current_world_translation = tail
                    st.previous_world_translation = tail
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

