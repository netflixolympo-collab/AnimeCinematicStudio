"""Planejamento de trajetória da raiz e dos passos (Fase 3).

Ideia central: os pés NÃO são animados por rotação. Planejamos ONDE cada pé pousa (eventos de passo) a partir
da trajetória da raiz; entre um passo e outro o pé fica PRESO no chão. As pernas são resolvidas por IK no Blender.
Isso elimina o deslizamento por construção, e o quadril abaixa automaticamente quando a perna não alcança.

Convenção: yaw=0 => personagem olha para -Y. Vetores locais do personagem: X = esquerda dele, -Y = frente.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from mathutils import Matrix, Vector

G = 9.81


def rot2(yaw: float, v: Vector) -> Vector:
    c, s = math.cos(yaw), math.sin(yaw)
    return Vector((c * v.x - s * v.y, s * v.x + c * v.y))


def fwd(yaw: float) -> Vector:
    return rot2(yaw, Vector((0.0, -1.0)))


def ease(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


@dataclass
class RigDims:
    """Medidas do esqueleto, lidas do modelo (portável entre personagens)."""
    hip_lateral: float  # distância lateral da articulação do quadril ao centro
    hip_height: float  # altura da articulação do quadril em repouso
    hips_bone_height: float
    leg_length: float  # coxa + canela
    ankle_height: float  # altura do tornozelo em repouso
    toe_forward: float  # do tornozelo até a ponta do pé (para frente)
    heel_back: float  # do tornozelo até o calcanhar (para trás)
    stance_width: float  # metade da distância entre os pés parados
    ball_forward: float = 0.14  # do tornozelo até a "bola do pé" (onde os dedos dobram)
    ball_height: float = 0.015
    scale: float = 1.0  # perna do modelo / perna de referência (0,731 m): distâncias do motor escalam com isto
    head_height: float = 1.33  # altura da cabeça em repouso (para mirar o olhar)
    arm_length: float = 0.55  # braço + antebraço
    shoulder_lateral: float = 0.16  # distância lateral do ombro (cabeça do braço) ao centro


@dataclass
class Swing:
    """Um passo: o pé sai do chão em f_lift e pousa em f_land na posição pos (tornozelo, pé plano)."""
    f_lift: int
    f_land: int
    pos: Vector  # 2D
    yaw: float
    arc: float = 0.10
    mode: str = "step"  # step | air (segue o corpo no ar)
    toe_off: float = 22.0  # graus de calcanhar levantado antes de sair
    heel_strike: float = 12.0


@dataclass
class Timeline:
    n: int
    fps: int
    root: list[Vector] = field(default_factory=list)  # 2D
    yaw: list[float] = field(default_factory=list)
    phase: list[float] = field(default_factory=list)  # ciclos de passada acumulados
    gait: list[str | None] = field(default_factory=list)  # walk | run | turn | None
    speed: list[float] = field(default_factory=list)  # m/s
    air: list[float] = field(default_factory=list)  # altura do salto (m) aplicada ao quadril
    dip: list[float] = field(default_factory=list)  # abaixamento do quadril pedido pelas ações (m, negativo)
    hips_shift: list[Vector] = field(default_factory=list)  # deslocamento do quadril no espaço do personagem (x lateral, y frente)
    swings: dict[str, list[Swing]] = field(default_factory=lambda: {"left": [], "right": []})

    @classmethod
    def new(cls, n: int, fps: int, pos: Vector, yaw: float) -> "Timeline":
        t = cls(n=n, fps=fps)
        t.root = [pos.copy() for _ in range(n + 2)]
        t.yaw = [yaw] * (n + 2)
        t.phase = [0.0] * (n + 2)
        t.gait = [None] * (n + 2)
        t.speed = [0.0] * (n + 2)
        t.air = [0.0] * (n + 2)
        t.dip = [0.0] * (n + 2)
        t.hips_shift = [Vector((0.0, 0.0)) for _ in range(n + 2)]
        return t

    def hold_from(self, f: int):
        """Propaga o estado da raiz do frame f até o fim (as ações seguintes sobrescrevem)."""
        for k in range(f + 1, self.n + 2):
            self.root[k] = self.root[f].copy()
            self.yaw[k] = self.yaw[f]
            self.phase[k] = self.phase[f]

    def stance(self, f: int, side: str, dims: RigDims) -> Vector:
        lat = dims.stance_width * (1 if side == "left" else -1)
        return self.root[f] + rot2(self.yaw[f], Vector((lat, 0.0)))

    def add_swing(self, side: str, s: Swing):
        lst = self.swings[side]
        if lst and s.f_lift <= lst[-1].f_land:
            dur = s.f_land - s.f_lift
            s.f_lift = lst[-1].f_land + 1
            s.f_land = max(s.f_land, s.f_lift + max(4, dur))
        lst.append(s)


# ---------------------------------------------------------------- raiz
def plan_locomotion(tl: Timeline, segments: list[tuple[int, int, float, list[Vector] | None]]):
    """Cadeia de trechos de locomoção (andar/correr encadeados): a velocidade passa de um trecho ao outro
    sem frear; só desacelera até parar no fim da cadeia (ou ao chegar no último ponto do caminho)."""
    fps = tl.fps
    f_start, f_end = segments[0][0], segments[-1][1]
    pos, yaw, v = tl.root[f_start].copy(), tl.yaw[f_start], 0.0
    cursor = f_start  # último frame já calculado (trechos encadeados não podem deixar buraco)
    for si, (_s0, s1, speed, path) in enumerate(segments):
        last = si == len(segments) - 1
        r = max(0.0, min(1.0, (speed - 1.6) / 1.2))
        a_max = speed / (0.45 + 0.35 * r)
        turn_rate = math.radians(200 - 60 * r) / fps
        wps = [Vector(p) for p in (path or [])]
        for f in range(cursor + 1, s1 + 1):
            if wps:
                to = wps[0] - pos
                if len(wps) > 1 and to.length < 0.35:
                    wps.pop(0)
                    to = wps[0] - pos
                remaining = sum(((wps[i + 1] - wps[i]).length for i in range(len(wps) - 1)), to.length)
                if to.length > 1e-4:
                    d = wrap(_yaw_towards(to) - yaw)
                    yaw += max(-turn_rate, min(turn_rate, d))
                if last:
                    stop_dist = v * v / (2 * a_max)
                    target_v = speed if remaining > stop_dist + 0.02 else math.sqrt(max(0.0, 2 * a_max * max(0.0, remaining - 0.01)))
                    if remaining < 0.015:
                        target_v = 0.0
                else:
                    target_v = speed
            else:
                frames_left = f_end - f
                target_v = speed if (not last or frames_left / fps > v / a_max) else max(0.0, v - a_max / fps)
            dv = a_max / fps
            v = min(target_v, v + dv) if target_v > v else max(target_v, v - dv * 1.4)
            step = fwd(yaw) * (v / fps)
            if wps and len(wps) == 1 and last and step.length > (wps[-1] - pos).length:
                step = wps[-1] - pos
            pos = pos + step
            tl.root[f], tl.yaw[f], tl.speed[f] = pos.copy(), yaw, v
            tl.gait[f] = "move" if v > 0.05 else None
        cursor = s1
        tl.hold_from(s1)


def _yaw_towards(d: Vector) -> float:
    # fwd(yaw) = (sin(yaw), -cos(yaw)) => yaw = atan2(dx, -dy)
    return math.atan2(d.x, -d.y)


def plan_turn(tl: Timeline, f0: int, f1: int, yaw_to: float):
    y0 = tl.yaw[f0]
    d = wrap(yaw_to - y0)
    for f in range(f0 + 1, f1 + 1):
        tl.yaw[f] = y0 + d * ease((f - f0) / max(1, f1 - f0))
        tl.gait[f] = "turn"
    tl.hold_from(f1)


def plan_shift(tl: Timeline, f0: int, f1: int, local_delta: Vector, curve=ease):
    """Desloca a raiz (esquiva, recuo, avanço) em coordenadas do personagem."""
    p0, yaw = tl.root[f0].copy(), tl.yaw[f0]
    d = rot2(yaw, local_delta)
    for f in range(f0 + 1, f1 + 1):
        tl.root[f] = p0 + d * curve((f - f0) / max(1, f1 - f0))
    tl.hold_from(f1)


# ---------------------------------------------------------------- passos
def gait_steps(tl: Timeline, dims: RigDims, f0: int, f1: int, kind: str, speed: float):
    """Passos ORIENTADOS A EVENTOS (como a marcha real):
    - um pé só sai do chão quando o ciclo pede (andar: depois do outro pousar; correr: pode haver voo);
    - duração e tamanho do passo dependem da velocidade NAQUELE momento (começar e parar com passos curtos);
    - o pé pousa à frente do corpo metade do quanto o corpo vai andar enquanto ele estiver apoiado;
    - continua dando passos até o corpo parar E os dois pés estarem sob ele.
    Também escreve a fase da passada (tl.phase), alinhada aos pousos reais, para o balanço dos braços.
    """
    fps = tl.fps
    leg = dims.leg_length

    def runf(v: float) -> float:  # 0 = andando, 1 = correndo (mistura contínua)
        return 0.0 if kind == "turn" else ease((v - 1.6) / 1.2)

    def lerp(a: float, b: float, t: float) -> float:
        return a + (b - a) * t

    def duty_of(v: float) -> float:
        return lerp(0.62, 0.30, runf(v))

    def stride(v: float) -> float:
        # comprimento de UM passo, proporcional à perna (Seed-san: perna 0,73 m -> ~0,50 m a 1,2 m/s).
        # Semelhança dinâmica: usa a velocidade EQUIVALENTE para o tamanho do corpo (v / raiz da escala),
        # então uma pessoa menor dá passos relativamente mais longos na mesma velocidade, como na vida real.
        if kind == "turn":
            return leg * 0.45
        ve = v / math.sqrt(max(dims.scale, 0.2))
        return lerp(leg * (0.30 + 0.32 * ve), leg * (0.55 + 0.30 * ve), runf(v))

    def period(v: float) -> float:
        if kind == "turn":
            return 0.95
        r = runf(v)
        lo, hi = lerp(0.62, 0.55, r), lerp(1.25, 0.9, r)
        return min(hi, max(lo, 2 * stride(v) / max(v, 0.05)))

    def lat(side: str) -> Vector:
        return Vector((dims.stance_width * (1 if side == "left" else -1), 0.0))

    def cur_plant(side: str, f: int) -> Vector:
        sw = [s for s in tl.swings[side] if s.f_land <= f]
        return sw[-1].pos if sw else tl.stance(min(f, f0), side, dims)

    moving = [f for f in range(f0, f1 + 1) if tl.gait[f]]
    if not moving:
        return
    t_lift = moving[0]
    # primeiro pé: o que estiver mais "atrasado" em relação à direção do movimento
    d0 = fwd(tl.yaw[min(f1, t_lift + 6)])
    behind = {s: -(cur_plant(s, t_lift) - tl.root[t_lift]).dot(d0) for s in ("left", "right")}
    side = max(behind, key=behind.get)
    landings: list[tuple[int, str]] = []
    guard = 0
    while t_lift < min(f1, tl.n - 3) and guard < 200:
        guard += 1
        look_ahead = min(tl.n, t_lift + int(0.3 * fps))
        v = max(tl.speed[t_lift], tl.speed[look_ahead])
        T = period(v)
        duty = duty_of(v)
        r = runf(v)
        arc = (0.06 if kind == "turn" else lerp(0.09, 0.15, r)) * dims.scale
        f_lift = t_lift
        f_land = min(tl.n, f_lift + max(4, int(round((1 - duty) * T * fps))))
        v_land = tl.speed[f_land]
        # quanto o corpo anda enquanto este pé estiver apoiado — calculado na velocidade do POUSO
        T_land = period(v_land)
        ahead = 0.5 * v_land * duty_of(v_land) * T_land if kind != "turn" else 0.0
        pos = tl.root[f_land] + fwd(tl.yaw[f_land]) * ahead + rot2(tl.yaw[f_land], lat(side))
        tl.add_swing(side, Swing(f_lift, f_land, pos, tl.yaw[f_land], arc=arc,
                                 toe_off=lerp(24, 26, r), heel_strike=lerp(15, 6, r)))
        landings.append((tl.swings[side][-1].f_land, side))
        other = "right" if side == "left" else "left"
        stopped = tl.gait[min(tl.n, f_land)] is None and tl.gait[min(tl.n, f_land + 2)] is None
        if stopped:
            o_err = (cur_plant(other, f_land) - tl.stance(f_land, other, dims)).length
            o_yaw = abs(wrap(tl.yaw[f_land] - _last_yaw(tl, other, f_land)))
            if o_err < 0.05 and o_yaw < 0.12:
                break
        nxt = f_land + int(round((T / 2 - (1 - duty) * T) * fps))
        t_lift = max(nxt, f_lift + 2)
        side = other
    # fase da passada alinhada aos pousos reais: pouso esquerdo = x.5, pouso direito = x.0 (monotônica)
    cur, keys = tl.phase[f0], []
    for f_l, sd in landings:
        frac = 0.5 if sd == "left" else 0.0
        cand = math.floor(cur) + frac
        while cand <= cur + 0.2:
            cand += 1.0
        keys.append((f_l, cand))
        cur = cand
    prev_f, prev_p = f0, tl.phase[f0]
    for f_k, p_k in keys:
        for f in range(prev_f, min(f_k, tl.n) + 1):
            tl.phase[f] = prev_p + (p_k - prev_p) * (f - prev_f) / max(1, f_k - prev_f)
        prev_f, prev_p = f_k, p_k
    for f in range(prev_f, tl.n + 1):
        tl.phase[f] = prev_p


def _last_yaw(tl: Timeline, side: str, f: int) -> float:
    sw = [s for s in tl.swings[side] if s.f_land <= f]
    return sw[-1].yaw if sw else tl.yaw[1]


def settle(tl: Timeline, dims: RigDims, f: int, frames_per_step: int = 8):
    """Depois de uma ação: se um pé ficou fora da base, dá um pequeno passo de ajuste (pé mais longe primeiro)."""
    if f >= tl.n:
        return
    need = []
    for side in ("left", "right"):
        last = tl.swings[side][-1] if tl.swings[side] else None
        cur = last.pos if last else tl.stance(1, side, dims)
        cur_yaw = last.yaw if last else tl.yaw[1]
        target = tl.stance(f, side, dims)
        err = (target - cur).length + abs(wrap(tl.yaw[f] - cur_yaw)) * 0.15
        if err > 0.045 * dims.scale:
            need.append((err, side, target))
    need.sort(reverse=True)
    start = max(f, max((s[-1].f_land for s in tl.swings.values() if s), default=0) + 1)
    for _err, side, target in need:
        if start + frames_per_step > tl.n:
            break
        tl.add_swing(side, Swing(start, start + frames_per_step, target, tl.yaw[f], arc=0.05 * dims.scale, toe_off=10, heel_strike=6))
        start += frames_per_step + 1


# ---------------------------------------------------------------- avaliação por frame
def foot_state(tl: Timeline, side: str, f: int, dims: RigDims, body_offset: Vector | None = None):
    """Retorna (tornozelo 3D, yaw, pitch_graus) do pé no frame f, a partir dos eventos de passo."""
    swings = tl.swings[side]
    prev_pos = tl.stance(1, side, dims)
    prev_yaw = tl.yaw[1]
    for s in swings:
        if f < s.f_lift:
            # parado: prepara o toe-off nos últimos frames antes de sair
            pre = 4
            pitch = s.toe_off * ease((f - (s.f_lift - pre)) / pre) if f >= s.f_lift - pre else 0.0
            return _planted(prev_pos, prev_yaw, pitch, dims), prev_yaw, pitch
        if f <= s.f_land:
            u = (f - s.f_lift) / max(1, s.f_land - s.f_lift)
            yaw = prev_yaw + wrap(s.yaw - prev_yaw) * ease(u)
            if s.mode == "air" and body_offset is not None:
                # no ar o pé acompanha o corpo; encolhe no meio do voo e estende para pousar
                p_body = tl.root[f] + rot2(tl.yaw[f], Vector((dims.stance_width * (1 if side == "left" else -1), 0.0)))
                tuck = 0.16 * math.sin(math.pi * u)
                z = dims.ankle_height + max(0.0, tl.air[f]) + tuck * 0.0
                xy = p_body
                if u > 0.75:  # mira o ponto de pouso
                    xy = p_body.lerp(s.pos, ease((u - 0.75) / 0.25))
                return Vector((xy.x, xy.y, z + tuck)), yaw, -6.0 * ease(u)
            a3 = _planted(prev_pos, prev_yaw, s.toe_off, dims)  # pose exata de saída (calcanhar já erguido)
            b3 = _planted(s.pos, s.yaw, -s.heel_strike, dims)  # pose exata de chegada (calcanhar primeiro)
            # perfil do passo: passos curtos (poucos quadros) ficam mais lineares para não concentrar o
            # movimento numa única pose (com animação em 2s isso viraria um "estalo")
            n_frames = max(1, s.f_land - s.f_lift)
            lin = 0.4 if n_frames >= 10 else 0.4 + 0.5 * (10 - n_frames) / 6
            e = min(1.0, lin) * u + (1 - min(1.0, lin)) * ease(u)
            xy = Vector((a3.x, a3.y)).lerp(Vector((b3.x, b3.y)), e)
            z = a3.z + (b3.z - a3.z) * e + s.arc * math.sin(math.pi * u) ** 0.8
            pitch = s.toe_off * (1 - ease(u * 1.6)) - s.heel_strike * ease((u - 0.55) / 0.45)
            return Vector((xy.x, xy.y, z)), yaw, pitch
        # pousou: calcanhar desce até o pé ficar plano
        post = 4
        prev_pos, prev_yaw = s.pos, s.yaw
        if f <= s.f_land + post:
            pitch = -s.heel_strike * (1 - ease((f - s.f_land) / post))
            nxt = swings[swings.index(s) + 1] if swings.index(s) + 1 < len(swings) else None
            if nxt is None or f < nxt.f_lift - 4:
                return _planted(prev_pos, prev_yaw, pitch, dims), prev_yaw, pitch
    return _planted(prev_pos, prev_yaw, 0.0, dims), prev_yaw, 0.0


def _planted(pos2: Vector, yaw: float, pitch: float, dims: RigDims) -> Vector:
    """Pé apoiado: gira em torno da PONTA (pitch>0, calcanhar levantado) ou do CALCANHAR (pitch<0),
    mantendo o ponto de apoio parado no chão (sem deslizar)."""
    ankle = Vector((pos2.x, pos2.y, dims.ankle_height))
    if abs(pitch) < 1e-3:
        return ankle
    f2 = fwd(yaw)
    f3 = Vector((f2.x, f2.y, 0.0))
    if pitch > 0:  # calcanhar sobe: gira na bola do pé
        pivot = ankle + f3 * dims.ball_forward - Vector((0, 0, dims.ankle_height - dims.ball_height))
    else:
        pivot = ankle - f3 * dims.heel_back - Vector((0, 0, dims.ankle_height))
    lateral = Vector((math.cos(yaw), math.sin(yaw), 0.0))  # eixo X do personagem
    r = Matrix.Rotation(math.radians(pitch), 3, lateral)
    return pivot + r @ (ankle - pivot)
