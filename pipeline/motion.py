"""Biblioteca de movimentos procedurais (ciclos de animação reais sobre o esqueleto).

Cada função recebe a fase/tempo e devolve uma pose. O construtor de planos aplica as poses
frame a frame e grava keyframes ("em 2s" quando o estilo pede, como no anime).
"""
from __future__ import annotations

import math
import random

from mathutils import Vector

from .rig import VrmCharacter, axis_q

ARM_DOWN = 72.0  # graus para baixar os braços da T-pose


def base_pose(c: VrmCharacter, breath: float = 0.0, arm_swing: float = 0.0, elbow: float = 12.0):
    """Pose relaxada: braços baixados, cotovelos levemente dobrados, respiração."""
    for side, sgn in (("left", 1), ("right", -1)):
        down = axis_q("y", sgn * ARM_DOWN)
        swing = axis_q("x", -arm_swing * (1 if side == "left" else -1))
        c.set_rot(f"{side}_upper_arm", swing @ down)
        c.set_rot(f"{side}_lower_arm", axis_q("z", -sgn * elbow))
        c.set_rot(f"{side}_shoulder", axis_q("y", sgn * 3 * breath))
    c.set_rot("chest", axis_q("x", -1.5 * breath))
    c.set_rot("spine", axis_q("x", 0))
    c.set_rot("neck", axis_q("x", 0))
    c.set_rot("head", axis_q("x", 0))
    for side in ("left", "right"):
        c.set_rot(f"{side}_upper_leg", axis_q("x", 0))
        c.set_rot(f"{side}_lower_leg", axis_q("x", 0))
        c.set_rot(f"{side}_foot", axis_q("x", 0))
    c.set_offset("hips", Vector((0, 0, 0)))
    c.set_rot("hips", axis_q("x", 0))


def idle(c: VrmCharacter, t: float, seed: int = 0):
    breath = math.sin(t * 2 * math.pi / 3.2)
    base_pose(c, breath=breath)
    # leve deslocamento de peso e olhar vivo
    sway = math.sin(t * 2 * math.pi / 5.0)
    c.set_rot("hips", axis_q("y", 1.2 * sway))
    c.set_rot("spine", axis_q("y", -1.0 * sway))
    c.set_rot("head", axis_q("z", 4 * math.sin(t * 0.9 + seed)) @ axis_q("x", 2 * math.sin(t * 0.6)))


def walk(c: VrmCharacter, t: float, speed: float = 1.1, stride: float = 0.62):
    """Ciclo de caminhada: pernas, joelhos, pés, quadril (sobe/desce e gira) e braços em oposição."""
    cadence = speed / stride  # passos por segundo... um ciclo = 2 passos
    ph = 2 * math.pi * t * cadence / 2
    s = math.sin(ph)
    base_pose(c, breath=0, arm_swing=18 * s, elbow=18)
    for side, sg in (("left", 1), ("right", -1)):
        p = ph if side == "left" else ph + math.pi
        thigh = -26 * math.sin(p)  # negativo = para frente
        knee = 8 + 34 * max(0.0, math.sin(p + 1.2))  # dobra ao passar a perna
        foot = -10 * math.sin(p - 0.6)
        c.set_rot(f"{side}_upper_leg", axis_q("x", thigh))
        c.set_rot(f"{side}_lower_leg", axis_q("x", knee))
        c.set_rot(f"{side}_foot", axis_q("x", foot))
    c.set_offset("hips", Vector((0, 0, -0.025 + 0.025 * abs(math.cos(ph)))))
    c.set_rot("hips", axis_q("z", 6 * s) @ axis_q("x", -3))
    c.set_rot("spine", axis_q("z", -8 * s) @ axis_q("x", 2))
    c.set_rot("head", axis_q("z", 3 * s))


def cast(c: VrmCharacter, t: float, dur: float):
    """Gesto de conjurar: braço direito ergue para frente, corpo se firma, cabeça acompanha."""
    k = min(1.0, t / max(dur * 0.35, 0.01))
    k = k * k * (3 - 2 * k)  # suavização
    idle(c, t)
    # a partir do braço baixado, gira para frente e para cima (rotação sobre X no espaço de repouso)
    up = axis_q("x", -95 * k) @ axis_q("y", -ARM_DOWN)
    c.set_rot("right_upper_arm", up)
    c.set_rot("right_lower_arm", axis_q("z", 5 * (1 - k)))
    c.set_rot("left_upper_arm", axis_q("x", 15 * k) @ axis_q("y", ARM_DOWN - 10 * k))
    c.set_rot("spine", axis_q("z", 10 * k) @ axis_q("x", -4 * k))
    c.set_rot("head", axis_q("x", -6 * k))
    c.set_rot("left_upper_leg", axis_q("x", -10 * k) @ axis_q("y", 6 * k))
    c.set_rot("right_upper_leg", axis_q("x", 12 * k))
    c.set_rot("right_lower_leg", axis_q("x", 10 * k))


def blink_frames(frames: int, fps: int, seed: int) -> set[int]:
    """Piscadas a cada 2–4.5 s; cada piscada dura 4 frames (fecha-fecha-abre)."""
    rnd = random.Random(seed)
    f, out = rnd.randint(int(0.6 * fps), int(1.5 * fps)), set()
    while f < frames:
        out.update(range(f, f + 3))
        f += rnd.randint(int(2 * fps), int(4.5 * fps))
    return out
