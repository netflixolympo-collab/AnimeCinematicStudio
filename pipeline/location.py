"""Cenários procedurais (determinísticos pela semente). Substituíveis por .blend feitos à mão depois."""
from __future__ import annotations

import math
import random

import bpy

from .look import emissive_material, toon_material
from .schema import Location

STONE = (0.20, 0.20, 0.26)
GROUND = (0.07, 0.075, 0.10)


def _obj(name, mesh_op, coll, **kw):
    mesh_op(**kw)
    o = bpy.context.active_object
    o.name = name
    for c in o.users_collection:
        c.objects.unlink(o)
    coll.objects.link(o)
    return o


def _grid_material():
    """Chão quadriculado (50 cm): qualquer deslizamento de pé fica visível a olho nu."""
    m = bpy.data.materials.new("stage_grid")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    chk = nt.nodes.new("ShaderNodeTexChecker")
    chk.inputs["Scale"].default_value = 40.0  # plano de 20 m -> quadrados de 50 cm
    chk.inputs["Color1"].default_value = (0.20, 0.21, 0.27, 1)
    chk.inputs["Color2"].default_value = (0.11, 0.115, 0.15, 1)
    nt.links.new(chk.outputs["Color"], diff.inputs["Color"])
    nt.links.new(diff.outputs[0], out.inputs["Surface"])
    return m


def build_test_stage(loc: Location, scene):
    coll = bpy.data.collections.new(f"LOC_{loc.id}")
    scene.collection.children.link(coll)
    g = _obj("stage_floor", bpy.ops.mesh.primitive_plane_add, coll, size=20)
    g.data.materials.append(_grid_material())
    back = _obj("stage_backdrop", bpy.ops.mesh.primitive_plane_add, coll, size=40, location=(-12, 0, 6))
    back.rotation_euler = (0, math.radians(90), 0)
    back.data.materials.append(toon_material("backdrop", (0.06, 0.07, 0.12), 0.6))
    return coll


def build(loc: Location, scene):
    if loc.generator == "test_stage":
        return build_test_stage(loc, scene)
    coll = bpy.data.collections.new(f"LOC_{loc.id}")
    scene.collection.children.link(coll)
    rnd = random.Random(loc.seed)
    stone, ground = toon_material("stone", STONE), toon_material("ground", GROUND, 0.4)

    g = _obj("ground", bpy.ops.mesh.primitive_plane_add, coll, size=80)
    g.data.materials.append(ground)

    # Colunatas quebradas formando um corredor ao longo de Y
    for side in (-1, 1):
        for i in range(7):
            y = -2 + i * 3.2
            x = side * (3.4 + rnd.uniform(-0.3, 0.3))
            h = rnd.uniform(1.5, 6.5) if rnd.random() > 0.15 else 0.6
            p = _obj(f"pillar_{side}_{i}", bpy.ops.mesh.primitive_cylinder_add, coll,
                     vertices=10, radius=0.42, depth=h, location=(x, y, h / 2))
            p.rotation_euler = (rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), rnd.uniform(0, 1))
            p.data.materials.append(stone)
            cap = _obj(f"cap_{side}_{i}", bpy.ops.mesh.primitive_cube_add, coll,
                       size=1, location=(x, y, h + 0.12))
            cap.scale = (1.15, 1.15, 0.24)
            cap.rotation_euler = (0, rnd.uniform(-0.15, 0.15), rnd.uniform(0, 0.4))
            cap.data.materials.append(stone)
    # Arco ao fundo
    for x in (-1.6, 1.6):
        a = _obj(f"arch_leg_{x}", bpy.ops.mesh.primitive_cube_add, coll, size=1, location=(x, 20, 3))
        a.scale = (0.7, 0.9, 6)
        a.data.materials.append(stone)
    top = _obj("arch_top", bpy.ops.mesh.primitive_cube_add, coll, size=1, location=(0, 20, 6.3))
    top.scale = (4.6, 0.9, 0.7)
    top.data.materials.append(stone)
    # Escombros
    for i in range(40):
        r = rnd.uniform(0.15, 0.55)
        x = rnd.uniform(-7, 7)
        if abs(x) < 1.2:
            x += math.copysign(1.4, x)
        d = _obj(f"rubble_{i}", bpy.ops.mesh.primitive_cube_add, coll, size=1,
                 location=(x, rnd.uniform(-4, 22), r / 3))
        d.scale = (r, r * rnd.uniform(0.6, 1.4), r * 0.6)
        d.rotation_euler = (rnd.uniform(0, 0.4), rnd.uniform(0, 0.4), rnd.uniform(0, 3))
        d.data.materials.append(stone)
    # Lua
    moon = _obj("moon", bpy.ops.mesh.primitive_uv_sphere_add, coll, radius=4, location=(-14, 70, 26))
    moon.data.materials.append(emissive_material("moon", (0.75, 0.82, 1.0), 6))
    # Brasas/runas flutuantes (pontos de luz que dão escala e clima)
    rune = emissive_material("rune", (0.45, 0.25, 1.0), 12)
    for i in range(14):
        e = _obj(f"ember_{i}", bpy.ops.mesh.primitive_ico_sphere_add, coll, subdivisions=1, radius=0.03,
                 location=(rnd.uniform(-3, 3), rnd.uniform(-1, 12), rnd.uniform(0.3, 3)))
        e.data.materials.append(rune)
    return coll
