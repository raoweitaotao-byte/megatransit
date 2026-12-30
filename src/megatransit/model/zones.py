"""TOD 功能分区与色彩体系 — six zones, one coordinated palette.

色彩不是贴色：它把六个功能区块编码成一张可读的图。六个色样取同一明度区间
（约 0.55–0.80）与相近彩度，只在色相上拉开，因此从空中看是"一套系统里的六种
功能"，而不是六栋互不相干的建筑。渲染器按 :attr:`Element.zone` 取色，报告按
同一张表出图例，两处不会走样。

毛坯（raw-shell）原则同样落在数据上：分区构件只允许结构骨架材料，
:data:`ENCLOSING_MATERIALS` 里的实体围护（屋面舱板、幕墙玻璃）被排除在 TOD
构件之外，由 :func:`megatransit.verify.tod_audit` 反查模型质量占比，
防止"未完成装修"退化成实心体量。
"""

from __future__ import annotations

from dataclasses import dataclass

#: 禁止用于 TOD 街区的实体围护材料（会重新把体量做成封闭实体）
ENCLOSING_MATERIALS: frozenset[str] = frozenset({"ROOF", "GLASS"})


@dataclass(frozen=True, slots=True)
class Zone:
    """One functional district of the TOD ecosystem."""

    code: str
    name_zh: str
    name_en: str
    role_zh: str
    rgb: tuple[float, float, float]
    hex: str
    land_use_zh: str

    def tint(self, amount: float = 0.18) -> str:
        """Hex of the colour lightened towards white (report swatches)."""
        r = round((self.rgb[0] + (1.0 - self.rgb[0]) * amount) * 255)
        g = round((self.rgb[1] + (1.0 - self.rgb[1]) * amount) * 255)
        b = round((self.rgb[2] + (1.0 - self.rgb[2]) * amount) * 255)
        return f"#{r:02X}{g:02X}{b:02X}"

    def distance(self, other: Zone) -> float:
        """Euclidean RGB distance — used to audit palette separation."""
        return sum((a - b) ** 2 for a, b in zip(self.rgb, other.rgb, strict=True)) ** 0.5


#: zone order doubles as the legend order and the report table order
ZONES: dict[str, Zone] = {
    "TRA": Zone(
        code="TRA",
        name_zh="交通枢纽",
        name_en="Transit interchange",
        role_zh="站台、换乘大厅、公交首末站——生态的锚点",
        rgb=(0.26, 0.50, 0.58),
        hex="#428094",
        land_use_zh="铁路/公交用地",
    ),
    "COM": Zone(
        code="COM",
        name_zh="商业配套",
        name_en="Commercial frontage",
        role_zh="沿街两层商铺，首层骑楼、二层露台，全天候客流",
        rgb=(0.82, 0.66, 0.34),
        hex="#D1A857",
        land_use_zh="商业服务业用地",
    ),
    "RES": Zone(
        code="RES",
        name_zh="居住功能",
        name_en="Residential blocks",
        role_zh="十层板楼，底层架空，五分钟到站台",
        rgb=(0.66, 0.38, 0.34),
        hex="#A86157",
        land_use_zh="居住用地",
    ),
    "PUB": Zone(
        code="PUB",
        name_zh="公共空间",
        name_en="Public realm",
        role_zh="站前广场与下沉庭院，集散、停留、表演",
        rgb=(0.62, 0.68, 0.48),
        hex="#9EAD7A",
        land_use_zh="广场用地",
    ),
    "PED": Zone(
        code="PED",
        name_zh="慢行系统",
        name_en="Slow-mobility network",
        role_zh="二层连廊环、自行车道与车库，独立于机动车的连续路径",
        rgb=(0.90, 0.44, 0.24),
        hex="#E6703D",
        land_use_zh="慢行/道路用地",
    ),
    "ECO": Zone(
        code="ECO",
        name_zh="生态景观",
        name_en="Green infrastructure",
        role_zh="生态绿带、屋顶花园与雨水花园，承担雨洪与热岛调节",
        rgb=(0.34, 0.48, 0.36),
        hex="#577A5C",
        land_use_zh="绿地与广场用地",
    ),
}

#: all zone codes, in composition order
ZONE_ORDER: tuple[str, ...] = ("TRA", "COM", "RES", "PUB", "PED", "ECO")

#: zones that make up the TOD district (everything except the hub itself)
TOD_ZONES: tuple[str, ...] = ("COM", "RES", "PUB", "PED", "ECO", "TRA")

#: fast lookup used by the renderer hot loop
ZONE_RGB: dict[str, tuple[float, float, float]] = {c: ZONES[c].rgb for c in ZONE_ORDER}


def get(code: str) -> Zone:
    try:
        return ZONES[code]
    except KeyError as exc:
        raise KeyError(f"unknown zone {code!r}; known: {sorted(ZONES)}") from exc


def min_separation() -> tuple[float, str, str]:
    """Closest pair of zone colours — the palette's legibility floor."""
    best = (9.9, "", "")
    codes = list(ZONE_ORDER)
    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            d = ZONES[a].distance(ZONES[b])
            if d < best[0]:
                best = (d, a, b)
    return best


__all__ = [
    "Zone", "ZONES", "ZONE_ORDER", "TOD_ZONES", "ZONE_RGB",
    "ENCLOSING_MATERIALS", "get", "min_separation",
]
