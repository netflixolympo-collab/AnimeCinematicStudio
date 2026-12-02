"""Utilidades de rosto (piscadas).

Os movimentos de corpo da Fase 1 (idle/walk/cast por rotação direta) foram substituídos na Fase 3 pelo
motor com pés presos ao chão: ver performer.py (ator), locomotion.py (passos) e clips.py (tronco/braços).
"""
from __future__ import annotations

import random


def blink_frames(frames: int, fps: int, seed: int) -> set[int]:
    """Piscadas a cada 2–4.5 s; cada piscada dura 3 frames."""
    rnd = random.Random(seed)
    f, out = rnd.randint(int(0.6 * fps), int(1.5 * fps)), set()
    while f < frames:
        out.update(range(f, f + 3))
        f += rnd.randint(int(2 * fps), int(4.5 * fps))
    return out
