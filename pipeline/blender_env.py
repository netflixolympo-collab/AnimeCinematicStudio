"""Prepara o Blender (bpy) sem interface: cena limpa + add-on VRM incorporado.

Falhas ao ativar o add-on são PROPAGADAS com a causa real (antes eram engolidas e só apareciam depois
como "operador import_scene.vrm não encontrado").
"""
import sys
import traceback

from . import THIRD_PARTY


class AddonError(RuntimeError):
    pass


def fresh_scene():
    if str(THIRD_PARTY) not in sys.path:
        sys.path.insert(0, str(THIRD_PARTY))
    import addon_utils
    import bpy

    bpy.ops.wm.read_factory_settings(use_empty=True)
    errors: list[BaseException] = []
    # read_factory_settings zera as preferências, então o add-on precisa ser reativado sempre.
    addon_utils.enable("io_scene_vrm", default_set=True, handle_error=errors.append)
    if errors or not hasattr(bpy.ops.import_scene, "vrm"):
        cause = "".join(traceback.format_exception(errors[0])) if errors else "operador import_scene.vrm ausente"
        raise AddonError(
            "Não foi possível ativar o add-on VRM (third_party/io_scene_vrm).\n"
            f"Causa real:\n{cause}\n"
            "Dica: um arquivo .py com nome de módulo padrão (ex.: struct.py, pickle.py) na pasta do script "
            "pode esconder o módulo do Python."
        )
    return bpy.context.scene
