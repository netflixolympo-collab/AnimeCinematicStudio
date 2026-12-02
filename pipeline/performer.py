"""Ator procedural (Fase 3): ações do YAML -> linha do tempo -> IK + keyframes.

Ordem do trabalho:
  1. mede o esqueleto (RigDims) e monta o rig de IK (pernas com alvo + polo; braços com alvo e influência animada);
  2. passa 1: trajetória da raiz por ação (andar, correr, girar, saltar, esquivar, recuar, sentar...);
  3. passa 2: eventos de passo (pés presos ao chão), abaixamento do quadril, camadas de tronco/braços;
  4. grava keyframes (em 2s se o estilo pedir) e "assa" objetos carregados na mão.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import clips
from . import locomotion as lm
from .locomotion import RigDims, Swing, Timeline, ease, rot2, wrap
from .rig import VrmCharacter
from .schema import CharacterAction, CharacterInShot, Prop, Shot

SIDES = ("left", "right")


@dataclass
class Overlay:
    f0: int
    f1: int
    fn: object
    blend_in: int = 5
    blend_out: int = 6
    params: dict = field(default_factory=dict)

    def weight(self, f: int) -> float:
        if f < self.f0 or f > self.f1 + self.blend_out:
            return 0.0
        w_in = ease((f - self.f0 + 1) / max(1, self.blend_in))
        w_out = 1.0 - ease((f - self.f1) / max(1, self.blend_out)) if f > self.f1 else 1.0
        return min(w_in, w_out)


@dataclass
class HandIK:
    side: str
    f0: int
    f_full: int
    f_hold_end: int
    f1: int
    target: Vector


@dataclass
class Attach:
    prop: str
    side: str
    f_grab: int
    f_release: int | None = None
    canonical: bool = False  # True = encaixe padrão na mão (lâmina); False = mantém a posição relativa do momento da pega


@dataclass
class Performance:
    timeline: Timeline
    dims: RigDims
    attach: list[Attach]
    planted: dict[str, list[tuple[int, int]]]  # intervalos em que cada pé deve estar parado
    secondary: dict = field(default_factory=dict)  # estatísticas da física secundária
    impact_frames: set = field(default_factory=set)  # quadros de impacto intencionais (golpe/tranco): sem filtro
    warnings: list = field(default_factory=list)
    knee_check: dict = field(default_factory=dict)  # verificação do joelho após a calibração (m)
    pole_angle: dict = field(default_factory=dict)


# ------------------------------------------------------------------ medidas e rig
def measure(c: VrmCharacter) -> RigDims:
    b = c.armature.data.bones
    th, sh, ft = b[c.bones["left_upper_leg"]], b[c.bones["left_lower_leg"]], b[c.bones["left_foot"]]
    toe_tail = b[c.bones["left_toes"]].tail_local if "left_toes" in c.bones else ft.tail_local
    ball = b[c.bones["left_toes"]].head_local if "left_toes" in c.bones else ft.tail_local
    lat = abs(th.head_local.x)
    ua, hd = b[c.bones["right_upper_arm"]], b[c.bones["right_hand"]]
    leg = (th.head_local - sh.head_local).length + (sh.head_local - sh.tail_local).length
    from .compat import REFERENCE_LEG

    return RigDims(hip_lateral=lat, hip_height=th.head_local.z, hips_bone_height=b[c.bones["hips"]].head_local.z,
                   leg_length=(th.head_local - sh.head_local).length + (sh.head_local - sh.tail_local).length,
                   ankle_height=ft.head_local.z, toe_forward=abs(toe_tail.y - ft.head_local.y) * 0.9,
                   heel_back=0.045, stance_width=lat * 1.08,
                   ball_forward=abs(ball.y - ft.head_local.y), ball_height=max(0.0, ball.z),
                   scale=leg / REFERENCE_LEG, head_height=b[c.bones["head"]].head_local.z,
                   # ombro -> punho (não soma ossos: alguns modelos têm osso extra de torção no antebraço)
                   arm_length=(ua.head_local - hd.head_local).length,
                   shoulder_lateral=abs(ua.head_local.x))


def _empty(scene, name: str, kind: str = "SPHERE", size: float = 0.04):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type, o.empty_display_size = kind, size
    o.hide_render = True
    o.rotation_mode = "QUATERNION"
    scene.collection.objects.link(o)
    return o


class Rig:
    def __init__(self, scene, c: VrmCharacter, dims: RigDims):
        self.c, self.scene, self.dims = c, scene, dims
        self.foot, self.pole, self.hand, self.hand_con = {}, {}, {}, {}
        for side in SIDES:
            ft = _empty(scene, f"IK_{c.id}_{side}_foot", "ARROWS", 0.08)
            pl = _empty(scene, f"IK_{c.id}_{side}_knee", "CONE", 0.05)
            hd = _empty(scene, f"IK_{c.id}_{side}_hand", "SPHERE", 0.04)
            shin = c.pbone(f"{side}_lower_leg")
            con = shin.constraints.new("IK")
            con.name = "IK_leg"
            con.target, con.pole_target, con.chain_count, con.use_stretch = ft, pl, 2, False
            foot = c.pbone(f"{side}_foot")
            cr = foot.constraints.new("COPY_ROTATION")
            cr.name = "foot_orient"
            cr.target, cr.target_space, cr.owner_space = ft, "WORLD", "WORLD"
            fa = c.pbone(f"{side}_lower_arm")
            hc = fa.constraints.new("IK")
            hc.name = "IK_hand"
            hc.target, hc.chain_count, hc.use_stretch, hc.influence = hd, 2, False, 0.0
            self.foot[side], self.pole[side], self.hand[side], self.hand_con[side] = ft, pl, hd, hc
        self.foot_rest = {s: c.pbone(f"{s}_foot").bone.matrix_local.to_quaternion() for s in SIDES}
        self._calibrate_poles()

    def place_foot(self, side: str, ankle: Vector, yaw: float, pitch: float):
        e = self.foot[side]
        e.location = ankle
        e.rotation_quaternion = Quaternion((0, 0, 1), yaw) @ Quaternion((1, 0, 0), math.radians(pitch)) @ self.foot_rest[side]

    def place_pole(self, side: str, root: Vector, yaw: float, dz: float):
        lat = self.dims.hip_lateral * (1 if side == "left" else -1)
        p = root + rot2(yaw, Vector((lat * 1.1, -0.8)))
        self.pole[side].location = Vector((p.x, p.y, self.dims.hip_height * 0.6 + dz))

    def _calibrate_poles(self):
        """Ângulo de polo por VARREDURA CONTÍNUA (15° e depois 1°): o joelho deve apontar para a frente (-Y) e
        ficar no plano da perna. Depois verifica; se falhar, o modelo é recusado (não segue com joelho torto)."""
        arm, d = self.c.armature, self.dims
        root = Vector((arm.location.x, arm.location.y))
        lift = 0.25 * d.leg_length  # dobra o joelho o suficiente para a direção ficar bem definida
        for side in SIDES:
            lat = d.hip_lateral * (1 if side == "left" else -1)
            self.place_foot(side, Vector((lat, 0.0, d.ankle_height + lift)), 0.0, 0.0)
            self.place_pole(side, root, 0.0, 0.0)
        self.pole_angle, self.knee_check = {}, {}
        for side in SIDES:
            con = self.c.pbone(f"{side}_lower_leg").constraints["IK_leg"]

            def score(ang_deg: float, con=con, side=side) -> float:
                con.pole_angle = math.radians(ang_deg)
                bpy.context.view_layer.update()
                f_, lat_ = self._knee_offsets(side)
                return f_ - 2.0 * abs(lat_)

            best = max(range(-180, 180, 15), key=score)
            best = max((best + k for k in range(-15, 16)), key=score)
            score(best)
            fwd_, lat_ = self._knee_offsets(side)
            self.pole_angle[side] = ((best + 180) % 360) - 180
            self.knee_check[side] = {"forward_m": round(fwd_, 4), "lateral_m": round(lat_, 4)}
            if fwd_ < 0.08 * d.leg_length or abs(lat_) > 0.03 * d.leg_length:
                from .compat import CompatReport, IncompatibleModel

                rep = CompatReport(model=self.c.id)
                rep.add("ERRO", "JOELHO_NAO_CALIBRA",
                        f"perna {side}: melhor polo {best}° deixa o joelho {fwd_:.3f} m à frente e {lat_:.3f} m "
                        "fora do plano. Verifique a orientação dos ossos da perna no modelo.")
                raise IncompatibleModel(rep)

    def _knee_offsets(self, side: str) -> tuple[float, float]:
        """(quanto o joelho está à frente da linha quadril-tornozelo, desvio lateral do plano da perna) em m."""
        arm = self.c.armature
        hip = arm.matrix_world @ self.c.pbone(f"{side}_upper_leg").head
        knee = arm.matrix_world @ self.c.pbone(f"{side}_lower_leg").head
        ankle = arm.matrix_world @ self.c.pbone(f"{side}_lower_leg").tail
        mid = (hip + ankle) / 2
        return -(knee.y - mid.y), (knee.x - hip.x)


# ------------------------------------------------------------------ ator
class Performer:
    def __init__(self, scene, c: VrmCharacter, ch: CharacterInShot, shot: Shot, fps: int, on_twos: bool,
                 props: dict[str, bpy.types.Object], prop_specs: dict[str, Prop]):
        self.scene, self.c, self.ch, self.shot, self.fps, self.on_twos = scene, c, ch, shot, fps, on_twos
        self.props, self.prop_specs = props, prop_specs
        self.n = shot.frames
        self.dims = measure(c)
        self.rig = Rig(scene, c, self.dims)
        self.tl = Timeline.new(self.n, fps, Vector(ch.position), math.radians(ch.facing_deg))
        self.overlays: list[Overlay] = []
        self.looks: list[tuple[int, int, CharacterAction]] = []
        self.hand_ik: list[HandIK] = []
        self.attach: list[Attach] = []
        self.seated = [False] * (self.n + 2)
        self.base_dip = [0.0] * (self.n + 2)
        self.seed = abs(hash(ch.id)) % 97
        self.impact: set[int] = set()
        self.warnings: list[str] = []
        for p in shot.props:
            if p.held_by == ch.id:
                self.attach.append(Attach(p.id, p.hand, 1, None, canonical=True))

    # ---------------- utilidades de tempo
    def fr(self, seconds: float) -> int:
        return max(1, int(round(seconds * self.fps)))

    def _ranges(self):
        acts = sorted(self.ch.actions, key=lambda a: a.start)
        out = []
        for i, a in enumerate(acts):
            nxt = acts[i + 1].start - 1 if i + 1 < len(acts) else self.n
            out.append((a, a.start, min(a.end or nxt, self.n)))
        return out

    # ---------------- passa 1 + 2
    def plan(self):
        ranges = self._ranges()
        idx = 0
        while idx < len(ranges):
            a, s, e = ranges[idx]
            if a.type in ("walk", "run"):  # junta andar/correr consecutivos numa cadeia contínua
                chain = [(a, s, e)]
                while idx + 1 < len(ranges) and ranges[idx + 1][0].type in ("walk", "run") \
                        and ranges[idx + 1][1] <= chain[-1][2] + 2:
                    idx += 1
                    chain.append(ranges[idx])
                nxt_start = ranges[idx + 1][1] if idx + 1 < len(ranges) else None
                self._locomote_chain(chain, nxt_start)
            else:
                nxt_start = ranges[idx + 1][1] if idx + 1 < len(ranges) else None
                getattr(self, f"_a_{a.type}")(a, s, e, nxt_start)
            idx += 1
        self._finish_dips()

    def _settle_if_idle(self, f: int, nxt_start):
        if nxt_start is None or nxt_start - f > 10:
            lm.settle(self.tl, self.dims, f)

    def _a_idle(self, a, s, e, nxt):
        self.overlays.append(Overlay(s, e, clips.idle))

    def _a_cast(self, a, s, e, nxt):
        self.overlays.append(Overlay(s, e, clips.cast, blend_in=6))

    def _a_gesture(self, a, s, e, nxt):
        self.overlays.append(Overlay(s, e, clips.gesture, blend_in=6, blend_out=6, params={"name": a.name}))

    def _a_look(self, a, s, e, nxt):
        self.looks.append((s, e, a))

    def _locomote_chain(self, chain, nxt):
        segs = []
        for a, s, e in chain:
            # velocidade padrão escala com a raiz da perna (semelhança dinâmica: um gigante anda mais rápido)
            speed = a.speed or (1.2 if a.type == "walk" else 3.6) * math.sqrt(self.dims.scale)
            segs.append((s, e, speed, [Vector(p) for p in a.path] if a.path else None))
        s0, e1 = chain[0][1], chain[-1][2]
        lm.plan_locomotion(self.tl, segs)
        lm.gait_steps(self.tl, self.dims, s0, e1, "move", max(x[2] for x in segs))
        stop = max([f for f in range(s0, e1 + 1) if self.tl.gait[f]] or [s0])
        self.overlays.append(Overlay(s0, stop + 4, clips.locomotion, blend_in=6, blend_out=8))
        self._settle_if_idle(stop + 1, nxt)

    def _a_turn(self, a, s, e, nxt):
        yaw_to = math.radians(a.to_yaw_deg if a.to_yaw_deg is not None else 180.0)
        lm.plan_turn(self.tl, s, e, yaw_to)
        lm.gait_steps(self.tl, self.dims, s, e, "turn", 0.6)
        self.overlays.append(Overlay(s, e, clips.turn_in_place, blend_in=4, blend_out=6))
        self._settle_if_idle(e + 1, nxt)

    def _a_jump(self, a, s, e, nxt):
        tl, d = self.tl, self.dims
        h = a.height
        t_take = 0.30
        t_flight = 2 * math.sqrt(2 * h / lm.G)
        t_land = t_take + t_flight
        f_take, f_land = s + self.fr(t_take), s + self.fr(t_land)
        f_end = min(self.n, s + self.fr(t_land + 0.6))
        lm.plan_shift(tl, f_take, f_land, Vector((0.0, -a.distance)), curve=lambda u: u)
        for f in range(f_take, f_land + 1):
            u = (f - f_take) / max(1, f_land - f_take)
            tl.air[f] = 4 * h * u * (1 - u)
        for f in range(s, f_end + 1):
            t = (f - s) / self.fps
            crouch = clips.window(t, 0, t_take) * (1 - clips.window(t, t_take, t_take + 0.07))
            absorb = clips.window(t, t_land, t_land + 0.07) * (1 - clips.window(t, t_land + 0.12, t_land + 0.55))
            tl.dip[f] += (-0.17 * crouch - 0.22 * absorb) * d.scale
        for side in SIDES:
            tl.add_swing(side, Swing(f_take, f_land, tl.stance(f_land, side, d), tl.yaw[f_land], arc=0.0, mode="air",
                                     toe_off=28, heel_strike=0))
        self.overlays.append(Overlay(s, f_end, clips.jump, blend_in=3, blend_out=6,
                                     params={"t_takeoff": t_take, "t_land": t_land}))
        self._settle_if_idle(f_end, nxt)

    def _a_dodge(self, a, s, e, nxt):
        """Esquiva: o pé da direção sai primeiro, o corpo vai junto, o outro pé sai logo depois para não
        abrir as pernas além do alcance (senão o quadril teria de quase sentar no chão)."""
        tl, d = self.tl, self.dims
        vec = {"left": Vector((0.80, 0.0)), "right": Vector((-0.80, 0.0)), "back": Vector((0.0, 0.75)),
               "forward": Vector((0.0, -0.75))}[a.direction] * d.scale
        f_m0, f_m1, f_end = s + self.fr(0.06), s + self.fr(0.40), min(self.n, s + self.fr(0.85))
        lm.plan_shift(tl, f_m0, f_m1, vec, curve=lambda u: ease(u) * 0.6 + (1 - (1 - u) ** 2) * 0.4)
        lead = "left" if a.direction in ("left", "back") else "right"
        trail = "right" if lead == "left" else "left"
        mid = s + self.fr(0.22)
        tl.add_swing(lead, Swing(s + 1, mid, tl.stance(mid, lead, d) + lm.rot2(tl.yaw[mid], vec * 0.25),
                                 tl.yaw[mid], arc=0.07 * d.scale, toe_off=18, heel_strike=4))
        tl.add_swing(trail, Swing(s + self.fr(0.12), s + self.fr(0.42), tl.stance(f_m1, trail, d), tl.yaw[f_m1],
                                  arc=0.06 * d.scale, toe_off=18, heel_strike=4))
        for f in range(s, f_end + 1):
            t = (f - s) / self.fps
            tl.dip[f] += -0.12 * d.scale * math.sin(math.pi * min(1.0, t / 0.65))
        self.overlays.append(Overlay(s, f_end, clips.dodge, blend_in=2, blend_out=6, params={"direction": a.direction}))
        self._settle_if_idle(f_end, nxt)

    def _a_attack(self, a, s, e, nxt):
        tl, d = self.tl, self.dims
        dist = a.distance or 0.35 * d.scale
        f_l0, f_l1, f_end = s + self.fr(0.22), s + self.fr(0.45), min(self.n, s + self.fr(1.45))
        lm.plan_shift(tl, f_l0, f_l1, Vector((0.0, -dist)))
        front = lm.rot2(tl.yaw[f_l1], Vector((0.0, -0.22 * d.scale)))
        tl.add_swing("right", Swing(s + self.fr(0.18), s + self.fr(0.40), tl.stance(f_l1, "right", d) + front,
                                    tl.yaw[f_l1], arc=0.07 * d.scale, toe_off=16, heel_strike=10))
        for f in range(s, f_end + 1):
            t = (f - s) / self.fps
            tl.dip[f] += -0.11 * d.scale * clips.window(t, 0.2, 0.42) * (1 - clips.window(t, 0.8, 1.4))
        self.overlays.append(Overlay(s, f_end, clips.attack, blend_in=2, blend_out=6))
        self.impact.update(range(s + self.fr(0.28), s + self.fr(0.50) + 1))
        self._settle_if_idle(f_end, nxt)

    def _a_hit(self, a, s, e, nxt):
        tl, d = self.tl, self.dims
        back = {"forward": Vector((0.0, 0.42)), "back": Vector((0.0, -0.42)),
                "left": Vector((-0.42, 0.0)), "right": Vector((0.42, 0.0))}[a.direction] * d.scale
        f_m1, f_end = s + self.fr(0.45), min(self.n, s + self.fr(1.2))
        lm.plan_shift(tl, s, f_m1, back, curve=lambda u: 1 - (1 - u) ** 2.5)
        tl.add_swing("left", Swing(s + 1, s + self.fr(0.26), tl.stance(s + self.fr(0.3), "left", d), tl.yaw[s],
                                   arc=0.05 * d.scale, toe_off=8, heel_strike=4))
        tl.add_swing("right", Swing(s + self.fr(0.24), s + self.fr(0.5), tl.stance(f_m1, "right", d), tl.yaw[s],
                                    arc=0.05 * d.scale, toe_off=8, heel_strike=4))
        for f in range(s, f_end + 1):
            t = (f - s) / self.fps
            tl.dip[f] += -0.08 * d.scale * math.exp(-t * 4) * (1 - math.exp(-t * 30))
        self.overlays.append(Overlay(s, f_end, clips.hit, blend_in=1, blend_out=8))
        self.impact.update(range(s, s + self.fr(0.18) + 1))
        self._settle_if_idle(f_end, nxt)

    def _seat_top(self, seat_id: str) -> tuple[Vector, float]:
        p = self.prop_specs[seat_id]
        return Vector(p.position[:2]), p.position[2] + p.size[2] / 2

    def _a_sit(self, a, s, e, nxt):
        tl, d = self.tl, self.dims
        seat_xy, top = self._seat_top(a.seat)
        f1 = min(e, s + self.fr(1.2))
        target = seat_xy + lm.fwd(tl.yaw[s]) * 0.06
        delta_w = target - tl.root[s]
        local = lm.rot2(-tl.yaw[s], delta_w)
        lm.plan_shift(tl, s, f1, local)
        dz_seat = top + 0.10 * d.scale - d.hip_height
        for f in range(s, self.n + 1):
            u = ease((f - s) / max(1, f1 - s)) if f <= f1 else 1.0
            self.base_dip[f] = dz_seat * u
            if f > f1:
                self.seated[f] = True
        self.overlays.append(Overlay(s, f1, clips.sit, blend_in=4, blend_out=4))

    def _a_stand(self, a, s, e, nxt):
        tl, d = self.tl, self.dims
        f1 = min(e, s + self.fr(1.1))
        feet = [sw[-1].pos if sw else tl.stance(s, side, d) for side, sw in tl.swings.items()]
        mid = (feet[0] + feet[1]) / 2
        local = lm.rot2(-tl.yaw[s], mid - tl.root[s])
        lm.plan_shift(tl, s + self.fr(0.2), f1, local)
        start_dip = self.base_dip[s]
        for f in range(s, self.n + 1):
            u = ease((f - s - self.fr(0.2)) / max(1, f1 - s - self.fr(0.2))) if f <= f1 else 1.0
            self.base_dip[f] = start_dip * (1 - u)
            self.seated[f] = False
        self.overlays.append(Overlay(s, f1, clips.sit, blend_in=1, blend_out=6, params={"standing_up": True}))
        self._settle_if_idle(f1 + 1, nxt)

    def _reach(self, a, s, e, nxt, target: Vector, grab: bool):
        tl, d = self.tl, self.dims
        # aproxima: se o alvo está longe, dá dois passos curtos até ficar a ~0,45 m dele
        flat = Vector((target.x, target.y))
        to = flat - tl.root[s]
        f0 = s
        # ombro direito fica ~0,16 m à direita do centro: o alvo ideal está ~0,40 m à frente e um pouco à direita
        # ombro direito real do modelo; alcance confortável ~87% do braço (sem esticar 100%)
        shoulder = tl.root[s] + lm.rot2(tl.yaw[s], Vector((-d.shoulder_lateral, 0.0)))
        if (flat - shoulder).length > 0.87 * d.arm_length:
            yaw = math.atan2(to.x, -to.y)
            goal = flat - lm.fwd(yaw) * 0.73 * d.arm_length + lm.rot2(yaw, Vector((0.75 * d.shoulder_lateral, 0.0)))
            f_app = s + self.fr(0.7)
            lm.plan_turn(tl, s, s + self.fr(0.25), yaw)
            lm.plan_shift(tl, s, f_app, lm.rot2(-yaw, goal - tl.root[s]))
            tl.add_swing("right", Swing(s + 2, s + self.fr(0.4), tl.stance(f_app, "right", d), yaw, arc=0.06 * d.scale))
            tl.add_swing("left", Swing(s + self.fr(0.38), s + self.fr(0.68), tl.stance(f_app, "left", d), yaw, arc=0.06 * d.scale))
            f0 = f_app
        dur = 1.4
        f_end = min(self.n, f0 + self.fr(dur))
        if f_end > e + 1:
            self.warnings.append(f"{a.type} '{a.prop}' precisa até o quadro {f_end} (intervalo no YAML termina em {e}): "
                                 "a ação seguinte começa com esta ainda em andamento" +
                                 (" — houve aproximação com passos (alvo fora do alcance do braço)" if f0 > s else ""))
        f_contact = f0 + self.fr(0.62)
        for f in range(f0, f_end + 1):
            u = (f - f0) / max(1, f_end - f0)
            tl.dip[f] += -0.40 * d.scale * math.sin(math.pi * ease(u)) * (1 if target.z < 0.68 * d.hip_height else 0.4)
        self.overlays.append(Overlay(f0, f_end, clips.reach_down, blend_in=3, blend_out=5))
        self.hand_ik.append(HandIK("right", f0 + self.fr(0.15), f_contact - 2, f_contact + self.fr(0.12),
                                   f0 + self.fr(1.05), target.copy()))
        if grab:
            self.attach.append(Attach(a.prop, "right", f_contact))
        else:
            for at in self.attach:
                if at.prop == a.prop and at.f_release is None:
                    at.f_release = f_contact
        self._settle_if_idle(f_end, nxt)

    def _a_pick(self, a, s, e, nxt):
        obj = self.props[a.prop]
        spec = self.prop_specs[a.prop]
        top = Vector(obj.location) + Vector((0, 0, spec.size[2] * 0.35))
        self._reach(a, s, e, nxt, top, grab=True)

    def _a_place(self, a, s, e, nxt):
        spec = self.prop_specs[a.prop]
        # place_at = ponto onde a BASE do objeto apoia; a mão mira um pouco acima do centro
        p = Vector(a.place_at) + Vector((0, 0, spec.size[2] * 0.5 + spec.size[2] * 0.35))
        self._reach(a, s, e, nxt, p, grab=False)
        for at in self.attach:
            if at.prop == a.prop and at.f_release is not None and not hasattr(at, "rest"):
                at.rest = Vector(a.place_at) + Vector((0, 0, spec.size[2] * 0.5))

    def _finish_dips(self):
        tl = self.tl
        for f in range(1, self.n + 1):
            tl.dip[f] += self.base_dip[f]

    # ---------------- avaliação por frame
    def _ctx(self, f: int, f0: int, f1: int, params: dict | None = None) -> clips.Ctx:
        tl = self.tl
        sp = tl.speed[f]
        acc = (tl.speed[min(self.n, f + 1)] - tl.speed[max(1, f - 1)]) * self.fps / 2
        yr = wrap(tl.yaw[min(self.n, f + 1)] - tl.yaw[max(1, f - 1)]) * self.fps / 2
        return clips.Ctx(t=(f - f0) / self.fps, dur=max(1, f1 - f0) / self.fps, phase=tl.phase[f], speed=sp,
                         accel=acc, yaw_rate=yr, seed=self.seed, params=params)

    def upper_pose(self, f: int) -> dict:
        base_fn = clips.seated if self.seated[f] else clips.idle
        pose = base_fn(self._ctx(f, 1, self.n))
        for ov in self.overlays:
            w = ov.weight(f)
            if w <= 0:
                continue
            if ov.fn is clips.sit:
                op = clips.sit(self._ctx(f, ov.f0, ov.f1), standing_up=ov.params.get("standing_up", False))
            else:
                op = ov.fn(self._ctx(f, ov.f0, ov.f1, ov.params))
            for k, v in op.items():
                pose[k] = clips.slerp_q(pose.get(k, Quaternion()), v, w)
        yaw_l, pitch_l = self._look(f)
        if abs(yaw_l) + abs(pitch_l) > 0.1:
            for k, v in clips.look_offsets(yaw_l, pitch_l).items():
                pose[k] = v @ pose.get(k, Quaternion())
        return pose

    def _look_raw(self, f: int) -> tuple[float, float]:
        for s, e, a in self.looks:
            if s <= f <= e:
                if a.look_at is not None:
                    tl = self.tl
                    head = Vector((tl.root[f].x, tl.root[f].y, self.dims.head_height))
                    dv = Vector(a.look_at) - head
                    yaw = math.degrees(wrap(lm._yaw_towards(Vector((dv.x, dv.y))) - tl.yaw[f]))
                    pitch = -math.degrees(math.atan2(dv.z, Vector((dv.x, dv.y)).length))
                    return yaw, pitch
                return a.look_yaw_deg, a.look_pitch_deg
        return 0.0, 0.0

    def _look(self, f: int) -> tuple[float, float]:
        # suavização (olhar não "teleporta"): média exponencial recalculada desde o início
        if not hasattr(self, "_look_cache"):
            y = p = 0.0
            self._look_cache = [(0.0, 0.0)] * (self.n + 2)
            for k in range(1, self.n + 1):
                ty, tp = self._look_raw(k)
                y += (ty - y) * 0.16
                p += (tp - p) * 0.16
                self._look_cache[k] = (y, p)
        return self._look_cache[f]

    def hips_offset(self, f: int, feet: dict) -> Vector:
        tl, d = self.tl, self.dims
        k = min(1.0, tl.speed[f] / 1.3)
        phase = tl.phase[f]
        shift_x = -(0.022 if tl.speed[f] < 2 else 0.012) * d.scale * k * math.sin(2 * math.pi * phase)
        shift_x += 0.006 * d.scale * math.sin(f / self.fps * 2 * math.pi / 6.0 + self.seed * 0.7) * (1 - k)
        want = tl.dip[f] + tl.air[f]
        limit = 9.0
        for side in SIDES:
            ankle = feet[side][0]
            lat = d.hip_lateral * (1 if side == "left" else -1)
            hip_xy = tl.root[f] + rot2(tl.yaw[f], Vector((lat + shift_x, 0.0)))
            dxy = (Vector((ankle.x, ankle.y)) - hip_xy).length
            # folga do IK: em movimento a perna 100% reta é instável (singularidade); parada pode quase esticar
            reach = d.leg_length * (0.988 - 0.023 * min(1.0, tl.speed[f] / 1.0))
            if dxy < reach:
                limit = min(limit, ankle.z + math.sqrt(reach * reach - dxy * dxy) - d.hip_height)
        return Vector((shift_x, 0.0, min(want, limit)))

    # ---------------- keyframes
    def bake(self):
        tl, c, d, rig = self.tl, self.c, self.dims, self.rig
        arm = c.armature
        step = 2 if self.on_twos else 1
        frames = list(range(1, self.n + 1, step))
        if frames[-1] != self.n:
            frames.append(self.n)
        feet_all = {f: {s: lm.foot_state(tl, s, f, d, body_offset=Vector()) for s in SIDES} for f in range(1, self.n + 1)}
        hz_raw = {f: self.hips_offset(f, feet_all[f]) for f in range(1, self.n + 1)}
        # altura do quadril: envelope mínimo (nunca acima do alcance) seguido de média móvel => curva suave
        R = 4
        raw = {f: hz_raw[f].z for f in range(1, self.n + 1)}
        env = {f: min(raw[k] for k in range(max(1, f - R), min(self.n, f + R) + 1)) for f in raw}
        hz = {}
        for f in raw:
            win = [env[k] for k in range(max(1, f - R), min(self.n, f + R) + 1)]
            hz[f] = Vector((hz_raw[f].x, hz_raw[f].y, min(raw[f], sum(win) / len(win))))
        poses = self._smoothed_poses()
        for f in frames:
            arm.location = (tl.root[f].x, tl.root[f].y, 0.0)
            arm.rotation_mode = "XYZ"
            arm.rotation_euler = (0.0, 0.0, tl.yaw[f])
            arm.keyframe_insert("location", frame=f)
            arm.keyframe_insert("rotation_euler", frame=f)
            pose = poses[f]
            for name, qv in pose.items():
                c.set_rot(name, qv)
            c.set_offset("hips", hz[f])
            for side in SIDES:
                ankle, fyaw, pitch = feet_all[f][side]
                rig.place_foot(side, ankle, fyaw, pitch)
                rig.place_pole(side, tl.root[f], tl.yaw[f], hz[f].z)
                c.set_rot(f"{side}_toes", clips.q("x", -max(0.0, pitch)))
                c.set_rot(f"{side}_lower_leg", clips.q("x", 6))  # dica de dobra para o IK
                rig.foot[side].keyframe_insert("location", frame=f)
                rig.foot[side].keyframe_insert("rotation_quaternion", frame=f)
                rig.pole[side].keyframe_insert("location", frame=f)
                infl, tgt = self._hand_ik(side, f)
                rig.hand_con[side].influence = infl
                rig.hand_con[side].keyframe_insert("influence", frame=f)
                if tgt is not None:
                    rig.hand[side].location = tgt
                rig.hand[side].keyframe_insert("location", frame=f)
            for name in list(pose.keys()) + ["left_toes", "right_toes", "left_lower_leg", "right_lower_leg"]:
                pb = c.pbone(name)
                if pb is not None:
                    pb.keyframe_insert("rotation_quaternion", frame=f)
            c.pbone("hips").keyframe_insert("location", frame=f)
        if self.on_twos:
            from .camera import _fcurves

            for o in [arm, *rig.foot.values(), *rig.pole.values(), *rig.hand.values()]:
                for fc in _fcurves(o):
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"
        self._bake_attachments(frames)
        for w in self.warnings:
            print(f"[ator] {self.c.id}: AVISO: {w}")
        return Performance(tl, d, self.attach, self._planted_ranges(), impact_frames=set(self.impact),
                           warnings=list(self.warnings), knee_check=dict(self.rig.knee_check),
                           pole_angle=dict(self.rig.pole_angle))

    def _smoothed_poses(self) -> dict:
        """Filtro 1-2-3-2-1 nas rotações de tronco/braços: arredonda trocas bruscas entre camadas.
        Quadros de impacto (golpe/tranco) ficam sem filtro para manter o 'estalo' do anime."""
        raw = {f: self.upper_pose(f) for f in range(1, self.n + 1)}
        kernel = (1, 2, 3, 2, 1)
        out = {}
        for f in raw:
            if f in self.impact:
                out[f] = raw[f]
                continue
            pose = {}
            for name, q0 in raw[f].items():
                acc = [0.0, 0.0, 0.0, 0.0]
                wsum = 0.0
                for k, w in zip(range(f - 2, f + 3), kernel):
                    qk = raw.get(min(self.n, max(1, k)), raw[f]).get(name, q0)
                    if qk.dot(q0) < 0:
                        qk = -qk
                    for i in range(4):
                        acc[i] += w * qk[i]
                    wsum += w
                qs = Quaternion([a / wsum for a in acc])
                qs.normalize()
                pose[name] = qs
            out[f] = pose
        return out

    def _settle_prop(self, at: Attach, obj, f: int):
        """Objeto solto: cai (gravidade) e desliza até o ponto de apoio, voltando à orientação em pé."""
        if not hasattr(at, "_rel"):
            at._rel = (obj.location.copy(), obj.rotation_quaternion.copy(), f)
        p0, r0, f0 = at._rel
        rest = getattr(at, "rest", Vector((p0.x, p0.y, self.prop_specs[at.prop].size[2] / 2)))
        t = (f - f0) / self.fps
        drop = max(0.0, p0.z - rest.z)
        t_fall = math.sqrt(2 * drop / lm.G) if drop > 0 else 0.05
        u = min(1.0, t / max(0.05, t_fall))
        xy = Vector((p0.x, p0.y)).lerp(Vector((rest.x, rest.y)), ease(u))
        z = max(rest.z, p0.z - 0.5 * lm.G * t * t)
        obj.location = (xy.x, xy.y, z)
        obj.rotation_quaternion = r0.slerp(Quaternion(), ease(u))
        obj.keyframe_insert("location", frame=f)
        obj.keyframe_insert("rotation_quaternion", frame=f)

    def _hand_ik(self, side: str, f: int):
        for h in self.hand_ik:
            if h.side == side and h.f0 <= f <= h.f1:
                if f <= h.f_full:
                    w = ease((f - h.f0) / max(1, h.f_full - h.f0))
                elif f <= h.f_hold_end:
                    w = 1.0
                else:
                    w = 1 - ease((f - h.f_hold_end) / max(1, h.f1 - h.f_hold_end))
                return w, h.target
        return 0.0, None

    def _planted_ranges(self) -> dict:
        out = {}
        for side in SIDES:
            rs, last = [], 1
            for sw in self.tl.swings[side]:
                if sw.f_lift - 5 > last + 5:
                    rs.append((last + 5, sw.f_lift - 5))  # margem: calcanhar descendo/subindo
                last = sw.f_land
            if self.n - 1 > last + 5:
                rs.append((last + 5, self.n))
            out[side] = rs
        return out

    def _bake_attachments(self, frames: list[int]):
        if not self.attach:
            return
        arm, c = self.c.armature, self.c
        offsets: dict[int, Matrix] = {}
        for at in self.attach:  # antes da pega, o objeto fica parado onde estava
            if not at.canonical and at.f_grab > 1:
                o = self.props[at.prop]
                o.rotation_mode = "QUATERNION"
                for kf in (1, at.f_grab - 1):
                    o.keyframe_insert("location", frame=kf)
                    o.keyframe_insert("rotation_quaternion", frame=kf)
        for f in frames:
            self.scene.frame_set(f)
            for i, at in enumerate(self.attach):
                obj = self.props[at.prop]
                hand = arm.matrix_world @ c.pbone(f"{at.side}_hand").matrix
                if f < at.f_grab:
                    continue
                if at.f_release is not None and f > at.f_release:
                    self._settle_prop(at, obj, f)
                    continue
                if i not in offsets:
                    if at.canonical:
                        offsets[i] = Matrix.Translation((0.0, 0.06, 0.02)) @ Matrix.Rotation(math.radians(90), 4, "X")
                    else:
                        offsets[i] = hand.inverted() @ obj.matrix_world
                m = hand @ offsets[i]
                loc, rot, _ = m.decompose()
                obj.rotation_mode = "QUATERNION"
                obj.location, obj.rotation_quaternion = loc, rot
                obj.keyframe_insert("location", frame=f)
                obj.keyframe_insert("rotation_quaternion", frame=f)
        if self.on_twos:
            from .camera import _fcurves

            for at in self.attach:
                o = self.props[at.prop]
                if o.animation_data:
                    for fc in _fcurves(o):
                        for kp in fc.keyframe_points:
                            kp.interpolation = "CONSTANT"
        self.scene.frame_set(1)


def perform(scene, c: VrmCharacter, ch: CharacterInShot, shot: Shot, fps: int, on_twos: bool,
            props: dict, prop_specs: dict) -> Performance:
    p = Performer(scene, c, ch, shot, fps, on_twos, props, prop_specs)
    p.plan()
    return p.bake()
