"""Personagens VRM: importação, mapeamento humanoide e conversão de rotações.

Convenção: todas as rotações são descritas no espaço do armature em pose de repouso (T-pose VRM),
com o personagem olhando para -Y, X = lado esquerdo do personagem, Z = cima.
Isso torna os movimentos independentes da orientação interna dos ossos de cada modelo.
"""
from __future__ import annotations

import math

import bpy
from mathutils import Quaternion, Vector

HUMANOID = [
    "hips", "spine", "chest", "upper_chest", "neck", "head",
    "left_upper_leg", "left_lower_leg", "left_foot", "left_toes",
    "right_upper_leg", "right_lower_leg", "right_foot", "right_toes",
    "left_shoulder", "left_upper_arm", "left_lower_arm", "left_hand",
    "right_shoulder", "right_upper_arm", "right_lower_arm", "right_hand",
]


class VrmCharacter:
    def __init__(self, char_id: str, filepath: str, check: bool = True):
        """Importa o VRM. Com check=True, roda o verificador de compatibilidade (Fase 3.1) e recusa o modelo
        com mensagens claras se houver ERRO; AVISOS são impressos."""
        from pathlib import Path

        from . import compat

        report = compat.CompatReport(model=Path(filepath).name)
        if check:
            compat.check_file(Path(filepath), report)
            if not report.ok:
                raise compat.IncompatibleModel(report)
        before = set(bpy.data.objects)
        res = bpy.ops.import_scene.vrm(filepath=filepath)
        if res != {"FINISHED"}:
            # descobre a causa real (licença, formato) em vez de só "CANCELLED"
            why = compat.CompatReport(model=Path(filepath).name)
            compat.check_file(Path(filepath), why)
            detail = "; ".join(str(f) for f in why.findings) or "o add-on cancelou sem detalhar (veja o log [VRM Add-on])"
            raise RuntimeError(f"falha ao importar {filepath}: {res}. Causa: {detail}")
        new = [o for o in bpy.data.objects if o not in before]
        self.id = char_id
        self.armature = next(o for o in new if o.type == "ARMATURE")
        self.armature.name = f"CHR_{char_id}"
        self.meshes = [o for o in new if o.type == "MESH"]
        for o in new:  # colisores de spring bone não aparecem no render
            if o.type == "EMPTY":
                o.hide_render = True
        ext = self.armature.data.vrm_addon_extension.vrm1
        self.bones: dict[str, str] = {}
        for name in HUMANOID:
            hb = getattr(ext.humanoid.human_bones, name, None)
            if hb and hb.node.bone_name:
                self.bones[name] = hb.node.bone_name
        self._expr = ext.expressions
        for pb in self.armature.pose.bones:
            pb.rotation_mode = "QUATERNION"
        self.compat = report
        if check:
            compat.check_rig(self, report)
            if not report.ok:
                raise compat.IncompatibleModel(report)
            for f in report.findings:
                if f.level == compat.AVISO:
                    print(f"[compat] {char_id}: {f}")

    # ----- ossos -----
    def pbone(self, humanoid: str):
        return self.armature.pose.bones.get(self.bones.get(humanoid, ""))

    def set_rot(self, humanoid: str, q_rest_space: Quaternion):
        """Aplica uma rotação expressa no espaço de repouso do armature ao osso (rotação local)."""
        pb = self.pbone(humanoid)
        if pb is None:
            return
        b = pb.bone.matrix_local.to_quaternion()
        pb.rotation_quaternion = b.inverted() @ q_rest_space @ b

    def set_offset(self, humanoid: str, v_rest_space: Vector):
        pb = self.pbone(humanoid)
        if pb is None:
            return
        pb.location = pb.bone.matrix_local.to_3x3().inverted() @ Vector(v_rest_space)

    def key_pose(self, frame: int):
        for name in self.bones:
            pb = self.pbone(name)
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if name == "hips":
                pb.keyframe_insert("location", frame=frame)

    # ----- expressões (lidas das ligações do próprio VRM, portanto portáveis entre modelos) -----
    def expression_targets(self, name: str) -> list[tuple[str, str, float]]:
        if name == "neutral":
            return []
        e = getattr(self._expr.preset, name, None)
        if e is None:
            return []
        return [(b.node.mesh_object_name, b.index, b.weight) for b in e.morph_target_binds]

    def shape_key(self, mesh_name: str, key: str):
        o = bpy.data.objects.get(mesh_name)
        if o is None or o.data.shape_keys is None:
            return None
        return o.data.shape_keys.key_blocks.get(key)


def axis_q(axis: str, deg: float) -> Quaternion:
    v = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
    return Quaternion(v, math.radians(deg))
