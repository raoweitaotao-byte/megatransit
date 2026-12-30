"""A-14 交通场景 — the four elements of a transport scene, modelled.

The brief asks for the *complete* transport scene: trees, pedestrians,
passengers, the human-vehicle-road relationship, and the environment.  Trees
live in A-13; this assembly adds the other three plus the animals that make the
district feel inhabited:

* **行人 / 乘客** —— 当量人体（Ø380 圆柱 + 头），分别分布在站前广场与站台；
* **车辆** —— 公交首末站里的 4 辆公交、落客车道上的 6 辆小汽车、2 辆自行车；
* **人车路协同** —— 落客车道与公交车道、三处斑马线、停止线，构成可以被仿真
  读取的路权边界；
* **动物** —— 广场上的犬与低空掠过的鸟，是动态仿真里的自主智能体。

所有构件的坐标都从 :class:`TodParams` 派生，任何一处尺寸调整都会同步移动
车辆、斑马线与行人，仿真网络（:mod:`megatransit.sim`）读的是同一组参数。
"""

from __future__ import annotations

from ..kernel.solid import Solid, box, cylinder, hexahedron
from ..kernel.vec import Vec3
from ..params import ProjectParams
from .entity import Assembly, Element, IdFactory
from .transit import platform_centres


def _person(x: float, y: float, z: float, height: float, diameter: float,
            label: str) -> list[Solid]:
    """Body cylinder + head — 1.7 m of person, 0.16 m³ of proxy."""
    body_h = height * 0.76
    head_h = height * 0.18
    return [
        cylinder(Vec3(x, y, z), body_h, diameter / 2.0, segments=8, label=label),
        cylinder(Vec3(x, y, z + body_h + height * 0.03), head_h,
                 diameter * 0.58 / 2.0, segments=8, label=f"{label}-head"),
    ]


def _car(x: float, y: float, z: float, length: float, width: float,
         height: float, label: str) -> list[Solid]:
    """Body + cabin + four wheels: reads as a car at 1:200, costs 7 solids."""
    wheel_r = height * 0.30
    body_h = height * 0.55
    cabin_h = height * 0.32
    parts = [
        box(x - length / 2.0, y - width / 2.0, z + wheel_r, length, width,
            body_h, label=f"{label}-body"),
        box(x - length * 0.30, y - width * 0.42, z + wheel_r + body_h,
            length * 0.56, width * 0.84, cabin_h, label=f"{label}-cabin"),
    ]
    for dx in (-0.32, 0.32):
        for dy in (-0.5, 0.5):
            parts.append(box(x + dx * length - 120.0,
                             y + dy * width - 90.0, z,
                             240.0, 180.0, wheel_r * 2.0,
                             label=f"{label}-wheel"))
    return parts


