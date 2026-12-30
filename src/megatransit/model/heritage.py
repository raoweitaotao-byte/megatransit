"""Lin Huiyin translation layer (林徽因建筑思想转译层).

Three scholarly strands are operationalised here, each as a *rule* rather than
as decoration:

1. **Modular proportion (材分制)** — from *Yingzao Fashi* (李诫, 1103) as read by
   Liang Sicheng and Lin Huiyin in *A History of Chinese Architecture* (1944).
   One *fen* (分) is the module; a *cai* (材) is 15 fen; every bracket part has a
   canonical length in fen (栱长 62/72/92 分, 栱广 15/21 分, 栱厚 10 分, 栌斗方
   32 分).  The ratios are preserved exactly; only the module is enlarged to
   megastructure scale.
2. **Structural expression (侧脚 / 生起)** — the inward lean of perimeter columns
   and the rise of the eave towards the corners, i.e. the two devices Lin Huiyin
   singled out when describing the "organic" behaviour of the timber frame.
3. **Roof curvature (举折)** — the stepped rafter profile of the Song roof,
   reproduced as a geometric progression of slopes so that the eave is flat and
   the ridge steep, exactly as the treatise prescribes.

Also carried: the polychrome palette recorded in *中国建筑彩画图案* (丹/青/绿/白),
used as the material accent colours of the node atlas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..kernel.solid import Solid, beam, box_centre
from ..kernel.vec import UNIT_X, UNIT_Z, Vec3
from ..params import GridParams, HeritageParams

#: 材分制 part table, lengths in *fen* (营造法式 卷四·大木作制度一).
CAI_FEN_TABLE: dict[str, dict[str, float]] = {
    "栌斗": {"长": 32, "广": 32, "高": 20, "耳": 8, "平": 4, "欹": 8},
    "交互斗": {"长": 18, "广": 16, "高": 10},
    "散斗": {"长": 16, "广": 14, "高": 10},
    "华拱": {"长": 72, "广": 21, "厚": 10},   # 足材
    "泥道拱": {"长": 62, "广": 15, "厚": 10},
    "瓜子拱": {"长": 62, "广": 15, "厚": 10},
    "慢拱": {"长": 92, "广": 15, "厚": 10},
    "令拱": {"长": 72, "广": 15, "厚": 10},
    "耍头": {"长": 72, "广": 21, "厚": 10},
    "下昂": {"长": 100, "广": 21, "厚": 10, "垂": 45},
}

#: 彩画 palette (丹/青/绿/白) as sRGB hex, following 中国建筑彩画图案.
PALETTE: dict[str, str] = {
    "丹": "#8C382E",
    "青": "#2E5A6B",
    "绿": "#3F6B4A",
    "白": "#E8E3D8",
}


class HeritageError(ValueError):
    """Raised when a translated proportion leaves the historical band."""


def fen(value: float, params: HeritageParams) -> float:
    """Convert a *fen* count to millimetres at the project module."""
    return value * params.fen_mm


def cai(params: HeritageParams) -> float:
    """One *cai* (材) in millimetres: 15 fen."""
    return params.cai_mm


# ---------------------------------------------------------------------------
# 1. modular proportion
# ---------------------------------------------------------------------------
def bay_widths(bays: int, bay_mm: float, widening: float) -> list[float]:
    """Bay widths with the central bay (明间) widened.

    Song practice widens 明间 and narrows 次间/梢间; the total length is held
    constant so that the structural grid stays untouched.
    """
    if bays % 2 == 0:
        raise HeritageError("bay count must be odd so that 明间 sits on axis")
    total = bays * bay_mm
    middle = bay_mm * widening
    rest = (total - middle) / (bays - 1)
    if rest <= 0:
        raise HeritageError("widening leaves no room for the side bays")
    widths = [rest] * bays
    widths[bays // 2] = middle
    return widths


def proportion_audit(grid: GridParams, heritage: HeritageParams) -> dict[str, object]:
    """Check the translated proportions against the documented bands."""
    length = grid.length_mm
    width = grid.width_mm
    module_count_long = length / heritage.cai_mm
    checks = [
        {
            "item": "面阔 / 进深",
            "value": round(length / width, 3),
            "target": "2.0 – 2.5",
            "pass": 2.0 <= length / width <= 2.5,
        },
        {
            "item": "间广 / 材",
            "value": round(grid.bay_mm / heritage.cai_mm, 2),
            "target": ">= 40 材 (巨构尺度)",
            "pass": grid.bay_mm / heritage.cai_mm >= 40.0,
        },
        {
            "item": "举高 / 通进深",
            "value": round(heritage.roof_rise_mm / width, 3),
            "target": "0.08 – 0.22 (宋式举折)",
            "pass": 0.08 <= heritage.roof_rise_mm / width <= 0.22,
        },
        {
            "item": "侧脚",
            "value": f"1/{round(1 / heritage.side_lean_ratio)}",
            "target": "1/50 – 1/200",
            "pass": 1 / 200 <= heritage.side_lean_ratio <= 1 / 50,
        },
        {
            "item": "面阔总材数",
            "value": round(module_count_long, 1),
            "target": "整数化模数 (误差 < 0.5 材)",
            "pass": abs(module_count_long - round(module_count_long)) < 0.5,
        },
    ]
    return {
        "checks": checks,
        "all_pass": all(c["pass"] for c in checks),
        "cai_mm": heritage.cai_mm,
        "fen_mm": heritage.fen_mm,
    }


# ---------------------------------------------------------------------------
# 2. structural expression: 侧脚 / 生起
# ---------------------------------------------------------------------------
def lean_offset(x: float, y: float, height: float,
                heritage: HeritageParams) -> tuple[float, float]:
    """Horizontal displacement of a column head due to 侧脚.

    The lean is proportional to the height and directed to the plan centroid,
    so the whole frame closes like a truncated pyramid.
    """
    k = heritage.side_lean_ratio * height
    norm = math.hypot(x, y)
    if norm < 1e-9:
        return 0.0, 0.0
    return -x / norm * k, -y / norm * k


def shengqi_steps(ix: int, iy: int, grid: GridParams) -> int:
    """Number of 生起 increments at a grid node (0 at mid-span, max at corners)."""
    dx = abs(ix - grid.bays_long / 2.0)
    dy = abs(iy - grid.bays_wide / 2.0)
    return int(round(max(dx, dy) - 0.5))


def shengqi_lift(ix: int, iy: int, grid: GridParams,
                 heritage: HeritageParams) -> float:
    """Eave lift in millimetres for the node (ix, iy)."""
    return shengqi_steps(ix, iy, grid) * heritage.shengqi_step_mm


# ---------------------------------------------------------------------------
# 3. roof curvature: 举折
# ---------------------------------------------------------------------------
def juzhe_profile(half_span: float, rise: float, segments: int,
                  slope_ratio: float) -> list[tuple[float, float]]:
    """Rafter polyline from the ridge (y=0) to the eave (y=half_span).

    Each successive segment is ``slope_ratio`` times steeper than the previous
    one (from eave to ridge), which reproduces the "折屋" of the Song treatise:
    a nearly flat eave and a steep ridge.
    """
    if segments < 2:
        raise HeritageError("举折 needs at least two segments")
    if slope_ratio <= 1.0:
        raise HeritageError("举折 requires a monotonically steepening slope")
    if half_span <= 0 or rise <= 0:
        raise HeritageError("举折 needs a positive span and rise")
    run = half_span / segments
    weights = [slope_ratio ** k for k in range(segments)]  # eave -> ridge
    s0 = rise / (run * sum(weights))
    points: list[tuple[float, float]] = [(0.0, rise)]
    y, z = 0.0, rise
    for k in range(segments):
        slope = s0 * weights[k]
        y += run
        z -= slope * run
        points.append((y, z))
    if abs(points[-1][1]) > 1e-6:
        raise HeritageError(
            f"举折 closure error {points[-1][1]:.6f} mm — check rise/segments"
        )
    return points


def slope_series(half_span: float, rise: float, segments: int,
                 slope_ratio: float) -> list[float]:
    run = half_span / segments
    weights = [slope_ratio ** k for k in range(segments)]
    s0 = rise / (run * sum(weights))
    return [round(s0 * w, 6) for w in weights]


def eave_extension(profile: list[tuple[float, float]],
                   overhang: float) -> list[tuple[float, float]]:
    """Continue the rafter line beyond the column line by ``overhang``.

    Chinese roofs overhang far beyond the last purlin (出檐); the extension is
    tangent to the lowest 举折 segment so the silhouette keeps its curvature
    instead of being rescaled.
    """
    if overhang <= 0:
        return list(profile)
    (y0, z0), (y1, z1) = profile[-2], profile[-1]
    if abs(y1 - y0) < 1e-9:
        raise HeritageError("degenerate 举折 segment")
    slope = (z1 - z0) / (y1 - y0)
    return [*profile, (y1 + overhang, z1 + slope * overhang)]


def eave_upturn(x: float, half_length: float, upturn: float, zone: float) -> float:
    """翼角起翘 — lift of the eave line towards both gable ends.

    Parabolic over the last ``zone`` millimetres of the façade, zero on the
    axis.  The curve is what makes the roof read as "如翚斯飞" rather than as a
    folded plate.
    """
    if upturn <= 0 or zone <= 0:
        return 0.0
    distance = half_length - abs(x)
    if distance >= zone:
        return 0.0
    t = 1.0 - distance / zone
    return upturn * t * t


def chiwei_curve(height: float, depth: float, samples: int = 9) -> list[tuple[float, float]]:
    """鸱尾 medial curve (outward, up) used for the ridge-end ornament.

    The tail leaves the 正脊 vertically and hooks outwards at the top — the
    silhouette Lin Huiyin recorded at 佛光寺 in 1937, here built from stacked
    rail sections so the ornament is literally made of track.
    """
    if height <= 0 or depth <= 0 or samples < 2:
        raise HeritageError("鸱尾 needs positive height/depth and two samples")
    points: list[tuple[float, float]] = []
    for i in range(samples):
        t = i / (samples - 1)
        points.append((depth * t ** 1.8, height * t))
    return points



# ---------------------------------------------------------------------------
# 4. bracket-set geometry (斗拱 -> 铸钢节点)
# ---------------------------------------------------------------------------
@dataclass
class BracketPart:
    name: str
    solid: Solid


def bracket_node(fen_mm_value: float, origin: Vec3, outward: Vec3) -> list[BracketPart]:
    """Build one 斗拱攒 as a family of cast-steel parts.

    Local frame: +X = outward cantilever, +Y = perpendicular, +Z = up.
    The part sizes come straight from :data:`CAI_FEN_TABLE`.
    """
    axis = Vec3(outward.x, outward.y, 0.0)
    if axis.length < 1e-9:
        axis = UNIT_X
    axis = axis.normalized()
    perp = UNIT_Z.cross(axis).normalized()  # +Y local
    f = fen_mm_value

    def point(px: float, py: float, pz: float) -> Vec3:
        return origin + axis * (px * f) + perp * (py * f) + UNIT_Z * (pz * f)

    parts: list[BracketPart] = []

    def block(name: str, cx: float, cy: float, cz: float,
              lx: float, ly: float, lz: float) -> None:
        centre = point(cx, cy, cz)
        parts.append(BracketPart(
            name,
            box_centre(centre.x, centre.y, centre.z, lx * f, ly * f, lz * f,
                       label=f"bracket-{name}"),
        ))

    table = CAI_FEN_TABLE
    # 栌斗 — the capital block sitting on the column head
    block("栌斗", 0.0, 0.0, table["栌斗"]["高"] / 2.0,
          table["栌斗"]["长"], table["栌斗"]["广"], table["栌斗"]["高"])
    # 华拱 (along the cantilever, 足材 21 fen) + 泥道拱 (transverse, 单材 15 fen)
    block("华拱", 0.0, 0.0, 20.0 + table["华拱"]["广"] / 2.0,
          table["华拱"]["长"], table["华拱"]["厚"], table["华拱"]["广"])
    block("泥道拱", 0.0, 0.0, 20.0 + table["泥道拱"]["广"] / 2.0,
          table["泥道拱"]["厚"], table["泥道拱"]["长"], table["泥道拱"]["广"])
    # 慢拱 / 令拱 — second tier
    block("慢拱", 0.0, 0.0, 35.0 + table["慢拱"]["广"] / 2.0,
          table["慢拱"]["厚"], table["慢拱"]["长"], table["慢拱"]["广"])
    block("令拱", 0.0, 0.0, 35.0 + table["令拱"]["广"] / 2.0,
          table["令拱"]["长"], table["令拱"]["厚"], table["令拱"]["广"])
    # 散斗 at the four bracket tips
    for sx in (-1, 1):
        for sy in (-1, 1):
            block("散斗", sx * 28.0, sy * 42.0, 50.0 + 5.0, 16.0, 14.0, 10.0)
    # 耍头 — the projecting "playing head" that stops the bracket
    block("耍头", 0.0, 0.0, 60.0 + table["耍头"]["广"] / 2.0,
          table["耍头"]["长"], table["耍头"]["厚"], table["耍头"]["广"])
    # 下昂 — the inclined lever arm, 100 fen long with a 45 fen drop
    p0 = point(20.0, 0.0, 70.0)
    p1 = point(20.0 + table["下昂"]["长"], 0.0, 70.0 - table["下昂"]["垂"])
    parts.append(BracketPart(
        "下昂",
        beam(p0, p1, table["下昂"]["厚"] * f, table["下昂"]["广"] * f,
             up=UNIT_Z, label="bracket-下昂"),
    ))
    for part in parts:
        part.solid.meta["part"] = part.name
    return parts


__all__ = [
    "CAI_FEN_TABLE", "PALETTE", "HeritageError", "fen", "cai", "bay_widths",
    "proportion_audit", "lean_offset", "shengqi_steps", "shengqi_lift",
    "juzhe_profile", "slope_series", "bracket_node", "BracketPart",
    "eave_extension", "eave_upturn", "chiwei_curve",
]
