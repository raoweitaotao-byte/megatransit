"""Parametric definition of the MEGATRANSIT prototype.

Every dimension of the building is produced by this file.  No literal length is
allowed in the modelling modules: they consume :class:`ProjectParams` only,
which keeps the model reproducible (the SHA-256 fingerprint of the parameter set
is stamped into every export and into the report colophon).

Unit: millimetres throughout (see :mod:`megatransit.units`).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field, replace
from typing import Any

MODEL_VERSION = "1.4.0"


class ParamError(ValueError):
    """Raised when a parameter combination violates the design basis."""


@dataclass(frozen=True)
class GridParams:
    """Structural grid: the *jian* (间) module of the project.

    ``bays_long``/``bays_wide`` follow the Chinese bay-count tradition
    (面阔十一间, 进深五间) that Lin Huiyin documented in *A History of Chinese
    Architecture*; the 24 m bay is the megastructure scale-up of the 3 m 间.
    """

    bays_long: int = 11          # 面阔间数
    bays_wide: int = 5           # 进深间数
    bay_mm: float = 24_000.0     # 间广 / 架深

    def __post_init__(self) -> None:
        if self.bays_long < 3 or self.bays_long % 2 == 0:
            raise ParamError("bays_long must be an odd number >= 3 (明间居中)")
        if self.bays_wide < 3 or self.bays_wide % 2 == 0:
            raise ParamError("bays_wide must be an odd number >= 3")
        if self.bay_mm <= 0:
            raise ParamError("bay_mm must be positive")

    @property
    def length_mm(self) -> float:
        return self.bays_long * self.bay_mm

    @property
    def width_mm(self) -> float:
        return self.bays_wide * self.bay_mm

    def node_xy(self, ix: int, iy: int) -> tuple[float, float]:
        """Grid intersection in model coordinates (origin at building centre).

        Indices are inclusive: ``ix`` runs 0..bays_long (12 lines for 11 bays).
        """
        return (
            (ix - self.bays_long / 2.0) * self.bay_mm,
            (iy - self.bays_wide / 2.0) * self.bay_mm,
        )


@dataclass(frozen=True)
class LevelParams:
    """Storey datum levels (finished floor level, mm)."""

    platform: float = 0.0          # L0 铁路/城际站台层
    concourse: float = 9_000.0     # L1 换乘大厅
    mezzanine: float = 18_000.0    # L2 城市轨道站厅
    sky: float = 27_000.0          # L3 城市连廊 / 空中客厅
    roof_eave: float = 36_000.0    # L4 上檐檐口
    roof_ridge: float = 52_000.0   # 屋脊（举高 16 m，长高比 264:52 ≈ 5:1）

    def __post_init__(self) -> None:
        seq = [self.platform, self.concourse, self.mezzanine, self.sky, self.roof_eave]
        if seq != sorted(seq):
            raise ParamError("storey levels must increase monotonically")
        if self.roof_ridge <= self.roof_eave:
            raise ParamError("roof_ridge must sit above roof_eave")

    @property
    def storey_heights(self) -> list[tuple[str, float, float]]:
        names = [("L0", "站台层"), ("L1", "换乘大厅"), ("L2", "站厅层"), ("L3", "连廊层")]
        zs = [self.platform, self.concourse, self.mezzanine, self.sky, self.roof_eave]
        return [(names[i][0], zs[i], zs[i + 1] - zs[i]) for i in range(4)]


@dataclass(frozen=True)
class FrameParams:
    """Mega-frame (巨构) member sizes. Plate thickness drives the mm tolerance."""

    column_w_mm: float = 2_400.0
    column_plate_mm: float = 60.0
    truss_depth_mm: float = 4_800.0
    chord_w_mm: float = 900.0
    chord_h_mm: float = 600.0
    web_w_mm: float = 400.0
    brace_w_mm: float = 500.0
    hanger_d_mm: float = 120.0
    slab_t_mm: float = 180.0
    roof_shell_t_mm: float = 250.0
    truss_grid_step: int = 2      # a truss line every N bays

    def __post_init__(self) -> None:
        if self.column_plate_mm <= 0 or self.column_w_mm <= 4 * self.column_plate_mm:
            raise ParamError("column plate thickness incompatible with column width")
        if not 0 < self.truss_depth_mm < 2 * 9_000.0:
            raise ParamError("truss depth must stay inside one storey")
        if self.truss_grid_step < 1:
            raise ParamError("truss_grid_step must be >= 1")


@dataclass(frozen=True)
class TransitParams:
    """Transportation design basis (GB 50157 / GB/T 51328 style values)."""

    platform_length_mm: float = 220_000.0
    island_width_mm: float = 14_000.0
    platform_height_mm: float = 1_250.0
    track_gauge_mm: float = 1_435.0
    rail_height_mm: float = 176.0
    platform_screen_t_mm: float = 120.0
    design_pphpd: int = 24_000          # 单向高峰小时断面客流
    transfer_pph: int = 18_000          # 高峰小时换乘客流
    headway_s: float = 120.0
    dwell_s: float = 45.0
    train_cars: int = 8
    car_length_mm: float = 22_000.0
    escalator_width_mm: float = 1_000.0
    escalator_capacity_pph: float = 6_000.0   # 0.5 m/s, 名义通过能力
    stair_capacity_pph_per_m: float = 3_700.0
    walking_speed_mps: float = 1.20
    standing_area_m2_per_p: float = 0.50      # 站台候车舒适标准
    evacuation_limit_s: float = 360.0         # 6 min 疏散目标

    def __post_init__(self) -> None:
        if self.platform_length_mm < self.train_cars * self.car_length_mm:
            raise ParamError("platform shorter than the design train consist")
        if self.island_width_mm < 8_000:
            raise ParamError("island platform below code minimum of 8 m")
        if self.headway_s <= self.dwell_s:
            raise ParamError("headway must exceed dwell time")


@dataclass(frozen=True)
class HeritageParams:
    """Lin Huiyin / *Yingzao Fashi* proportional apparatus, translated to steel.

    ``fen_mm`` is one *fen* (分) of the 材分制 module; a *cai* (材) is 15 fen.
    At megastructure scale the module is enlarged, but every ratio between the
    constituent parts is kept identical to the Song treatise so that the node
    family remains proportionally faithful.
    """

    fen_mm: float = 24.0                 # 1 分 = 24 mm -> 1 材 = 360 mm (宋式模数放大 ~2.7 倍)
    cai_fen: int = 15                    # 材广十五分
    side_lean_ratio: float = 0.010       # 侧脚 1/100
    shengqi_step_mm: float = 60.0        # 生起，逐间递增
    roof_rise_mm: float = 16_000.0       # 举高（原 12 m，抬高以强化巍峨感）
    roof_segments: int = 8               # 折屋段数（原 6 折，加密使曲线更柔）
    roof_slope_ratio: float = 1.12       # 相邻段斜率递增比 (举折：檐缓脊陡)
    bracket_sets: int = 8                # 转译为铸钢节点的斗拱攒数
    bay_widening: float = 1.15           # 明间加广系数
    palette: tuple[str, ...] = ("丹", "青", "绿", "白")

    @property
    def cai_mm(self) -> float:
        return self.fen_mm * self.cai_fen

    def __post_init__(self) -> None:
        if self.fen_mm <= 0:
            raise ParamError("fen_mm must be positive")
        if not 0 < self.side_lean_ratio < 0.05:
            raise ParamError("side_lean_ratio outside the historical 1/50..1/200 band")
        if self.roof_segments < 2:
            raise ParamError("举折 requires at least two segments")
        if self.roof_slope_ratio <= 1.0:
            raise ParamError("举折 requires a monotonically steepening slope")


@dataclass(frozen=True)
class AestheticParams:
    """Monumental-form controls — the "史诗级" layer of the design.

    These parameters do not carry load and are deliberately separated from
    :class:`FrameParams`: they belong to the architecture of the silhouette
    (台基 / 重檐 / 起翘 / 脊饰 / 角楼 / 巨门洞) and every one of them is
    expressed through the same 材分制 module so the composition stays
    measurable rather than a matter of taste.
    """

    podium_height_mm: float = 2_400.0        # 台基高（须弥座三段总高）
    podium_ring_mm: float = 3_600.0          # 台基外扩（十材）
    podium_step_mm: float = 600.0            # 每级踏步高（4 级上至 2.4 m）
    podium_socle_mm: float = 450.0           # 须弥座束腰线脚高

    lower_eave_z_mm: float = 27_000.0        # 下檐标高（L3 连廊顶）
    lower_eave_overhang_mm: float = 5_400.0  # 下檐出挑（15 材）
    upper_eave_overhang_mm: float = 5_400.0  # 上檐出挑
    eave_upturn_mm: float = 2_800.0          # 翼角起翘
    eave_upturn_bays: int = 2                # 起翘影响端部间数

    ridge_z_mm: float = 52_000.0             # 屋脊标高（须等于 LevelParams.roof_ridge）
    ridge_height_mm: float = 1_600.0         # 正脊高
    chiwei_height_mm: float = 7_200.0        # 鸱尾高（20 材）
    fly_rafter_step_mm: float = 1_200.0      # 飞椽间距
    fly_rafter_len_mm: float = 2_400.0       # 飞椽出挑

    tower_w_mm: float = 12_000.0             # 角楼平面尺寸
    tower_h_mm: float = 12_000.0             # 角楼超出屋脊的高度
    gate_bays: int = 3                       # 巨门洞占中轴间数
    gate_height_mm: float = 27_000.0         # 巨门洞净高（三层通高）

    mullion_module_mm: float = 3_000.0       # 立面竖挺模数（间广八等分）
    screen_h_mm: float = 2_400.0             # 全高屏蔽门高
    tactile_w_mm: float = 300.0              # 盲道宽
    catenary_step_mm: float = 24_000.0       # 接触网门架间距
    flow_inlay_w_mm: float = 120.0           # 流线铜条宽

    def __post_init__(self) -> None:
        if self.podium_height_mm < 0:
            raise ParamError("podium height must not be negative")
        if not 0 < self.gate_bays < 11 or self.gate_bays % 2 == 0:
            raise ParamError("gate_bays must be odd and inside the bay count")
        if self.eave_upturn_bays < 1:
            raise ParamError("at least one bay must participate in the upturn")
        if self.chiwei_height_mm <= 0 or self.ridge_height_mm <= 0:
            raise ParamError("ridge ornaments must have positive height")
        if self.podium_step_mm <= 0:
            raise ParamError("podium step must be positive")

    @property
    def podium_steps(self) -> int:
        return max(1, int(round(self.podium_height_mm / self.podium_step_mm)))

    @property
    def roof_height_mm(self) -> float:
        """正脊 + 鸱尾顶 — the roof's own highest point."""
        return self.ridge_z_mm + self.ridge_height_mm + self.chiwei_height_mm

    @property
    def total_height_mm(self) -> float:
        """Finial of the corner towers — the number the skyline is judged on."""
        return max(self.roof_height_mm, self.tower_top_mm + 2_480.0)

    @property
    def tower_top_mm(self) -> float:
        return self.ridge_z_mm + self.tower_h_mm


