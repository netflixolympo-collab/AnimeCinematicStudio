"""Prepara o Blender (bpy) sem interface: cena limpa + add-on VRM incorporado."""
import sys

from . import THIRD_PARTY

_ready = False


def fresh_scene():
    global _ready
    if str(THIRD_PARTY) not in sys.path:
        sys.path.insert(0, str(THIRD_PARTY))
    import addon_utils
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    # read_factory_settings zera as preferências, então o add-on precisa ser reativado sempre.
    addon_utils.enable("io_scene_vrm", default_set=True, handle_error=None)
    _ready = True
    return bpy.context.scene
