"""Inspeciona um VRM: ossos humanoides, shape keys e expressões. Uso: python tools/inspect_vrm.py <arquivo.vrm>"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "third_party"))
import bpy  # noqa: E402
import addon_utils  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable("io_scene_vrm", default_set=True, handle_error=None)
print("IMPORT", bpy.ops.import_scene.vrm(filepath=sys.argv[1]))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
print("ARMATURE", arm.name, len(arm.data.bones), "bones; dims", [round(x, 2) for x in arm.dimensions])
hb = arm.data.vrm_addon_extension.vrm1.humanoid.human_bones
for n in ["hips", "spine", "chest", "neck", "head", "left_upper_leg", "left_lower_leg", "left_foot",
          "left_upper_arm", "left_lower_arm", "left_hand", "right_upper_arm"]:
    print(" ", n, "->", getattr(hb, n).node.bone_name)
for o in bpy.data.objects:
    if o.type == "MESH" and o.data.shape_keys:
        print("SHAPEKEYS", o.name, [k.name for k in o.data.shape_keys.key_blocks])
ex = arm.data.vrm_addon_extension.vrm1.expressions
print("EXPR presets:", [n for n in ("happy", "angry", "sad", "relaxed", "surprised", "aa", "ih", "ou", "ee", "oh", "blink")])
b = arm.data.bones[hb.left_upper_arm.node.bone_name]
print("L_UPPER_ARM head/tail", [round(v, 3) for v in b.head_local], [round(v, 3) for v in b.tail_local])
