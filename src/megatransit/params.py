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

MODEL_VERSION = "1.0.0"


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
    roof_eave: float = 36_000.0    # L4 檐口
    roof_ridge: float = 48_000.0   # 屋脊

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
    roof_rise_mm: float = 12_000.0       # 举高
    roof_segments: int = 6               # 折屋段数
    roof_slope_ratio: float = 1.25       # 相邻段斜率递增比 (举折)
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
    environment: EnvironmentParams = field(default_factory=EnvironmentParams)
    tolerance_class: str = "m"

    # -- derived -----------------------------------------------------------
    @property
    def gross_floor_area_m2(self) -> float:
        per_level = self.grid.length_mm * self.grid.width_mm / 1e6
        return per_level * 4 + self.grid.length_mm * self.grid.width_mm * 0.5 / 1e6

    @property
    def building_height_mm(self) -> float:
        return self.levels.roof_ridge

    # -- serialisation -----------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["derived"] = {
            "length_mm": self.grid.length_mm,
            "width_mm": self.grid.width_mm,
            "height_mm": self.building_height_mm,
            "gross_floor_area_m2": round(self.gross_floor_area_m2, 1),
            "cai_mm": self.heritage.cai_mm,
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
            ("environment", EnvironmentParams),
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
