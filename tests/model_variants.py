"""Manequins de TESTE gerados na hora (nunca versionados): variações de escala de um VRM existente.

Servem para provar o motor em alturas diferentes (ex.: 1,18 m e 2,06 m) sem criar personagens.
"""
from pathlib import Path


def make_scaled(src: Path, factor: float, dst: Path) -> Path:
    """Importa src, escala o esqueleto + malhas uniformemente, aplica a escala e exporta como VRM 1.0."""
    import bpy

    from pipeline.blender_env import fresh_scene
    from pipeline.rig import VrmCharacter

    fresh_scene()
    c = VrmCharacter("variante", str(src), check=False)
    arm = c.armature
    objs = [arm] + [o for o in bpy.data.objects if o.parent is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    arm.scale = (factor, factor, factor)
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    # raios de colisores/juntas não escalam sozinhos: acompanha a escala para a física ficar coerente
    sb = arm.data.vrm_addon_extension.spring_bone1
    for col in sb.colliders:
        sh = col.shape
        for attr in ("sphere", "capsule"):
            g = getattr(sh, attr, None)
            if g is not None and hasattr(g, "radius"):
                g.radius *= factor
    for spring in sb.springs:
        for j in spring.joints:
            j.hit_radius *= factor
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    for o in objs:
        o.select_set(True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    res = bpy.ops.export_scene.vrm(filepath=str(dst))
    if res != {"FINISHED"}:
        raise RuntimeError(f"exportação da variante falhou: {res}")
    return dst