@dataclass(frozen=True)
class EnvironmentParams:
    """Climate / performance design basis. Hangzhou, hot-summer cold-winter zone."""

    city: str = "杭州"
    latitude_deg: float = 30.27
    climate_zone: str = "夏热冬冷"
    indoor_temp_c: float = 26.0
    outdoor_temp_c: float = 35.0
    u_limit_roof: float = 0.45     # W/(m2K) GB 50189 限值
    u_limit_wall: float = 0.60
    u_limit_glass: float = 2.40
    daylight_target_pct: float = 2.0
    rt_target_s: float = 1.8       # 换乘大厅混响时间目标


@dataclass(frozen=True)
class TodParams:
    """TOD 生态圈设计基准 — the district wrapped around the interchange.

    The hub is the anchor; this group sizes the *rest* of the ecosystem:
    commercial frontage along a 24 m pedestrian street, ten-storey residential
    slabs behind a 28 m green belt, a +9 m skywalk ring, a bus terminal and a
    bike hub.  Every clause is a planning number with a source, not a shape:

    * 800 m 步行半径 —— TOD 标准服务半径（Cervero & Kockelman 1997）；
    * 24 m 商业街 + 8 m 商铺开间 —— 骑楼街区的可租单元模数；
    * 底层架空 4.5 m —— 板楼通透，视线与风穿过的"未完成"底界面；
    * 连廊 6 m 宽、每 24 m 落柱 —— 与枢纽 24 m 巨柱网格同模。

    All lengths are millimetres.  Areas are derived, never stored, so a change
    of bay count propagates to the analysis, the report and the carbon split.
    """

    # -- 商业街 ------------------------------------------------------------
    plaza_depth_mm: float = 18_000.0      # 站前广场进深
    street_offset_mm: float = 106_000.0   # 商业步行街中心线距中轴
    street_width_mm: float = 24_000.0     # 步行街净宽
    shop_depth_mm: float = 12_000.0       # 单侧商铺进深
    shop_bay_mm: float = 8_000.0          # 商铺开间
    shop_bays: int = 17                   # 每排开间数（136 m 长）
    shop_storeys: int = 2
    shop_storey_h_mm: float = 4_500.0
    shop_column_mm: float = 400.0
    shop_beam_w_mm: float = 300.0
    shop_beam_d_mm: float = 700.0
    shop_slab_t_mm: float = 200.0
    shop_parapet_mm: float = 1_100.0
    fin_w_mm: float = 120.0               # 竖向遮阳薄板
    fin_depth_mm: float = 600.0

    # -- 居住板楼 ----------------------------------------------------------
    res_offset_mm: float = 158_000.0      # 板楼近边距中轴
    res_blocks_per_side: int = 4
    res_block_len_mm: float = 48_000.0
    res_block_depth_mm: float = 15_000.0
    res_block_gap_mm: float = 24_000.0
    res_storeys: int = 10
    res_storey_h_mm: float = 3_000.0
    res_ground_h_mm: float = 4_500.0      # 底层架空
    res_column_mm: float = 500.0
    res_slab_t_mm: float = 160.0
    res_core_mm: float = 6_000.0
    res_core_wall_mm: float = 200.0
    res_parapet_mm: float = 1_100.0
    res_parapet_t_mm: float = 120.0
    res_bay_mm: float = 8_000.0

    # -- 慢行系统 ----------------------------------------------------------
    skywalk_z_mm: float = 9_000.0         # 与 L1 换乘大厅同层
    skywalk_width_mm: float = 6_000.0
    skywalk_half_len_mm: float = 100_000.0
    skywalk_column_mm: float = 300.0
    skywalk_deck_t_mm: float = 250.0
    skywalk_post_mm: float = 60.0
    skywalk_rail_mm: float = 80.0
    skywalk_rail_z_mm: float = 1_100.0
    skywalk_post_gap_mm: float = 6_000.0

    bike_lane_w_mm: float = 4_000.0
    bike_lane_offset_mm: float = 80_000.0
    bike_lane_t_mm: float = 60.0
    bike_dash_mm: float = 2_000.0
    bike_dash_gap_mm: float = 4_000.0
    bike_centre_x_mm: float = -178_000.0
    bike_hub_len_mm: float = 60_000.0
    bike_hub_depth_mm: float = 24_000.0
    bike_hub_storey_h_mm: float = 3_200.0
    bike_racks: int = 24

    # -- 公共空间 ----------------------------------------------------------
    sunken_depth_mm: float = 6_000.0
    sunken_len_mm: float = 40_000.0
    sunken_wid_mm: float = 14_000.0
    sunken_x_mm: float = 66_000.0
    sunken_y_mm: float = 69_000.0
    sunken_wall_mm: float = 300.0
    sunken_step_mm: float = 1_500.0
    water_t_mm: float = 150.0
    canopy_len_mm: float = 36_000.0
    canopy_wid_mm: float = 12_000.0
    canopy_z_mm: float = 7_000.0
    canopy_membrane_t_mm: float = 2.0

    # -- 公交首末站 --------------------------------------------------------
    bus_bays: int = 6
    bus_bay_len_mm: float = 16_000.0
    bus_bay_wid_mm: float = 3_500.0
    bus_bay_pitch_mm: float = 7_000.0
    bus_centre_x_mm: float = 175_000.0
    bus_centre_y_mm: float = 106_000.0
    bus_canopy_len_mm: float = 86_000.0
    bus_canopy_wid_mm: float = 50_000.0
    bus_canopy_z_mm: float = 6_500.0
    bus_column_d_mm: float = 300.0

    # -- 生态景观 ----------------------------------------------------------
    green_depth_mm: float = 28_000.0      # 商业与居住之间的生态绿带
    trees: int = 12                       # 每组树阵株数
    tree_trunk_d_mm: float = 240.0
    tree_trunk_h_mm: float = 2_800.0
    tree_crown_d_mm: float = 6_000.0
    tree_crown_h_mm: float = 6_400.0
    planter_w_mm: float = 900.0
    planter_h_mm: float = 500.0

    # -- 指标基准 ----------------------------------------------------------
    residents_per_floor_area_m2: float = 38.0   # 人均住宅建筑面积
    jobs_per_floor_area_m2: float = 20.0        # 人均商业建筑面积
    coverage_radius_mm: float = 800_000.0       # 800 m 服务半径
    mix_target: float = 0.70                    # 用地混合度（熵）
    coverage_target: float = 0.85
    density_target_p_ha: float = 120.0
    green_target: float = 0.10
    mode_share_target: float = 0.70
    index_target: float = 70.0

    def __post_init__(self) -> None:
        if self.street_offset_mm <= self.street_width_mm / 2.0:
            raise ParamError("street_offset must clear half the street width")
        if self.shop_bays < 3 or self.shop_storeys < 1:
            raise ParamError("a commercial street needs >= 3 bays and >= 1 storey")
        if self.res_blocks_per_side < 1 or self.res_storeys < 2:
            raise ParamError("residential blocks need >= 1 per side and >= 2 storeys")
        if self.res_offset_mm <= self.street_offset_mm + self.shop_depth_mm:
            raise ParamError("residential blocks would sit inside the shop row")
        if self.skywalk_z_mm > self.levels_hint:
            raise ParamError("skywalk must not rise above the commercial roof")
        if self.sunken_depth_mm <= 0 or self.sunken_len_mm <= self.sunken_wid_mm:
            raise ParamError("sunken court must be a positive, elongated void")
        if self.bus_bays < 1 or self.bus_bay_wid_mm <= 0:
            raise ParamError("bus terminal needs at least one bay")
        if self.trees < 1:
            raise ParamError("tree groves must not be empty")
        if not 0.0 < self.mix_target <= 1.0:
            raise ParamError("mix_target is an entropy index in (0, 1]")
        if not 0.0 <= self.green_target < 1.0:
            raise ParamError("green_target must be a ratio")
        if self.residents_per_floor_area_m2 <= 0 or self.jobs_per_floor_area_m2 <= 0:
            raise ParamError("per-capita floor areas must be positive")

    #: commercial roof level = two shop storeys; the skywalk must stay below it
    @property
    def levels_hint(self) -> float:
        return self.shop_storeys * self.shop_storey_h_mm

    # -- derived -----------------------------------------------------------
    @property
    def shop_length_mm(self) -> float:
        return self.shop_bays * self.shop_bay_mm

    @property
    def shop_bars(self) -> int:
        """Two sides of the street times two rows of shops."""
        return 4

    @property
    def shop_floor_area_m2(self) -> float:
        return (self.shop_bars * self.shop_length_mm * self.shop_depth_mm
                * self.shop_storeys / 1e6)

    @property
    def shop_footprint_m2(self) -> float:
        return self.shop_bars * self.shop_length_mm * self.shop_depth_mm / 1e6

    @property
    def res_blocks(self) -> int:
        return 2 * self.res_blocks_per_side

    @property
    def res_length_mm(self) -> float:
        return (self.res_blocks_per_side * self.res_block_len_mm
                + (self.res_blocks_per_side - 1) * self.res_block_gap_mm)

    @property
    def res_floor_area_m2(self) -> float:
        return (self.res_blocks * self.res_block_len_mm * self.res_block_depth_mm
                * self.res_storeys / 1e6)

    @property
    def res_footprint_m2(self) -> float:
        return self.res_blocks * self.res_block_len_mm * self.res_block_depth_mm / 1e6

    @property
    def residents(self) -> float:
        return self.res_floor_area_m2 / self.residents_per_floor_area_m2

    @property
    def jobs(self) -> float:
        return self.shop_floor_area_m2 / self.jobs_per_floor_area_m2

    @property
    def roof_garden_m2(self) -> float:
        return self.shop_footprint_m2 + self.res_footprint_m2

    @property
    def eco_m2(self) -> float:
        """Green land: the two belts plus roof greening credited at 30 %."""
        ground = 2.0 * self.res_length_mm * self.green_depth_mm / 1e6
        return ground + 0.3 * self.roof_garden_m2

    @property
    def site_half_x_mm(self) -> float:
        return max(self.shop_length_mm / 2.0, self.res_length_mm / 2.0,
                   abs(self.bike_centre_x_mm) + self.bike_hub_len_mm / 2.0,
                   self.bus_centre_x_mm + self.bus_canopy_len_mm / 2.0)

    @property
    def site_half_y_mm(self) -> float:
        return self.res_offset_mm + self.res_block_depth_mm + 7_000.0

    @property
    def site_area_m2(self) -> float:
        return (2.0 * self.site_half_x_mm) * (2.0 * self.site_half_y_mm) / 1e6


