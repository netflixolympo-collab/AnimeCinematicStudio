"""Visual: render, mundo, luzes, material toon do cenário e contorno (Line Art)."""
from __future__ import annotations

import bpy
from mathutils import Vector

from .schema import RenderProfile, Style

LIGHTING = {
    # cor do céu, luz principal (cor, força, direção DE ONDE vem a luz), luz de recorte (cor, potência), névoa
    "moonlit": dict(sky=(0.010, 0.014, 0.035), key=((0.62, 0.72, 1.0), 2.6, (0.8, 0.35, 0.55)),
                    rim=((0.55, 0.35, 1.0), 900), fog=(0.35, 0.42, 0.65)),
    "ember_dusk": dict(sky=(0.035, 0.012, 0.010), key=((1.0, 0.55, 0.30), 2.8, (-0.85, 0.3, 0.3)),
                       rim=((1.0, 0.25, 0.10), 1100), fog=(0.6, 0.30, 0.20)),
}


def setup_render(scene, profile: RenderProfile, style: Style, frames: int, outdir: str):
    r = scene.render
    r.engine = profile.engine
    r.resolution_x, r.resolution_y = profile.resolution.width, profile.resolution.height
    r.resolution_percentage = 100
    r.fps = style.fps
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    r.filepath = outdir.rstrip("/\\") + "/"
    scene.frame_start, scene.frame_end = 1, frames
    scene.frame_step = profile.frame_step
    scene.view_settings.view_transform = style.view_transform
    scene.view_settings.look = "None"
    if profile.engine == "BLENDER_EEVEE":
        e = scene.eevee
        e.taa_render_samples = profile.eevee_samples
        e.use_shadows = True
        if hasattr(e, "use_volumetric_shadows"):
            e.use_volumetric_shadows = False
    elif profile.engine == "CYCLES":
        scene.cycles.samples = profile.cycles_samples
        scene.cycles.device = "GPU" if _has_gpu() else "CPU"


def _has_gpu() -> bool:
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                if any(d.type == kind for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = True
                    return True
            except TypeError:
                continue
    except Exception:
        pass
    return False


def setup_world(scene, lighting: str, fog_density: float, volumetrics: bool):
    cfg = LIGHTING[lighting]
    w = bpy.data.worlds.new("World")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*cfg["sky"], 1)
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    if volumetrics and fog_density > 0:
        vol = nt.nodes.new("ShaderNodeVolumePrincipled")
        vol.inputs["Color"].default_value = (*cfg["fog"], 1)
        vol.inputs["Density"].default_value = fog_density
        nt.links.new(vol.outputs[0], out.inputs["Volume"])

    key = bpy.data.objects.new("KEY_moon", bpy.data.lights.new("moon", "SUN"))
    col, strength, from_dir = cfg["key"]
    key.data.color, key.data.energy = col, strength
    key.data.angle = 0.02
    key.rotation_euler = (-Vector(from_dir)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(key)

    # preenchimento fraco do lado da câmera para o rosto continuar legível (convenção do anime)
    fill = bpy.data.objects.new("FILL", bpy.data.lights.new("fill", "SUN"))
    fill.data.color, fill.data.energy = (0.55, 0.6, 1.0), 0.35
    fill.rotation_euler = [v * 3.14159 / 180 for v in (60, 0, -25)]
    scene.collection.objects.link(fill)

    rim = bpy.data.objects.new("RIM", bpy.data.lights.new("rim", "SPOT"))
    rim.data.color, rim.data.energy = cfg["rim"]
    rim.data.spot_size = 1.2
    rim.location = (0.0, 4.5, 3.2)
    scene.collection.objects.link(rim)
    return rim


def toon_material(name: str, color, shadow_mul=0.25, ramp_pos=0.42):
    """Sombreamento de anime (cel): Diffuse -> Shader to RGB -> rampa de 2 tons. Funciona no EEVEE."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    diff = nt.nodes.new("ShaderNodeBsdfDiffuse")
    s2r = nt.nodes.new("ShaderNodeShaderToRGB")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "CONSTANT"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (*[c * shadow_mul for c in color], 1)
    ramp.color_ramp.elements[1].position = ramp_pos
    ramp.color_ramp.elements[1].color = (*color, 1)
    emit = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(diff.outputs[0], s2r.inputs[0])
    nt.links.new(s2r.outputs["Color"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], emit.inputs["Color"])
    nt.links.new(emit.outputs[0], out.inputs["Surface"])
    return m


def emissive_material(name: str, color, strength=4.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(e.outputs[0], o.inputs["Surface"])
    return m


def add_line_art(scene, collection, thickness=2.0):
    """Contorno estilo anime para o cenário (Grease Pencil Line Art). Falha de forma segura."""
    try:
        gp_data = bpy.data.grease_pencils.new("LineArt")
        layer = gp_data.layers.new("Lines")
        layer.frames.new(1)
        mat = bpy.data.materials.new("LineArtInk")
        bpy.data.materials.create_gpencil_data(mat)
        mat.grease_pencil.color = (0.02, 0.015, 0.03, 1)
        gp_data.materials.append(mat)
        ob = bpy.data.objects.new("LineArt", gp_data)
        scene.collection.objects.link(ob)
        mod = ob.modifiers.new("LineArt", "LINEART")
        mod.source_type = "COLLECTION"
        mod.source_collection = collection
        mod.target_layer = layer.name
        mod.target_material = mat
        mod.radius = thickness * 0.006  # Blender 5: espessura virou raio em metros
        mod.use_crease = True
        mod.crease_threshold = 2.4  # radianos ~ 137°
        return ob
    except Exception as exc:  # API do Grease Pencil muda entre versões
        print(f"[look] Line Art indisponível: {exc}")
        return None