def build_scene(p: ProjectParams, ids: IdFactory) -> Assembly:
    t, sc, g = p.tod, p.scene, p.grid
    asm = Assembly("A-14", "交通场景", "Transport scene")

    # -- 落客车道与公交车道（路权边界） -----------------------------------
    lane_y = g.width_mm / 2.0 + 14_000.0
    lane_half = g.length_mm / 2.0 - 12_000.0
    roads = [
        box(-lane_half, lane_y - 2_000.0, 100.0, 2.0 * lane_half, 4_000.0, 60.0,
            label="dropoff-road"),
        box(t.bus_centre_x_mm - 39_000.0, t.bus_centre_y_mm - 2_000.0, 100.0,
            78_000.0, 4_000.0, 60.0, label="bus-road"),
    ]
    asm.add(Element(
        id=ids.next("RD"),
        name_zh="落客车道与公交专用道",
        name_en="Kiss-and-ride lane and bus lane",
        ifc_class="IfcSlab",
        level="L0",
        material_key="C30",
        solids=roads,
        tags=("scene", "road", "traffic"),
        reference="CJJ 37 / GB 50688",
        note="双向各一车道，限速 30 km/h，与广场铺装同标高",
        zone="TRA",
    ))

    # -- 人车路协同：斑马线与停止线 ---------------------------------------
    zebra_x = (-46_000.0, 46_000.0)
    stripes: list[Solid] = []
    bars = 7
    for zx in zebra_x:
        for i in range(bars):
            y = lane_y - 3_000.0 + i * 900.0
            stripes.append(box(zx - sc.zebra_w_mm / 2.0, y, 160.0,
                               sc.zebra_w_mm, 500.0, 20.0, label="zebra"))
    for i in range(bars):
        y = t.bus_centre_y_mm - 3_000.0 + i * 900.0
        stripes.append(box(138_000.0 - sc.zebra_w_mm / 2.0, y, 160.0,
                           sc.zebra_w_mm, 500.0, 20.0, label="zebra-bus"))
    for i in range(bars):
        y = t.bike_lane_offset_mm - 1_600.0 + i * 500.0
        stripes.append(box(-1_800.0, y, 160.0, 3_600.0, 300.0, 20.0,
                           label="zebra-bike"))
    for sx in (1, -1):
        stripes.append(box(sx * 40_000.0 - sc.stop_line_w_mm / 2.0,
                           lane_y - 2_000.0, 160.0, sc.stop_line_w_mm, 4_000.0,
                           20.0, label="stop-line"))
    stripes.append(box(134_000.0, t.bus_centre_y_mm - 2_000.0, 160.0,
                       sc.stop_line_w_mm, 4_000.0, 20.0, label="stop-line-bus"))
    asm.add(Element(
        id=ids.next("MK"),
        name_zh="斑马线与停止线",
        name_en="Zebra crossings and stop lines",
        ifc_class="IfcCovering",
        level="L0",
        material_key="MARKING",
        solids=stripes,
        tags=("scene", "road", "marking"),
        reference="GB 5768.3 道路交通标志和标线",
        note="3 处人行横道 + 3 条停止线，仿真按此判定让行与信号相位",
        zone="TRA",
    ))

    # -- 行人（站前广场） --------------------------------------------------
    peds: list[Solid] = []
    for i in range(sc.pedestrians):
        x = -118_000.0 + (i * 37_000.0) % 236_000.0
        y = 61_500.0 + (i * 5_300.0) % 13_000.0
        if abs(x) < 42_000.0 and y < 66_000.0:
            y += 7_000.0
        peds += _person(x, y, 80.0, sc.person_h_mm, sc.person_d_mm, "pedestrian")
    asm.add(Element(
        id=ids.next("PE"),
        name_zh="站前广场行人",
        name_en="Pedestrians on the forecourt",
        ifc_class="IfcBuildingElementProxy",
        level="L0",
        material_key="FIGURE",
        solids=peds,
        tags=("scene", "pedestrian", "agent"),
        reference="GB 50180 / 街道设计导则",
        note=f"{sc.pedestrians} 人，按 70 kg 当量，仿真中按社会力模型行走",
        zone="PUB",
    ))

    # -- 乘客（站台候车） --------------------------------------------------
    centres = platform_centres(g.width_mm)
    platform_z = p.transit.platform_height_mm
    wait: list[Solid] = []
    for i in range(sc.passengers):
        aisle = centres[(i % 2) * 3]
        x = -80_000.0 + ((i * 23_000.0) % 160_000.0)
        y = aisle + (4_000.0 if i % 4 < 2 else -4_000.0)
        wait += _person(x, y, platform_z, sc.passenger_h_mm, sc.person_d_mm,
                        "passenger")
    asm.add(Element(
        id=ids.next("PX"),
        name_zh="站台候车乘客",
        name_en="Passengers waiting on the platforms",
        ifc_class="IfcBuildingElementProxy",
        level="L0",
        material_key="FIGURE",
        solids=wait,
        tags=("scene", "passenger", "agent"),
        reference="GB 50157 / 站台候车区",
        note=f"{sc.passengers} 人，分布在两座岛式站台的候车带",
        zone="TRA",
    ))

    # -- 车辆：公交、小汽车、自行车 ---------------------------------------
    buses: list[Solid] = []
    bay_y0 = t.bus_centre_y_mm - (t.bus_bays - 1) * t.bus_bay_pitch_mm / 2.0
    for i in range(sc.buses):
        bay = (i * 2) % t.bus_bays
        y = bay_y0 + bay * t.bus_bay_pitch_mm
        buses += _car(t.bus_centre_x_mm - 1_000.0, y, 200.0, sc.bus_l_mm,
                      sc.bus_w_mm, sc.bus_h_mm, "bus")
    asm.add(Element(
        id=ids.next("BS"),
        name_zh="公交车辆（首末站）",
        name_en="Buses at the terminal",
        ifc_class="IfcBuildingElementProxy",
        level="L0",
        material_key="VEHICLE",
        solids=buses,
        tags=("scene", "vehicle", "bus", "agent"),
        reference="GB 1589 / CJJ/T 15-2011",
        note=f"{sc.buses} 辆 12 m 级公交，按 12 t 当量",
        zone="TRA",
    ))

    cars: list[Solid] = []
    for i in range(sc.cars):
        x = -110_000.0 + i * 42_000.0
        y = lane_y + (1_000.0 if i % 2 else -1_000.0)
        cars += _car(x, y, 200.0, sc.car_l_mm, sc.car_w_mm,
                     sc.car_h_mm, "car")
    asm.add(Element(
        id=ids.next("CR2"),
        name_zh="落客车道小汽车",
        name_en="Cars on the drop-off lane",
        ifc_class="IfcBuildingElementProxy",
        level="L0",
        material_key="VEHICLE",
        solids=cars,
        tags=("scene", "vehicle", "car", "agent"),
        reference="GB 1589",
        note=f"{sc.cars} 辆小汽车，双向行驶，按 1.5 t 当量",
        zone="TRA",
    ))

    bikes: list[Solid] = []
    for i in range(sc.cyclists):
        x = -70_000.0 + i * 90_000.0
        y = t.bike_lane_offset_mm + (1_000.0 if i % 2 else -1_000.0)
        bikes.append(box(x - sc.bike_l_mm / 2.0, y - 250.0, 200.0,
                         sc.bike_l_mm, 500.0, 400.0, label="bike-frame"))
        bikes += _person(x, y, 600.0, sc.person_h_mm * 0.86,
                         sc.person_d_mm * 0.9, "cyclist")
    asm.add(Element(
        id=ids.next("CY"),
        name_zh="自行车与骑行者",
        name_en="Cyclists on the cycle lane",
        ifc_class="IfcBuildingElementProxy",
        level="L0",
        material_key="VEHICLE",
        solids=bikes,
        tags=("scene", "vehicle", "cycle", "agent"),
        reference="CJJ 37",
        note=f"{sc.cyclists} 位骑行者，仿真中按 15 km/h 跟驰",
        zone="PED",
    ))

    # -- 动物 --------------------------------------------------------------
    dogs: list[Solid] = []
    for i in range(sc.dogs):
        x = -52_000.0 + i * 34_000.0
        y = 66_500.0 + (i % 2) * 6_000.0
        dogs.append(box(x - sc.dog_l_mm / 2.0, y - sc.dog_w_mm / 2.0, 80.0,
                        sc.dog_l_mm, sc.dog_w_mm, sc.dog_h_mm * 0.72,
                        label="dog-body"))
        dogs.append(box(x + sc.dog_l_mm * 0.32, y - sc.dog_w_mm * 0.28, 80.0,
                        sc.dog_w_mm * 0.56, sc.dog_w_mm * 0.56, sc.dog_h_mm,
                        label="dog-head"))
    asm.add(Element(
        id=ids.next("DG"),
        name_zh="广场犬只",
        name_en="Dogs on the plaza",
        ifc_class="IfcBuildingElementProxy",
        level="L0",
        material_key="ANIMAL",
        solids=dogs,
        tags=("scene", "animal", "dog", "agent"),
        reference="—",
        note=f"{sc.dogs} 只，仿真中随机游走并对车辆/行人避让",
        zone="PUB",
    ))

    birds: list[Solid] = []
    for i in range(sc.birds):
        x = -60_000.0 + (i * 26_000.0) % 130_000.0
        y = 66_000.0 + (i * 9_000.0) % 40_000.0
        z = sc.bird_z_mm + (i % 3) * 1_200.0
        span = sc.bird_span_mm
        bottom = [Vec3(x - span / 2.0, y - 160.0, z),
                  Vec3(x + span / 2.0, y - 160.0, z),
                  Vec3(x + span / 2.0, y + 160.0, z),
                  Vec3(x - span / 2.0, y + 160.0, z)]
        top = [Vec3(x - span * 0.18, y - 60.0, z + 260.0),
               Vec3(x + span * 0.18, y - 60.0, z + 260.0),
               Vec3(x + span * 0.18, y + 60.0, z + 260.0),
               Vec3(x - span * 0.18, y + 60.0, z + 260.0)]
        birds.append(hexahedron(bottom, top, label="bird"))
    asm.add(Element(
        id=ids.next("BD2"),
        name_zh="低空鸟群",
        name_en="Birds over the plaza",
        ifc_class="IfcBuildingElementProxy",
        level="L2",
        material_key="ANIMAL",
        solids=birds,
        tags=("scene", "animal", "bird", "agent"),
        reference="—",
        note=f"{sc.birds} 只，飞行高度 {sc.bird_z_mm / 1000:.1f} m，不进入车行道",
        zone="ECO",
    ))
    return asm


__all__ = ["build_scene"]