@dataclass(frozen=True)
class SceneParams:
    """交通场景要素（A-14）：行人、乘客、车辆、动物与路面标线。

    这些不是"配景"：每一类都对应仿真里的一个智能体族，尺寸决定了几何体积，
    体积乘以当量密度得到质量，质量进入碳排与结构统计。行人按 70 kg、小汽车
    按 1.5 t、公交车按 12 t 反算，因此模型质量表里能读出"街上有人"。
    """

    pedestrians: int = 30
    passengers: int = 16
    buses: int = 4
    cars: int = 6
    cyclists: int = 2
    dogs: int = 3
    birds: int = 6

    person_h_mm: float = 1_700.0
    person_d_mm: float = 380.0
    passenger_h_mm: float = 1_650.0

    car_l_mm: float = 4_800.0
    car_w_mm: float = 1_900.0
    car_h_mm: float = 1_480.0
    bus_l_mm: float = 12_000.0
    bus_w_mm: float = 2_550.0
    bus_h_mm: float = 3_200.0
    bike_l_mm: float = 1_750.0
    bike_h_mm: float = 1_050.0

    dog_l_mm: float = 900.0
    dog_w_mm: float = 330.0
    dog_h_mm: float = 640.0
    bird_span_mm: float = 720.0
    bird_z_mm: float = 8_500.0

    zebra_w_mm: float = 4_000.0
    stop_line_w_mm: float = 300.0

    def __post_init__(self) -> None:
        for name in ("pedestrians", "passengers", "buses", "cars", "dogs", "birds"):
            if getattr(self, name) < 0:
                raise ParamError(f"scene.{name} must not be negative")
        if self.pedestrians + self.passengers < 1:
            raise ParamError("a station scene needs at least one person")
        if min(self.person_h_mm, self.car_l_mm, self.bus_l_mm,
               self.dog_l_mm, self.bird_span_mm) <= 0:
            raise ParamError("scene dimensions must be positive")
        if not 1_000.0 <= self.zebra_w_mm <= 8_000.0:
            raise ParamError("zebra width outside 1..8 m")


