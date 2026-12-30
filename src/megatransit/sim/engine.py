"""Dynamic transport simulation for the MEGATRANSIT district (pure Python).

Why a second engine next to the geometry kernel: a station is a *process*, not
a shape.  This module runs a 0.5 s fixed-step micro-simulation of the forecourt
and the bus apron so the project can answer operational questions — how long a
pedestrian waits, whether a bus blocks the lane, how close a car gets to a dog.

Four interacting families, all parameterised from :mod:`megatransit.params`:

======  ======================================================================
族      行为模型
======  ======================================================================
行人/乘客 社会力（排斥）+ 路权判断：信号相位、让行间隙、机动车占用
车辆      IDM 跟驰（Treiber & Kesting），含公交停站驻留与停止线虚拟前车
动物     犬：随机游走 + 8 m 逃避半径；鸟：定高盘旋，不进入车行道
路       落客车道、公交专用道、自行车道、三处人行横道与停止线
======  ======================================================================

Everything is deterministic: a fixed seed reproduces every trajectory bit for
bit, the same way the geometry fingerprint reproduces every solid.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from ..params import ProjectParams

MM = 1000.0
#: 轨道/车道的冲突带（mm）
CAR_BAND = (71_000.0, 77_000.0)
BUS_BAND = (97_000.0, 103_000.0)
BIKE_BAND = (78_000.0, 82_000.0)

#: 人行横道位置（x, 横带）
CROSSINGS: tuple[tuple[str, float, tuple[float, float], bool], ...] = (
    ("X-E", 46_000.0, CAR_BAND, True),
    ("X-W", -46_000.0, CAR_BAND, False),
    ("X-BUS", 138_000.0, BUS_BAND, False),
)


@dataclass(slots=True)
class Lane:
    """A one-way straight lane; ``s`` grows from ``start`` to ``end``."""

    name: str
    kind: str
    axis: str
    fixed: float
    start: float
    end: float
    width: float
    speed: float
    stop_s: float | None = None
    crossing: str | None = None

    @property
    def length(self) -> float:
        return abs(self.end - self.start)

    def point(self, s: float) -> tuple[float, float]:
        sign = 1.0 if self.end >= self.start else -1.0
        along = self.start + sign * s
        return (along, self.fixed) if self.axis == "x" else (self.fixed, along)


@dataclass(slots=True)
class Vehicle:
    vid: int
    kind: str
    lane: Lane
    s: float
    v: float
    length: float
    desired: float
    spawn_t: float = 0.0
    dwell_left: float = 0.0
    distance: float = 0.0
    stopped_at: float = 0.0
    trips: int = 0


@dataclass(slots=True)
class Pedestrian:
    pid: int
    route: list[tuple[float, float]]
    idx: int
    x: float
    y: float
    speed: float
    wait: float = 0.0
    walked: float = 0.0
    waiting: bool = False
    done: bool = False


@dataclass(slots=True)
class Dog:
    aid: int
    x: float
    y: float
    vx: float
    vy: float
    fear: float = 0.0
    intrusion_s: float = 0.0


@dataclass(slots=True)
class Bird:
    aid: int
    cx: float
    cy: float
    radius: float
    z: float
    phase: float
    omega: float


@dataclass
class SimResult:
    payload: dict[str, object]
    tracks: list[dict[str, object]]


def _routes(p: ProjectParams) -> dict[str, list[tuple[float, float]]]:
    g = p.grid
    lane_y = g.width_mm / 2.0 + 14_000.0
    gate = (0.0, g.width_mm / 2.0 - 500.0)
    e_s = (46_000.0, lane_y - 4_000.0)
    e_n = (46_000.0, lane_y + 4_000.0)
    e_b = (46_000.0, 82_000.0)
    w_s = (-46_000.0, lane_y - 4_000.0)
    w_n = (-46_000.0, lane_y + 4_000.0)
    w_b = (-46_000.0, 82_000.0)
    shop_e = (60_000.0, 94_000.0)
    shop_w = (-60_000.0, 94_000.0)
    bus_w = (138_000.0, 96_000.0)
    bus_e = (138_000.0, 104_000.0)
    bus = (176_000.0, 106_000.0)
    bike_hub = (-170_000.0, 96_000.0)
    res = (0.0, p.tod.res_offset_mm)
    return {
        "gate_shop_e": [gate, e_s, e_n, e_b, shop_e],
        "gate_bus": [gate, e_s, e_n, e_b, shop_e, bus_w, bus_e, bus],
        "gate_bike": [gate, w_s, w_n, w_b, shop_w, bike_hub],
        "gate_res": [gate, e_s, e_n, e_b, res],
        "shop_bus": [shop_e, bus_w, bus_e, bus],
        "bus_gate": [bus, bus_e, bus_w, shop_e, e_b, e_n, e_s, gate],
        "bike_gate": [bike_hub, shop_w, w_b, w_n, w_s, gate],
        "res_gate": [res, e_b, e_n, e_s, gate],
    }


def _lanes(p: ProjectParams) -> list[Lane]:
    g, t, sim = p.grid, p.tod, p.sim
    lane_y = g.width_mm / 2.0 + 14_000.0
    half = g.length_mm / 2.0 - 12_000.0
    car = sim.desired_car_kmh / 3.6 * MM
    bus = sim.desired_bus_kmh / 3.6 * MM
    bike = sim.desired_bike_kmh / 3.6 * MM
    bus_x0 = t.bus_centre_x_mm - 39_000.0
    bus_x1 = t.bus_centre_x_mm + 39_000.0
    return [
        Lane("car_eb", "car", "x", lane_y - 1_000.0, -half, half, 3_500.0, car,
             stop_s=half + 40_000.0, crossing="X-E"),
        Lane("car_wb", "car", "x", lane_y + 1_000.0, half, -half, 3_500.0, car,
             stop_s=half + 40_000.0, crossing="X-W"),
        Lane("bus_eb", "bus", "x", t.bus_centre_y_mm - 1_000.0, bus_x0, bus_x1,
             3_500.0, bus),
        Lane("bus_wb", "bus", "x", t.bus_centre_y_mm + 1_000.0, bus_x1, bus_x0,
             3_500.0, bus, stop_s=80_000.0, crossing="X-BUS"),
        Lane("bike_eb", "bike", "x", t.bike_lane_offset_mm - 1_000.0,
             -210_000.0, 210_000.0, 2_000.0, bike),
        Lane("bike_wb", "bike", "x", t.bike_lane_offset_mm + 1_000.0,
             210_000.0, -210_000.0, 2_000.0, bike),
    ]


def _segment_crossing(p0: tuple[float, float],
                      p1: tuple[float, float]) -> tuple[str, float] | None:
    for name, x, band, _signal in CROSSINGS:
        if abs(p0[0] - x) > 3_500.0 and abs(p1[0] - x) > 3_500.0:
            continue
        low, high = min(p0[1], p1[1]), max(p0[1], p1[1])
        if low < band[1] and high > band[0]:
            return name, x
    return None


def _lane_stops(lane: Lane) -> list[tuple[float, str]]:
    """Every pedestrian crossing this lane meets, as ``(s, crossing)``."""
    band_centre = lane.fixed
    stops: list[tuple[float, str]] = []
    for name, x, band, _signal in CROSSINGS:
        if abs(band_centre - (band[0] + band[1]) / 2.0) > 3_500.0:
            continue
        sign = 1.0 if lane.end >= lane.start else -1.0
        s = (x - lane.start) * sign
        if 0.0 <= s <= lane.length:
            stops.append((s, name))
    return sorted(stops)


class Simulation:
    """Fixed-step micro-simulation of the forecourt, bus apron and cycle lane."""

    def __init__(self, params: ProjectParams | None = None) -> None:
        self.p = params or ProjectParams()
        self.rng = random.Random(self.p.sim.seed)
        self.lanes = _lanes(self.p)
        self.routes = _routes(self.p)
        self.lane_stops = {lane.name: _lane_stops(lane) for lane in self.lanes}
        self.vehicles: list[Vehicle] = []
        self.peds: list[Pedestrian] = []
        self.dogs: list[Dog] = []
        self.birds: list[Bird] = []
        self.t = 0.0
        self._vid = 0
        self._pid = 0
        self._aid = 0
        self._spawn_acc: dict[str, float] = {lane.name: 0.0 for lane in self.lanes}
        self.completed_vehicles: list[dict[str, float]] = []
        self.completed_peds: list[dict[str, float]] = []
        self.min_gap = float("inf")
        self.conflicts = 0
        self._conflict_ids: set[tuple[int, int]] = set()
        self.animal_intrusions = 0
        self.animal_collisions = 0
        self._dog_in_road: set[int] = set()
        self._dog_hit: set[tuple[int, int]] = set()
        self.max_density = 0.0
        self.series: list[dict[str, float]] = []
        self._init_agents()

    # -- setup -------------------------------------------------------------
    def _init_agents(self) -> None:
        sc = self.p.scene
        names = list(self.routes)
        for _ in range(sc.pedestrians + sc.passengers // 4):
            route = self.routes[names[self.rng.randrange(len(names))]]
            self._add_ped(route)
        for i in range(sc.dogs):
            self.dogs.append(Dog(i, -60_000.0 + i * 34_000.0,
                                 64_000.0 + (i % 2) * 9_000.0,
                                 self.rng.uniform(-1, 1) * 1_000.0,
                                 self.rng.uniform(-0.4, 0.4) * 1_000.0))
        for i in range(sc.birds):
            self.birds.append(Bird(
                i, -40_000.0 + i * 18_000.0, 80_000.0 + (i % 3) * 8_000.0,
                22_000.0 + (i % 4) * 4_000.0, sc.bird_z_mm + (i % 3) * 800.0,
                self.rng.uniform(0, 2 * math.pi), 0.10 + 0.02 * (i % 3)))

    def _add_ped(self, route: list[tuple[float, float]]) -> None:
        x, y = route[0]
        self.peds.append(Pedestrian(self._pid, route, 1, x, y,
                                    self.p.sim.pedestrian_speed_mps * MM
                                    * self.rng.uniform(0.86, 1.14)))
        self._pid += 1

    # -- queries -----------------------------------------------------------
    def _signal_walk(self) -> bool:
        return (self.t % self.p.sim.cycle_s) < self.p.sim.walk_s

    def _peds_in_band(self, band: tuple[float, float],
                      x_lo: float, x_hi: float) -> int:
        count = 0
        for ped in self.peds:
            if (x_lo <= ped.x <= x_hi and band[0] - 300.0 <= ped.y
                    <= band[1] + 300.0):
                count += 1
        return count

    def _vehicles_approaching(self, crossing: str,
                              window: float = 30_000.0) -> float | None:
        """Distance of the nearest moving vehicle to a crossing stop line."""
        best = None
        for lane in self.lanes:
            stops = [s for s, name in self.lane_stops[lane.name]
                     if name == crossing]
            if not stops:
                continue
            s_cross = stops[0]
            for car in self.vehicles:
                if car.lane is not lane:
                    continue
                gap = s_cross - car.s - car.length / 2.0
                if -car.length < gap < window and car.v > 300.0:
                    best = gap if best is None else min(best, gap)
        return best

    def _vehicles_in_band(self, band: tuple[float, float], x: float,
                          window: float) -> int:
        count = 0
        for car in self.vehicles:
            if car.v < 300.0:
                continue
            cx, cy = car.lane.point(car.s + car.length / 2.0)
            if band[0] - 500.0 <= cy <= band[1] + 500.0 and abs(cx - x) < window:
                count += 1
        return count

    def _must_yield(self, crossing: str) -> bool:
        info = next(c for c in CROSSINGS if c[0] == crossing)
        _name, x, band, signal = info
        near = self._peds_in_band(band, x - 4_000.0, x + 4_000.0)
        if signal:
            # 信号横道：行人相位内机动车一律停在停止线，绿灯后再放行
            return self._signal_walk() or near > 0
        return near > 0

    # -- update ------------------------------------------------------------
    def step(self, dt: float) -> None:
        self.t += dt
        self._spawn(dt)
        self._move_vehicles(dt)
        self._move_peds(dt)
        self._move_animals(dt)
        self._metrics(dt)

    def _spawn(self, dt: float) -> None:
        sim = self.p.sim
        rates = {"car": sim.car_demand_vph / 3_600.0,
                 "bus": sim.bus_demand_vph / 3_600.0,
                 "bike": 90.0 / 3_600.0}
        lengths = {"car": self.p.scene.car_l_mm, "bus": self.p.scene.bus_l_mm,
                   "bike": self.p.scene.bike_l_mm}
        for lane in self.lanes:
            self._spawn_acc[lane.name] += rates[lane.kind] * dt
            if self._spawn_acc[lane.name] < 1.0:
                continue
            self._spawn_acc[lane.name] -= 1.0
            if any(v.lane is lane and v.s < lengths[lane.kind] + 2_500.0
                   for v in self.vehicles):
                continue
            self._vid += 1
            self.vehicles.append(Vehicle(
                self._vid, lane.kind, lane, 0.0, lane.speed * 0.75,
                lengths[lane.kind], lane.speed, spawn_t=self.t))

    def _leader(self, car: Vehicle) -> tuple[float, float]:
        """Gap and leader speed ahead of ``car`` (stop line and animals)."""
        gap = 1e9
        v_lead = car.desired
        for other in self.vehicles:
            if other.lane is not car.lane or other.s <= car.s:
                continue
            g = other.s - car.length - car.s
            if 0.0 < g < gap:
                gap, v_lead = g, other.v
        if car.lane.stop_s is not None:
            for s_stop, name in self.lane_stops[car.lane.name]:
                if not self._must_yield(name):
                    continue
                g = s_stop - car.length - car.s
                if -car.length < g < gap:
                    gap, v_lead = max(g, 0.0), 0.0
        # 行人已进入本车道：按前方障碍物处理（含自行车道、非法穿越）
        lane = car.lane
        sign = 1.0 if lane.end >= lane.start else -1.0
        front_x, front_y = lane.point(car.s + car.length / 2.0)
        for ped in self.peds:
            if abs(ped.y - lane.fixed) > 1_750.0:
                continue
            ahead = (ped.x - front_x) * sign
            if 0.0 < ahead < 15_000.0:
                g = ahead - 500.0
                if g < gap:
                    gap, v_lead = max(g, 0.0), 0.0
        # 动物闯入：把犬当作 0 速前车（物理交互，不是彩蛋）
        for dog in self.dogs:
            if (dog.y < car.lane.fixed - 1_000.0
                    or dog.y > car.lane.fixed + 1_000.0):
                continue
            if car.lane.axis != "x":
                continue
            ahead = (dog.x - car.lane.point(car.s)[0]) * (
                1.0 if car.lane.end > car.lane.start else -1.0)
            if 0.0 < ahead < 14_000.0:
                g = ahead - car.length / 2.0 - 400.0
                if g < gap:
                    gap, v_lead = max(g, 0.0), 0.0
        return gap, v_lead

    def _move_vehicles(self, dt: float) -> None:
        sim = self.p.sim
        a, b = sim.idm_accel_mps2 * MM, sim.idm_decel_mps2 * MM
        emergency = sim.idm_emergency_mps2 * MM
        s0 = sim.idm_min_gap_mm
        T = sim.idm_time_headway_s
        keep: list[Vehicle] = []
        for car in self.vehicles:
            if car.dwell_left > 0.0:
                car.dwell_left -= dt
                car.v = 0.0
                car.stopped_at += dt
                keep.append(car)
                continue
            lane = car.lane
            if lane.kind == "bus" and lane.name == "bus_eb" and car.s >= 40_000.0 \
                    and car.dwell_left == 0.0 and car.stopped_at == 0.0:
                car.dwell_left = 18.0
                car.stopped_at = 1e-9
                keep.append(car)
                continue
            gap, v_lead = self._leader(car)
            dv = car.v - v_lead
            s_star = s0 + max(0.0, car.v * T + car.v * dv / (2.0 * math.sqrt(a * b)))
            ratio = 0.0 if gap > 1e8 else min(s_star / max(gap, 1.0), 10.0)
            acc = a * (1.0 - (car.v / max(car.desired, 1.0)) ** 4 - ratio * ratio)
            acc = max(-emergency, min(a, acc))
            car.v = max(0.0, car.v + acc * dt)
            car.s += car.v * dt
            car.distance += car.v * dt
            if car.v < 200.0:
                car.stopped_at += dt
            if car.s <= lane.length:
                keep.append(car)
            else:
                travel = max(self.t - car.spawn_t, 1e-6)
                self.completed_vehicles.append({
                    "kind": car.kind, "distance_m": car.distance / MM,
                    "travel_s": travel,
                    "time_s": self.t,
                    "delay_s": max(0.0, travel - car.distance / lane.speed),
                })
        self.vehicles = keep
        for car in self.vehicles:
            for other in self.vehicles:
                if car is other or other.lane is not car.lane or other.s <= car.s:
                    continue
                gap_mm = other.s - car.length - car.s
                if 0.0 < gap_mm < self.min_gap:
                    self.min_gap = gap_mm

    def _move_peds(self, dt: float) -> None:
        for ped in self.peds:
            if ped.done or ped.idx >= len(ped.route):
                continue
            tx, ty = ped.route[ped.idx]
            dx, dy = tx - ped.x, ty - ped.y
            dist = math.hypot(dx, dy)
            if dist < 250.0:
                ped.idx += 1
                if ped.idx >= len(ped.route):
                    ped.done = True
                    self.completed_peds.append(
                        {"time_s": self.t, "walked_m": ped.walked / MM,
                         "wait_s": ped.wait})
                continue
            crossing = _segment_crossing((ped.x, ped.y), (tx, ty))
            allowed = True
            if crossing is not None:
                name, _x = crossing
                info = next(c for c in CROSSINGS if c[0] == name)
                band = info[2]
                inside = band[0] - 100.0 <= ped.y <= band[1] + 100.0
                if not inside:
                    if info[3]:
                        allowed = self._signal_walk()
                    else:
                        allowed = self._vehicles_approaching(name) is None
            else:
                low, high = min(ped.y, ty), max(ped.y, ty)
                inside_bike = BIKE_BAND[0] - 100.0 <= ped.y <= BIKE_BAND[1] + 100.0
                if low < BIKE_BAND[1] and high > BIKE_BAND[0] and not inside_bike:
                    allowed = self._vehicles_in_band(
                        BIKE_BAND, ped.x, 15_000.0) == 0
            ped.waiting = not allowed
            if not allowed:
                ped.wait += dt
                continue
            # 行人之间的短程排斥，避免叠成一个人
            rx = ry = 0.0
            for other in self.peds:
                if other is ped:
                    continue
                ox, oy = ped.x - other.x, ped.y - other.y
                d2 = ox * ox + oy * oy
                if 400.0 < d2 < 1_600_000.0:
                    inv = 1.0 / d2
                    rx += ox * inv * 2.0e5
                    ry += oy * inv * 2.0e5
            step_len = ped.speed * dt
            ux, uy = dx / dist, dy / dist
            ux += rx * 1e-3
            uy += ry * 1e-3
            norm = math.hypot(ux, uy) or 1.0
            ped.x += ux / norm * step_len
            ped.y += uy / norm * step_len
            ped.walked += step_len
        if (len(self.peds) < self.p.scene.pedestrians + self.p.scene.passengers // 4
                and self.rng.random() < dt * 0.35):
            route = self.routes[list(self.routes)[self.rng.randrange(len(self.routes))]]
            self._add_ped(route)
        self.peds = [p for p in self.peds if not p.done]

    def _move_animals(self, dt: float) -> None:
        p = self.p
        for dog in self.dogs:
            dog.fear = max(0.0, dog.fear - dt)
            threat = None
            for car in self.vehicles:
                cx, cy = car.lane.point(car.s)
                if math.hypot(cx - dog.x, cy - dog.y) < p.sim.animal_flee_mm:
                    threat = (cx, cy)
                    break
            if threat is None:
                for ped in self.peds:
                    if math.hypot(ped.x - dog.x, ped.y - dog.y) < 3_000.0:
                        threat = (ped.x, ped.y)
                        break
            if threat is not None:
                dog.fear = 2.0
                dx, dy = dog.x - threat[0], dog.y - threat[1]
                n = math.hypot(dx, dy) or 1.0
                dog.vx, dog.vy = dx / n * p.sim.animal_speed_mps * MM, \
                    dy / n * p.sim.animal_speed_mps * MM
            elif dog.fear <= 0.0 and self.rng.random() < dt * 0.35:
                dog.vx = self.rng.uniform(-1, 1) * 900.0
                dog.vy = self.rng.uniform(-0.6, 0.6) * 900.0
            dog.x += dog.vx * dt
            dog.y += dog.vy * dt
            dog.x = max(-120_000.0, min(120_000.0, dog.x))
            low = 61_000.0 if dog.fear > 0.0 else 61_500.0
            high = 79_000.0 if dog.fear > 0.0 else 70_000.0
            dog.y = max(low, min(high, dog.y))
            if CAR_BAND[0] <= dog.y <= CAR_BAND[1]:
                dog.intrusion_s += dt
                if dog.aid not in self._dog_in_road:
                    self._dog_in_road.add(dog.aid)
                    self.animal_intrusions += 1
            else:
                self._dog_in_road.discard(dog.aid)
        for bird in self.birds:
            bird.phase += bird.omega * dt
            bird.cx += 400.0 * dt
            if bird.cx > 120_000.0:
                bird.cx = -120_000.0
            bird.cy += math.sin(bird.phase) * 600.0 * dt

    def _metrics(self, dt: float) -> None:
        # 人车冲突：车辆保险杠 1.5 m 内出现行人、行人已进入本车道且车速 > 2 m/s
        for car in self.vehicles:
            if car.v < 2_000.0:
                continue
            cx, cy = car.lane.point(car.s + car.length / 2.0)
            for ped in self.peds:
                if abs(ped.y - car.lane.fixed) > 1_750.0:
                    continue
                if math.hypot(ped.x - cx, ped.y - cy) < 1_500.0:
                    key = (car.vid, ped.pid)
                    if key not in self._conflict_ids:
                        self._conflict_ids.add(key)
                        self.conflicts += 1
        # 局部密度：10 x 10 m 窗口内的行人数
        cells: dict[tuple[int, int], int] = {}
        for ped in self.peds:
            key = (int(ped.x // 10_000.0), int(ped.y // 10_000.0))
            cells[key] = cells.get(key, 0) + 1
        if cells:
            self.max_density = max(self.max_density,
                                   max(cells.values()) / 100.0)
        # 动物碰撞：犬只与任何车辆中心距 < 0.9 m（未发生则为 0）
        for dog in self.dogs:
            for car in self.vehicles:
                cx, cy = car.lane.point(car.s + car.length / 2.0)
                if math.hypot(dog.x - cx, dog.y - cy) < 900.0:
                    key = (dog.aid, car.vid)
                    if key not in self._dog_hit:
                        self._dog_hit.add(key)
                        self.animal_collisions += 1
        if abs(self.t % 10.0) < dt * 0.5:
            speeds = [c.v / MM * 3.6 for c in self.vehicles]
            self.series.append({
                "t_s": round(self.t, 1),
                "vehicles": len(self.vehicles),
                "mean_speed_kmh": round(sum(speeds) / len(speeds), 1) if speeds else 0.0,
                "peds": len(self.peds),
                "ped_wait_s": round(sum(p.wait for p in self.peds), 1),
            })

    # -- driver ------------------------------------------------------------
    def run(self) -> SimResult:
        sim = self.p.sim
        steps = int(round(sim.duration_s / sim.dt_s))
        tracks: list[dict[str, object]] = []
        sample_every = max(1, int(round(2.0 / sim.dt_s)))
        window_steps = int(round(180.0 / sim.dt_s))
        for step in range(steps):
            self.step(sim.dt_s)
            if step < window_steps and step % sample_every == 0:
                self._sample(tracks)
        self._sample(tracks)
        return SimResult(self._summary(), tracks)

    def _sample(self, tracks: list[dict[str, object]]) -> None:
        for car in self.vehicles:
            cx, cy = car.lane.point(car.s + car.length / 2.0)
            tracks.append({"id": f"v{car.vid}", "kind": car.kind,
                           "t": round(self.t, 1), "x": round(cx, 0),
                           "y": round(cy, 0)})
        for ped in self.peds:
            tracks.append({"id": f"p{ped.pid}", "kind": "pedestrian",
                           "t": round(self.t, 1), "x": round(ped.x, 0),
                           "y": round(ped.y, 0)})
        for dog in self.dogs:
            tracks.append({"id": f"d{dog.aid}", "kind": "dog",
                           "t": round(self.t, 1), "x": round(dog.x, 0),
                           "y": round(dog.y, 0)})
        for bird in self.birds:
            x = bird.cx + math.cos(bird.phase) * bird.radius
            y = bird.cy + math.sin(bird.phase) * bird.radius * 0.6
            tracks.append({"id": f"b{bird.aid}", "kind": "bird",
                           "t": round(self.t, 1), "x": round(x, 0),
                           "y": round(y, 0)})

    def _summary(self) -> dict[str, object]:
        sim, sc = self.p.sim, self.p.scene
        duration_h = sim.duration_s / 3_600.0
        done = self.completed_vehicles
        mean_speed = 0.0
        if done:
            km = sum(v["distance_m"] for v in done) / 1000.0
            hours = sum(v["travel_s"] for v in done) / 3600.0
            mean_speed = km / hours if hours > 0 else 0.0
        delays = [v["delay_s"] for v in done]
        ped_done = self.completed_peds
        waits = [p["wait_s"] for p in ped_done]
        checks = [
            {
                "name": "机动车平均延误",
                "achieved": round(sum(delays) / len(delays), 1) if delays else 0.0,
                "target": sim.delay_target_s,
                "unit": "s",
                "pass": (sum(delays) / len(delays) if delays else 0.0)
                        <= sim.delay_target_s,
                "reference": "HCM 6th / 信号交叉口服务水平",
            },
            {
                "name": "行人过街平均等待",
                "achieved": round(sum(waits) / len(waits), 1) if waits else 0.0,
                "target": sim.ped_wait_target_s,
                "unit": "s",
                "pass": (sum(waits) / len(waits) if waits else 0.0)
                        <= sim.ped_wait_target_s,
                "reference": "GB 50647 / 行人过街等待容忍度",
            },
            {
                "name": "人车冲突（1.5 m 内）",
                "achieved": self.conflicts,
                "target": sim.conflict_target,
                "unit": "次",
                "pass": self.conflicts <= sim.conflict_target,
                "reference": "TTC < 1.5 s 视为冲突；900 s 内 ≤ 2 次",
            },
            {
                "name": "最大局部行人密度",
                "achieved": round(self.max_density, 2),
                "target": sim.density_target_p_m2,
                "unit": "人/m²",
                "pass": self.max_density <= sim.density_target_p_m2,
                "reference": "Fruin LOS C 上限",
            },
            {
                "name": "动物碰撞（犬只 × 车辆）",
                "achieved": self.animal_collisions,
                "target": 0,
                "unit": "次",
                "pass": self.animal_collisions == 0,
                "reference": "仿真事件计数；闯入被避让不计碰撞",
            },
        ]
        return {
            "config": {
                "duration_s": sim.duration_s,
                "dt_s": sim.dt_s,
                "seed": sim.seed,
                "car_demand_vph": sim.car_demand_vph,
                "bus_demand_vph": sim.bus_demand_vph,
                "pedestrian_demand_pph": sim.pedestrian_demand_pph,
                "signal_cycle_s": sim.cycle_s,
                "walk_s": sim.walk_s,
            },
            "agents": {
                "pedestrians": sc.pedestrians,
                "passengers_waiting": sc.passengers,
                "buses": sc.buses,
                "cars": sc.cars,
                "cyclists": sc.cyclists,
                "dogs": sc.dogs,
                "birds": sc.birds,
            },
            "kpis": {
                "vehicles_completed": len(done),
                "throughput_vph": round(len(done) / max(duration_h, 1e-6), 0),
                "mean_speed_kmh": round(mean_speed, 1),
                "mean_delay_s": round(sum(delays) / len(delays), 1) if delays else 0.0,
                "min_gap_m": round(self.min_gap / MM, 2) if self.min_gap < 1e8 else None,
                "pedestrians_completed": len(ped_done),
                "ped_mean_trip_s": round(
                    sum(p["time_s"] for p in ped_done) / len(ped_done), 1)
                    if ped_done else 0.0,
                "ped_mean_wait_s": round(sum(waits) / len(waits), 1) if waits else 0.0,
                "max_density_p_m2": round(self.max_density, 2),
                "conflicts": self.conflicts,
                "animal_intrusions": self.animal_intrusions,
                "animal_collisions": self.animal_collisions,
                "dog_intrusion_s": round(sum(d.intrusion_s for d in self.dogs), 1),
            },
            "checks": checks,
            "timeseries": self.series,
            "pass": all(bool(c["pass"]) for c in checks),
            "all_pass": all(bool(c["pass"]) for c in checks),
            "notes": "IDM 跟驰 + 社会力行人 + 路权让行；随机种子固定，结果可复现",
        }


def run(params: ProjectParams | None = None) -> SimResult:
    return Simulation(params).run()


__all__ = ["run", "Simulation", "SimResult", "CROSSINGS"]
