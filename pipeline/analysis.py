"""Medições objetivas de qualidade de animação (Fase 3).

Tudo é medido no pose AVALIADO pelo Blender (depois de constraints/IK), frame a frame:
- pés (Fase 3.1): pela MALHA DEFORMADA — vértices ligados aos ossos do pé/dedos. No início de cada apoio o
  vértice mais baixo vira "âncora" e seu deslocamento horizontal é o deslizamento real da sola; a altura mínima
  desses vértices é o contato/penetração. Sem medidas fixas de nenhum modelo. (Se o modelo não tiver pesos
  nos ossos do pé, cai para a estimativa por ossos e o relatório avisa: foot_method="ossos");
- suavidade/transições: maior variação angular de um osso entre frames consecutivos (picos = "estalos");
- interpenetração (aproximação por ossos): mão dentro do tronco, joelhos cruzando.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import bpy  # noqa: F401  (importar bpy é o que disponibiliza o módulo mathutils)
from mathutils import Vector

CONTACT_Z = 0.025  # m: sola abaixo disso = pé no chão
HEEL_OFFSET_REST = Vector((0.0, 0.03, -0.07))  # só no modo de reserva por ossos (sem pesos de pé na malha)
FOOT_WEIGHT_MIN = 0.3


@dataclass
class FootSample:
    heel: Vector
    toe: Vector

    @property
    def low(self) -> float:
        return min(self.heel.z, self.toe.z)

    @property
    def contact_point(self) -> Vector:
        return self.heel if self.heel.z <= self.toe.z else self.toe


@dataclass
class Report:
    frames: int
    foot_method: str = "malha"
    planted_slide_max_cm: dict[str, float] = field(default_factory=dict)  # pé que DEVERIA estar parado
    planted_float_max_cm: dict[str, float] = field(default_factory=dict)  # sola acima do chão quando apoiado
    slide_max_cm_per_frame: dict[str, float] = field(default_factory=dict)
    slide_total_cm: dict[str, float] = field(default_factory=dict)
    contact_frames: dict[str, int] = field(default_factory=dict)
    min_sole_z_cm: float = 0.0
    min_sole_where: str = ''
    max_bone_step_deg: float = 0.0
    max_bone_step_where: str = ""
    pops: list = field(default_factory=list)  # descontinuidades: pico isolado >25° e >2x os vizinhos
    hand_in_torso_frames: int = 0
    knee_cross_frames: int = 0

    def as_dict(self) -> dict:
        return {k: (round(v, 2) if isinstance(v, float) else
                    {kk: round(vv, 2) for kk, vv in v.items()} if isinstance(v, dict) else v)
                for k, v in self.__dict__.items()}


def _world(arm, bone_name: str, which: str = "head") -> Vector:
    pb = arm.pose.bones[bone_name]
    return arm.matrix_world @ (pb.head if which == "head" else pb.tail)


def foot_sample(arm, bones: dict[str, str], side: str) -> FootSample:
    pb = arm.pose.bones[bones[f"{side}_foot"]]
    rest_rot = pb.bone.matrix_local.to_3x3()
    local_off = rest_rot.inverted() @ HEEL_OFFSET_REST  # vetor no espaço do osso
    heel = arm.matrix_world @ (pb.matrix @ local_off)  # pb.matrix: pose do osso no espaço do armature
    toes = bones.get(f"{side}_toes")
    toe = _world(arm, toes, "tail") if toes else _world(arm, bones[f"{side}_foot"], "tail")
    return FootSample(heel=heel, toe=toe)


class FootMesh:
    """Vértices da malha ligados aos ossos do pé/dedos de cada lado (pesos >= FOOT_WEIGHT_MIN)."""

    def __init__(self, arm, bones: dict[str, str]):
        self.sets: dict[str, list[tuple[object, list[int]]]] = {"left": [], "right": []}
        for side in ("left", "right"):
            names = {bones.get(f"{side}_foot"), bones.get(f"{side}_toes")} - {None}
            for o in bpy.data.objects:
                if o.type != "MESH" or o.parent != arm:
                    continue
                gidx = {g.index for g in o.vertex_groups if g.name in names}
                if not gidx:
                    continue
                ids = [v.index for v in o.data.vertices
                       if sum(g.weight for g in v.groups if g.group in gidx) >= FOOT_WEIGHT_MIN]
                if ids:
                    self.sets[side].append((o, ids))
        self.ok = all(self.sets[s] for s in ("left", "right"))

    def sample(self, depsgraph) -> dict[str, list[tuple[tuple, Vector]]]:
        """Por lado: lista de ((objeto, índice), posição no mundo) dos vértices do pé."""
        out = {"left": [], "right": []}
        cache = {}
        for side in ("left", "right"):
            for o, ids in self.sets[side]:
                if o.name not in cache:
                    ev = o.evaluated_get(depsgraph)
                    me = ev.to_mesh()
                    mw = o.matrix_world.copy()
                    cache[o.name] = [mw @ v.co for v in me.vertices]
                    ev.to_mesh_clear()
                co = cache[o.name]
                out[side].extend(((o.name, i), co[i]) for i in ids if i < len(co))
        return out


def analyze(scene, arm, bones: dict[str, str], frame_range: tuple[int, int] | None = None,
            ignore_step_frames: set[int] | None = None, planted: dict | None = None) -> Report:
    f0, f1 = frame_range or (scene.frame_start, scene.frame_end)
    rep = Report(frames=f1 - f0 + 1)
    prev_feet: dict[str, FootSample] = {}
    prev_rot: dict[str, object] = {}
    hist: dict[str, list] = {}
    steps2: dict[str, list[tuple[int, float]]] = {}
    min_z = 9.0
    min_where = ''
    sides = ("left", "right")
    anchor: dict[str, Vector | None] = {s: None for s in sides}
    for s in sides:
        rep.planted_slide_max_cm[s] = 0.0
        rep.planted_float_max_cm[s] = 0.0
        rep.slide_max_cm_per_frame[s] = 0.0
        rep.slide_total_cm[s] = 0.0
        rep.contact_frames[s] = 0
    watch = [b for k, b in bones.items() if k in (
        "hips", "spine", "chest", "neck", "head", "left_upper_leg", "right_upper_leg", "left_lower_leg",
        "right_lower_leg", "left_upper_arm", "right_upper_arm", "left_lower_arm", "right_lower_arm")]
    fm = FootMesh(arm, bones)
    rep.foot_method = "malha" if fm.ok else "ossos"
    anchor_id: dict[str, tuple | None] = {s: None for s in sides}
    lat = abs((arm.data.bones[bones["left_upper_leg"]].head_local.x))  # largura do quadril: escala do modelo
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        verts = fm.sample(bpy.context.evaluated_depsgraph_get()) if fm.ok else None
        for s in sides:
            if verts is not None:
                low_id, low_p = min(verts[s], key=lambda t: t[1].z)
                fs = FootSample(heel=low_p, toe=low_p)
            else:
                fs = foot_sample(arm, bones, s)
            if fs.low < min_z:
                min_z, min_where = fs.low, f"{s}@{f}({'calcanhar' if fs.heel.z <= fs.toe.z else 'ponta'})"
            if planted is not None:
                inside = any(a <= f <= b for a, b in planted.get(s, []))
                if inside:
                    if verts is not None:
                        if anchor_id[s] is None:
                            anchor_id[s] = low_id
                            anchor[s] = low_p.copy()
                        cp = dict(verts[s])[anchor_id[s]]  # o MESMO vértice da sola ao longo do apoio
                    else:
                        cp = fs.contact_point
                        if anchor[s] is None:
                            anchor[s] = cp.copy()
                    dev = (Vector((cp.x, cp.y)) - Vector((anchor[s].x, anchor[s].y))).length * 100
                    rep.planted_slide_max_cm[s] = max(rep.planted_slide_max_cm[s], dev)
                    rep.planted_float_max_cm[s] = max(rep.planted_float_max_cm[s], fs.low * 100)
                else:
                    anchor[s] = None
                    anchor_id[s] = None
            p = prev_feet.get(s)
            if p is not None and fs.low < CONTACT_Z and p.low < CONTACT_Z:
                a, b = p.contact_point, fs.contact_point
                d = (Vector((b.x, b.y)) - Vector((a.x, a.y))).length * 100
                rep.slide_max_cm_per_frame[s] = max(rep.slide_max_cm_per_frame[s], d)
                rep.slide_total_cm[s] += d
                rep.contact_frames[s] += 1
            prev_feet[s] = fs
        for bn in watch:
            q = (arm.matrix_world @ arm.pose.bones[bn].matrix).to_quaternion()
            pq = prev_rot.get(bn)
            if pq is not None and not (ignore_step_frames and f in ignore_step_frames):
                ang = pq.rotation_difference(q).angle * 57.2958
                ang = min(ang, 360.0 - ang)  # q e -q são a mesma rotação
                if ang > rep.max_bone_step_deg:
                    rep.max_bone_step_deg, rep.max_bone_step_where = ang, f"{bn}@{f}"
            prev_rot[bn] = q
            hist.setdefault(bn, []).append(q)
            if len(hist[bn]) >= 3:  # variação em 2 frames (robusto a animação em 2s)
                a2 = hist[bn][-3].rotation_difference(q).angle * 57.2958
                steps2.setdefault(bn, []).append((f, min(a2, 360.0 - a2)))
        # interpenetração aproximada
        hips = _world(arm, bones["hips"])
        chest = _world(arm, bones.get("chest", bones["spine"]))
        axis = chest - hips
        for s in sides:
            h = _world(arm, bones[f"{s}_hand"])
            t = max(0.0, min(1.0, (h - hips).dot(axis) / axis.length_squared))
            if (h - (hips + axis * t)).length < 1.24 * lat:  # raio do tronco ~ proporcional ao quadril
                rep.hand_in_torso_frames += 1
        kl, kr = _world(arm, bones["left_lower_leg"]), _world(arm, bones["right_lower_leg"])
        lateral = (arm.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
        if (kl - kr).dot(lateral) < 0.45 * lat:
            rep.knee_cross_frames += 1
    # POP = pico ISOLADO de rotação (descontinuidade): a variação em 2 frames é grande (>25°) e maior que o
    # dobro das variações dos intervalos vizinhos (f-2 e f+2). Movimento rápido sustentado (golpe, balanço de
    # braço na corrida) não conta: os vizinhos também são rápidos.
    for bn, series in steps2.items():
        by_f = dict(series)
        for f, v in series:
            if ignore_step_frames and f in ignore_step_frames:
                continue
            a, b = by_f.get(f - 2), by_f.get(f + 2)
            if a is None or b is None:
                continue
            if v > 25 and v > 2.0 * max(a, b) + 5:
                rep.pops.append(f"{bn}@{f}:{v:.0f}°(viz {a:.0f}/{b:.0f}°)")
    rep.min_sole_z_cm = min_z * 100
    rep.min_sole_where = min_where
    return rep