@dataclass(frozen=True)
class SimParams:
    """动态仿真设计基准：发车率、信号配时、行为阈值与验收指标。

    参数全部是交通工程里可以查到、也可以被现场观测替换的量：需求用 pcu/h，
    信号用秒，行为用 m/s 与 m/s²。仿真步长 0.5 s（IDM 的稳定区间），
    900 s 覆盖一个完整的客流高峰片段，随机种子固定 → 结果可复现。
    """

    duration_s: float = 900.0
    dt_s: float = 0.5
    seed: int = 20261230

    car_demand_vph: float = 480.0
    bus_demand_vph: float = 96.0
    pedestrian_demand_pph: float = 3_200.0

    desired_car_kmh: float = 24.0
    desired_bus_kmh: float = 18.0
    desired_bike_kmh: float = 15.0
    pedestrian_speed_mps: float = 1.25

    cycle_s: float = 45.0
    walk_s: float = 16.0
    yellow_s: float = 3.0
    crossing_clear_s: float = 4.0

    # IDM 参数（Treiber & Kesting 2013 的舒适取值）
    idm_accel_mps2: float = 1.20
    idm_decel_mps2: float = 2.00
    idm_emergency_mps2: float = 6.00
    idm_time_headway_s: float = 1.20
    idm_min_gap_mm: float = 2_000.0

    animal_flee_mm: float = 6_000.0
    animal_speed_mps: float = 4.20

    # 验收阈值
    delay_target_s: float = 35.0
    ped_wait_target_s: float = 25.0
    density_target_p_m2: float = 1.50
    conflict_target: int = 2
    animal_intrusion_target: int = 0

    def __post_init__(self) -> None:
        if self.dt_s <= 0.0 or self.duration_s < 60.0:
            raise ParamError("simulation needs dt > 0 and at least 60 s")
        if self.dt_s > 1.0:
            raise ParamError("dt above 1 s destabilises the IDM")
        if self.cycle_s <= self.walk_s + self.yellow_s:
            raise ParamError("signal cycle must contain walk + yellow")
        if self.walk_s < self.crossing_clear_s:
            raise ParamError("walk interval shorter than the clearance time")
        if min(self.car_demand_vph, self.bus_demand_vph,
               self.pedestrian_demand_pph) < 0.0:
            raise ParamError("demand must not be negative")
        if self.idm_accel_mps2 <= 0.0 or self.idm_decel_mps2 <= 0.0:
            raise ParamError("IDM accelerations must be positive")


