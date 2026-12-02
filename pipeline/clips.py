"""Clipes de corpo (tronco, cabeça, braços) — Fase 3.

Cada clipe é uma função (contexto) -> {osso_humanoide: Quaternion no espaço de repouso}.
As pernas NÃO estão aqui: são resolvidas por IK a partir dos passos planejados (locomotion.py).

Convenções de rotação no espaço de repouso (personagem olha para -Y, X = esquerda dele):
  X+  : inclina para frente (coluna/cabeça)          Z+ : gira para a esquerda dele
  Y+  : inclina para a esquerda dele                  braço: Ry(±72) abaixa da T-pose; Rx(-a) leva o braço para frente
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from mathutils import Quaternion

ARM_DOWN = 72.0
TAU = 2 * math.pi


def q(axis: str, deg: float) -> Quaternion:
    v = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
    return Quaternion(v, math.radians(deg))


def sgn(side: str) -> int:
    return 1 if side == "left" else -1


def arm(side: str, down: float = ARM_DOWN, fwd: float = 0.0, back_sweep: float = 0.0) -> Quaternion:
    """Braço: abaixa 'down' graus da T-pose, depois balança 'fwd' graus para frente."""
    return q("x", -fwd) @ q("y", sgn(side) * down) @ q("z", -sgn(side) * back_sweep)


def elbow(side: str, bend: float) -> Quaternion:
    return q("z", -sgn(side) * bend)


def smooth(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def window(t: float, a: float, b: float) -> float:
    """0 antes de a, sobe até 1 em b (suave)."""
    return smooth((t - a) / max(1e-6, b - a))


@dataclass
class Ctx:
    t: float  # segundos desde o início da ação
    dur: float  # duração da ação (s)
    phase: float = 0.0  # fase da passada (ciclos)
    speed: float = 0.0
    accel: float = 0.0
    yaw_rate: float = 0.0  # rad/s
    seed: int = 0
    params: dict | None = None


# ------------------------------------------------------------------ base
def idle(c: Ctx) -> dict:
    br = math.sin(c.t * TAU / 3.4 + c.seed)
    sway = math.sin(c.t * TAU / 6.0 + c.seed * 0.7)
    out = {
        "spine": q("y", -0.8 * sway),
        "chest": q("x", -1.2 * br),
        "neck": q("x", 0.0),
        "head": q("z", 3.5 * math.sin(c.t * 0.8 + c.seed)) @ q("x", 1.5 * math.sin(c.t * 0.55)),
        "hips": q("y", 1.0 * sway),
    }
    for s in ("left", "right"):
        out[f"{s}_upper_arm"] = arm(s, ARM_DOWN + 1.5 * br, fwd=3)
        out[f"{s}_lower_arm"] = elbow(s, 14)
        out[f"{s}_shoulder"] = q("y", sgn(s) * 2.0 * br)
        out[f"{s}_hand"] = q("x", 0)
    return out


def locomotion(c: Ctx) -> dict:
    # r: 0 = andar, 1 = correr. Mistura CONTÍNUA pela velocidade (sem troca brusca de postura).
    r = smooth((c.speed - 1.6) / 1.2)
    k = min(1.0, c.speed / (1.3 + 2.2 * r))
    a = math.cos(TAU * c.phase)
    amp = (16 + 22 * r) * k
    lean = (2.5 + 6.5 * r) * k + max(-6, min(10, c.accel * 2.2))
    out = {
        "hips": q("z", (6 + 3 * r) * k * a) @ q("x", 2 * k),
        "spine": q("z", -4 * k * a) @ q("x", lean * 0.5),
        "chest": q("z", -(4 + 2 * r) * k * a) @ q("x", lean * 0.5) @ q("y", -math.degrees(c.yaw_rate) * 0.04),
        "neck": q("z", 3 * k * a),
        "head": q("z", 2 * k * a) @ q("x", -lean * 0.6),
    }
    for s in ("left", "right"):
        swing = amp * a * (1 if s == "left" else -1)
        out[f"{s}_upper_arm"] = arm(s, ARM_DOWN - 8 * r, fwd=swing + 2 + 6 * r)
        out[f"{s}_lower_arm"] = elbow(s, 18 + 67 * r + max(0, swing) * 0.6)
        out[f"{s}_hand"] = q("x", 0)
    return out


def turn_in_place(c: Ctx) -> dict:
    """O olhar e o tronco antecipam o giro; o quadril vem depois."""
    lead = math.degrees(c.yaw_rate) * 0.18
    out = idle(c)
    out["head"] = q("z", lead * 1.0) @ out["head"]
    out["neck"] = q("z", lead * 0.6)
    out["chest"] = q("z", lead * 0.4) @ out["chest"]
    return out


# ------------------------------------------------------------------ olhar (camada aditiva)
def look_offsets(yaw_deg: float, pitch_deg: float) -> dict:
    yaw = max(-85, min(85, yaw_deg))
    pitch = max(-40, min(40, pitch_deg))
    return {"head": q("z", yaw * 0.5) @ q("x", pitch * 0.55),
            "neck": q("z", yaw * 0.3) @ q("x", pitch * 0.3),
            "chest": q("z", yaw * 0.2) @ q("x", pitch * 0.15)}


# ------------------------------------------------------------------ gestos
def gesture(c: Ctx) -> dict:
    name = (c.params or {}).get("name", "wave")
    t, d = c.t, c.dur
    w = window(t, 0, 0.35) * (1 - window(t, d - 0.35, d))
    base = idle(c)
    if name == "wave":
        osc = math.sin(TAU * 2.2 * t)
        base["right_upper_arm"] = slerp_q(base["right_upper_arm"], q("x", -15) @ q("y", 15), w)
        base["right_lower_arm"] = slerp_q(base["right_lower_arm"], q("y", 80 + 22 * osc), w)
        base["head"] = q("y", -6 * w) @ base["head"]
    elif name == "point":
        base["right_upper_arm"] = slerp_q(base["right_upper_arm"], arm("right", ARM_DOWN, fwd=88), w)
        base["right_lower_arm"] = slerp_q(base["right_lower_arm"], elbow("right", 4), w)
        base["chest"] = q("z", -8 * w) @ base["chest"]
    elif name == "nod":
        base["head"] = q("x", 14 * w * max(0.0, math.sin(TAU * 1.6 * t))) @ base["head"]
    elif name == "shrug":
        for s in ("left", "right"):
            base[f"{s}_shoulder"] = q("y", -sgn(s) * 12 * w)
            base[f"{s}_upper_arm"] = slerp_q(base[f"{s}_upper_arm"], arm(s, 55, fwd=15), w)
            base[f"{s}_lower_arm"] = slerp_q(base[f"{s}_lower_arm"], elbow(s, 75), w)
        base["head"] = q("y", 8 * w) @ base["head"]
    elif name == "bow":
        base["spine"] = q("x", 22 * w) @ base["spine"]
        base["chest"] = q("x", 12 * w) @ base["chest"]
        base["head"] = q("x", 10 * w) @ base["head"]
    return base


# ------------------------------------------------------------------ combate
def guard(c: Ctx, w: float = 1.0) -> dict:
    out = idle(c)
    for s in ("left", "right"):
        out[f"{s}_upper_arm"] = slerp_q(out[f"{s}_upper_arm"], arm(s, 62, fwd=28), w)
        out[f"{s}_lower_arm"] = slerp_q(out[f"{s}_lower_arm"], elbow(s, 75), w)
    out["spine"] = q("x", 6 * w) @ out["spine"]
    return out


def attack(c: Ctx) -> dict:
    """Golpe horizontal com a mão direita: antecipação, golpe, continuação e recuperação."""
    t = c.t
    a = window(t, 0.0, 0.30)  # antecipação
    s = window(t, 0.30, 0.45)  # golpe (rápido)
    f = window(t, 0.45, 0.70)  # continuação
    r = window(t, 0.80, 1.40)  # recuperação
    twist = -32 * a + 75 * s + 12 * f
    twist *= 1 - r
    out = guard(c, 1 - s * (1 - r))
    out["chest"] = q("z", twist * 0.6) @ q("x", 6 * s * (1 - r))
    out["spine"] = q("z", twist * 0.4) @ q("x", 8 * a * (1 - r))
    out["hips"] = q("z", twist * 0.25)
    out["head"] = q("z", -twist * 0.45)
    swing_a = arm("right", 40, fwd=20, back_sweep=55)  # braço aberto para trás
    swing_s = arm("right", 30, fwd=95, back_sweep=-35)  # cruzou na frente
    rq = slerp_q(swing_a, swing_s, s)
    out["right_upper_arm"] = slerp_q(slerp_q(out["right_upper_arm"], rq, max(a, s)), guard(c)["right_upper_arm"], r)
    out["right_lower_arm"] = slerp_q(elbow("right", 70 * a + 5 * s), guard(c)["right_lower_arm"], r)
    out["left_upper_arm"] = slerp_q(arm("left", 55, fwd=35 * a - 20 * s), guard(c)["left_upper_arm"], r)
    return out


def dodge(c: Ctx) -> dict:
    d = (c.params or {}).get("direction", "left")
    sd = 1 if d == "left" else -1
    t = c.t
    lean = window(t, 0.0, 0.12) * (1 - window(t, 0.45, 0.8))
    out = idle(c)
    out["spine"] = q("y", sd * 14 * lean) @ q("x", 10 * lean)
    out["chest"] = q("y", sd * 8 * lean)
    out["head"] = q("y", -sd * 10 * lean)
    for s in ("left", "right"):
        out[f"{s}_upper_arm"] = slerp_q(out[f"{s}_upper_arm"], arm(s, 45, fwd=20), lean)
        out[f"{s}_lower_arm"] = slerp_q(out[f"{s}_lower_arm"], elbow(s, 60), lean)
    return out


def hit(c: Ctx) -> dict:
    """Reação a golpe frontal: tranco para trás, cabeça chicoteia, braços abrem, recupera."""
    t = c.t
    imp = math.exp(-t * 7) * (1 - math.exp(-t * 60))
    rec = window(t, 0.45, 1.1)
    out = guard(c, rec)
    out["spine"] = q("x", -24 * imp) @ out["spine"]
    out["chest"] = q("x", -14 * imp) @ q("z", 8 * imp) @ out["chest"]
    out["head"] = q("x", -26 * imp + 10 * math.exp(-t * 4) * math.sin(t * 12)) @ out["head"]
    for s in ("left", "right"):
        out[f"{s}_upper_arm"] = slerp_q(out[f"{s}_upper_arm"], arm(s, 35, fwd=40), imp)
        out[f"{s}_lower_arm"] = slerp_q(out[f"{s}_lower_arm"], elbow(s, 40), imp)
    return out


# ------------------------------------------------------------------ salto, sentar, pegar
def jump(c: Ctx) -> dict:
    p = c.params or {}
    t_take, t_land = p["t_takeoff"], p["t_land"]
    t = c.t
    # janelas com no mínimo ~0,2 s: braços rápidos, mas sem "teleporte" entre poses
    crouch = window(t, 0, t_take) * (1 - window(t, t_take - 0.05, t_take + 0.15))
    air = window(t, t_take - 0.05, t_take + 0.18) * (1 - window(t, t_land - 0.15, t_land + 0.05))
    land = window(t, t_land - 0.1, t_land + 0.1) * (1 - window(t, t_land + 0.15, t_land + 0.55))
    out = idle(c)
    out["spine"] = q("x", 18 * crouch + 14 * land - 4 * air)
    out["chest"] = q("x", 6 * crouch + 6 * land)
    out["head"] = q("x", -10 * crouch - 8 * land + 4 * air)
    for s in ("left", "right"):
        fwd_ang = -35 * crouch + 70 * air + 20 * land
        out[f"{s}_upper_arm"] = arm(s, ARM_DOWN - 25 * air - 10 * land, fwd=fwd_ang)
        out[f"{s}_lower_arm"] = elbow(s, 20 + 25 * air + 15 * land)
    return out


def sit(c: Ctx, standing_up: bool = False) -> dict:
    t, d = c.t, c.dur
    u = smooth(t / d)
    k = 1 - u if standing_up else u
    lean = math.sin(math.pi * u) * 28  # inclina para frente no meio do movimento (contrapeso)
    out = idle(c)
    out["spine"] = q("x", lean + 4 * k) @ out["spine"]
    out["chest"] = q("x", lean * 0.3) @ out["chest"]
    out["head"] = q("x", -lean * 0.4) @ out["head"]
    for s in ("left", "right"):
        out[f"{s}_upper_arm"] = slerp_q(out[f"{s}_upper_arm"], arm(s, 70, fwd=30), k)
        out[f"{s}_lower_arm"] = slerp_q(out[f"{s}_lower_arm"], elbow(s, 40), k)
    return out


def seated(c: Ctx) -> dict:
    out = idle(c)
    out["spine"] = q("x", 4) @ out["spine"]
    for s in ("left", "right"):
        out[f"{s}_upper_arm"] = arm(s, 70, fwd=30)
        out[f"{s}_lower_arm"] = elbow(s, 40)
    return out


def reach_down(c: Ctx) -> dict:
    """Agachar e alcançar (pegar/soltar): a mão direita vai por IK; aqui tronco, cabeça e braço livre."""
    t, d = c.t, c.dur
    k = math.sin(math.pi * smooth(t / d))
    out = idle(c)
    out["spine"] = q("x", 38 * k) @ out["spine"]
    out["chest"] = q("x", 14 * k) @ out["chest"]
    out["head"] = q("x", 14 * k) @ out["head"]
    out["left_upper_arm"] = slerp_q(out["left_upper_arm"], arm("left", 50, fwd=25), k)
    out["left_lower_arm"] = slerp_q(out["left_lower_arm"], elbow("left", 35), k)
    out["right_upper_arm"] = slerp_q(out["right_upper_arm"], arm("right", ARM_DOWN, fwd=45), k)
    return out


def cast(c: Ctx) -> dict:
    """Mantido do teste técnico da Fase 1 (conjurar)."""
    k = smooth(c.t / max(c.dur * 0.35, 0.01))
    out = idle(c)
    out["right_upper_arm"] = q("x", -95 * k) @ q("y", -ARM_DOWN)
    out["right_lower_arm"] = q("z", 5 * (1 - k))
    out["left_upper_arm"] = q("x", 15 * k) @ q("y", ARM_DOWN - 10 * k)
    out["spine"] = q("z", 10 * k) @ q("x", -4 * k)
    out["head"] = q("x", -6 * k)
    return out


def slerp_q(a: Quaternion, b: Quaternion, w: float) -> Quaternion:
    w = max(0.0, min(1.0, w))
    if a.dot(b) < 0:
        b = -b
    return a.slerp(b, w)