@dataclass(frozen=True)
class ProjectParams:
    """Root parameter set; ``fingerprint`` identifies a build."""

    project_code: str = "MEGATRANSIT-ZJU-TP-01"
    project_name_zh: str = "格构通衢 · 巨构交通综合体"
    project_name_en: str = "Lattice Thoroughfare — Megastructure Transit Interchange"
    grid: GridParams = field(default_factory=GridParams)
    levels: LevelParams = field(default_factory=LevelParams)
    frame: FrameParams = field(default_factory=FrameParams)
    transit: TransitParams = field(default_factory=TransitParams)
    heritage: HeritageParams = field(default_factory=HeritageParams)
    aesthetic: AestheticParams = field(default_factory=AestheticParams)
    environment: EnvironmentParams = field(default_factory=EnvironmentParams)
    tod: TodParams = field(default_factory=TodParams)
    scene: SceneParams = field(default_factory=SceneParams)
    sim: SimParams = field(default_factory=SimParams)
    tolerance_class: str = "m"

    def __post_init__(self) -> None:
        if abs(self.aesthetic.ridge_z_mm - self.levels.roof_ridge) > 1e-6:
            raise ParamError(
                "aesthetic.ridge_z_mm must equal levels.roof_ridge "
                f"({self.aesthetic.ridge_z_mm:.0f} != {self.levels.roof_ridge:.0f})"
            )
        # -- TOD 与枢纽的几何咬合：广场、商铺、绿带依次向外，不得相互侵占 ----
        tod = self.tod
        if tod.street_offset_mm - tod.street_width_mm / 2.0 - tod.shop_depth_mm \
                <= self.grid.width_mm / 2.0 + tod.plaza_depth_mm:
            raise ParamError("commercial street overlaps the station forecourt")
        if tod.sunken_x_mm + tod.sunken_len_mm / 2.0 >= self.grid.length_mm / 2.0:
            raise ParamError("sunken court runs into the hall footprint")
        if tod.sunken_y_mm + tod.sunken_wid_mm / 2.0 > \
                self.grid.width_mm / 2.0 + tod.plaza_depth_mm:
            raise ParamError("sunken court exceeds the forecourt depth")
        if tod.bus_centre_x_mm - tod.bus_canopy_len_mm / 2.0 < self.grid.length_mm / 2.0:
            raise ParamError("bus terminal must sit clear of the hall and track throat")

    # -- derived -----------------------------------------------------------
    @property
    def gross_floor_area_m2(self) -> float:
        per_level = self.grid.length_mm * self.grid.width_mm / 1e6
        return per_level * 4 + self.grid.length_mm * self.grid.width_mm * 0.5 / 1e6

    @property
    def building_height_mm(self) -> float:
        return self.levels.roof_ridge

    # -- TOD derived -------------------------------------------------------
    @property
    def skywalk_length_mm(self) -> float:
        """Four hub-to-residential links plus the two long street decks."""
        cross = self.tod.res_offset_mm - self.grid.width_mm / 2.0
        return 4.0 * cross + 4.0 * self.tod.skywalk_half_len_mm

    @property
    def tod_floor_area_m2(self) -> float:
        """Covered TOD floor area: shops + housing + skywalk deck."""
        return (self.tod.shop_floor_area_m2 + self.tod.res_floor_area_m2
                + self.skywalk_length_mm * self.tod.skywalk_width_mm / 1e6)

    @property
    def site_area_m2(self) -> float:
        return self.tod.site_area_m2

    @property
    def population(self) -> float:
        return self.tod.residents + self.tod.jobs

    @property
    def density_p_ha(self) -> float:
        return self.population / (self.site_area_m2 / 10_000.0)

    @property
    def land_use_m2(self) -> dict[str, float]:
        """Land take per zone, m2 — the basis of the entropy mix index."""
        tod = self.tod
        plaza = (2.0 * self.grid.length_mm * tod.plaza_depth_mm / 1e6
                 - 4.0 * tod.sunken_len_mm * tod.sunken_wid_mm / 1e6)
        bus = tod.bus_canopy_len_mm * tod.bus_canopy_wid_mm / 1e6
        bike_lane = 2.0 * self.grid.length_mm * tod.bike_lane_w_mm / 1e6
        bike_hub = tod.bike_hub_len_mm * tod.bike_hub_depth_mm / 1e6
        return {
            "TRA": self.grid.length_mm * self.grid.width_mm / 1e6 + bus,
            "COM": tod.shop_footprint_m2,
            "RES": tod.res_footprint_m2,
            "PUB": plaza,
            "PED": self.skywalk_length_mm * tod.skywalk_width_mm / 1e6 + bike_lane + bike_hub,
            "ECO": tod.eco_m2,
        }

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["derived"] = {
            "length_mm": self.grid.length_mm,
            "width_mm": self.grid.width_mm,
            "height_mm": self.building_height_mm,
            "gross_floor_area_m2": round(self.gross_floor_area_m2, 1),
            "cai_mm": self.heritage.cai_mm,
            "total_height_mm": self.aesthetic.total_height_mm,
            "skywalk_length_mm": round(self.skywalk_length_mm, 1),
            "tod_floor_area_m2": round(self.tod_floor_area_m2, 1),
            "site_area_m2": round(self.site_area_m2, 1),
            "population": round(self.population, 1),
            "scene_agents": {
                "pedestrians": self.scene.pedestrians,
                "passengers": self.scene.passengers,
                "vehicles": self.scene.buses + self.scene.cars + self.scene.cyclists,
                "animals": self.scene.dogs + self.scene.birds,
            },
            "simulation": {
                "duration_s": self.sim.duration_s,
                "dt_s": self.sim.dt_s,
                "seed": self.sim.seed,
            },
            "model_version": MODEL_VERSION,
        }
        return data

    def fingerprint(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProjectParams:
        data = {k: v for k, v in data.items() if k != "derived"}
        kwargs: dict[str, Any] = {}
        for key, sub in (
            ("grid", GridParams),
            ("levels", LevelParams),
            ("frame", FrameParams),
            ("transit", TransitParams),
            ("heritage", HeritageParams),
            ("aesthetic", AestheticParams),
            ("environment", EnvironmentParams),
            ("tod", TodParams),
            ("scene", SceneParams),
            ("sim", SimParams),
        ):
            if key in data:
                payload = dict(data[key])
                if key == "heritage" and "palette" in payload:
                    payload["palette"] = tuple(payload["palette"])
                kwargs[key] = sub(**payload)
        for scalar in ("project_code", "project_name_zh", "project_name_en",
                       "tolerance_class"):
            if scalar in data:
                kwargs[scalar] = data[scalar]
        return cls(**kwargs)


def load_params(path: str | None = None) -> ProjectParams:
    """Load parameters from JSON, or return the validated baseline."""
    if path is None:
        return ProjectParams()
    with open(path, encoding="utf-8") as handle:
        return ProjectParams.from_dict(json.load(handle))


def variant(**overrides: Any) -> ProjectParams:
    """Derive a variant parameter set (used by tests and design options)."""
    return replace(ProjectParams(), **overrides)
