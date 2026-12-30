"""Material library.

Values are declared as *design values* with their source.  Nothing in the
project invents a number without a traceable reference: mass, thermal and
carbon calculations all read from this single table, so re-declaring a material
propagates consistently to structure, envelope, acoustics and LCA.

Density affects mass [kg/m3]; ``lambda_w_mk`` affects U-values [W/(m K)];
``gwp_kg_per_kg`` is A1-A3 embodied carbon [kgCO2e/kg] (Environmental Product
Declaration style, worldsteel / ICE database averages, to be replaced by
project-specific EPDs in a real execution).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    key: str
    name_zh: str
    name_en: str
    category: str
    density_kg_m3: float
    lambda_w_mk: float
    gwp_kg_per_kg: float
    rgb: tuple[float, float, float]
    hex: str
    standard: str
    note: str = ""

    def mass_per_m2_kg(self, thickness_mm: float) -> float:
        """Mass of a 1 m2 sheet of ``thickness_mm`` in kg."""
        return self.density_kg_m3 * (thickness_mm / 1000.0)


MATERIALS: dict[str, Material] = {
    "S355": Material(
        key="S355",
        name_zh="S355J2 结构钢板",
        name_en="S355J2 structural steel plate",
        category="steel",
        density_kg_m3=7850.0,
        lambda_w_mk=50.0,
        gwp_kg_per_kg=1.55,
        rgb=(0.62, 0.64, 0.67),
        hex="#9EA3AB",
        standard="EN 10025-2",
        note="巨构主框架、桁架、吊杆",
    ),
    "G20Mn5": Material(
        key="G20Mn5",
        name_zh="G20Mn5 铸钢节点",
        name_en="G20Mn5 cast steel node",
        category="steel",
        density_kg_m3=7850.0,
        lambda_w_mk=48.0,
        gwp_kg_per_kg=2.10,
        rgb=(0.45, 0.47, 0.50),
        hex="#73787F",
        standard="EN 10340",
        note="斗拱转译铸钢节点 N-03",
    ),
    "C40": Material(
        key="C40",
        name_zh="C40/50 高性能混凝土",
        name_en="C40/50 high-performance concrete",
        category="concrete",
        density_kg_m3=2500.0,
        lambda_w_mk=1.70,
        gwp_kg_per_kg=0.135,
        rgb=(0.76, 0.75, 0.72),
        hex="#C2BFB7",
        standard="EN 206",
        note="核心筒、组合楼板",
    ),
    "C30": Material(
        key="C30",
        name_zh="C30/37 站台混凝土",
        name_en="C30/37 platform concrete",
        category="concrete",
        density_kg_m3=2450.0,
        lambda_w_mk=1.65,
        gwp_kg_per_kg=0.128,
        rgb=(0.70, 0.69, 0.66),
        hex="#B3B0A8",
        standard="EN 206",
    ),
    "GL28h": Material(
        key="GL28h",
        name_zh="GL28h 胶合木",
        name_en="GL28h glued laminated timber",
        category="timber",
        density_kg_m3=500.0,
        lambda_w_mk=0.13,
        gwp_kg_per_kg=0.26,
        rgb=(0.78, 0.63, 0.42),
        hex="#C7A16B",
        standard="EN 14080",
        note="屋面次结构，生物基碳汇已计入 A1-A3 净值",
    ),
    "GLASS": Material(
        key="GLASS",
        name_zh="超白三玻两腔幕墙玻璃",
        name_en="Low-iron triple glazing",
        category="glass",
        density_kg_m3=2500.0,
        lambda_w_mk=0.90,
        gwp_kg_per_kg=1.30,
        rgb=(0.58, 0.72, 0.78),
        hex="#94B8C7",
        standard="EN 1279-5",
        note="U_g = 1.4 W/(m2K)",
    ),
    "ROOF": Material(
        key="ROOF",
        name_zh="铝镁锰复合保温屋面板 250 mm",
        name_en="Insulated aluminium roof cassette 250 mm",
        category="envelope",
        density_kg_m3=135.0,
        lambda_w_mk=0.045,
        gwp_kg_per_kg=0.78,
        rgb=(0.34, 0.37, 0.41),
        hex="#858C94",
        standard="EN 508-2 / EN 14509",
        note="等效体积密度，含 0.9 mm 铝镁锰面板 + 岩棉芯 + 底板；U = 0.19 W/(m2K)",
    ),
    "ALU": Material(
        key="ALU",
        name_zh="6063-T6 铝型材",
        name_en="6063-T6 extruded aluminium",
        category="metal",
        density_kg_m3=2700.0,
        lambda_w_mk=200.0,
        gwp_kg_per_kg=8.20,
        rgb=(0.72, 0.73, 0.75),
        hex="#B8BAC0",
        standard="EN 755-2",
        note="幕墙龙骨与遮阳构件",
    ),
    "ETFE": Material(
        key="ETFE",
        name_zh="ETFE 气枕膜",
        name_en="ETFE cushion foil",
        category="membrane",
        density_kg_m3=1750.0,
        lambda_w_mk=0.24,
        gwp_kg_per_kg=5.00,
        rgb=(0.80, 0.86, 0.88),
        hex="#CCDBE0",
        standard="ETFE foil, 250 µm",
    ),
    "STONE": Material(
        key="STONE",
        name_zh="花岗岩铺装",
        name_en="Granite paving",
        category="finish",
        density_kg_m3=2700.0,
        lambda_w_mk=2.80,
        gwp_kg_per_kg=0.35,
        rgb=(0.66, 0.64, 0.61),
        hex="#A8A399",
        standard="EN 1467",
    ),
    "RAIL": Material(
        key="RAIL",
        name_zh="U71Mn 钢轨",
        name_en="U71Mn rail steel",
        category="steel",
        density_kg_m3=7850.0,
        lambda_w_mk=50.0,
        gwp_kg_per_kg=1.80,
        rgb=(0.50, 0.51, 0.53),
        hex="#808387",
        standard="TB/T 2344",
    ),
    "PAINT": Material(
        key="PAINT",
        name_zh="彩画保护涂层（丹/青/绿）",
        name_en="Polychrome protective coating (dan/qing/lü)",
        category="coating",
        density_kg_m3=1400.0,
        lambda_w_mk=0.20,
        gwp_kg_per_kg=2.80,
        rgb=(0.55, 0.22, 0.18),
        hex="#8C382E",
        standard="EN 1504-2",
        note="对应林徽因《中国建筑彩画图案》所录丹青绿三色",
    ),
    "WATER": Material(
        key="WATER",
        name_zh="雨水花园蓄水面",
        name_en="Rain-garden water surface",
        category="water",
        density_kg_m3=1000.0,
        lambda_w_mk=0.60,
        gwp_kg_per_kg=0.001,
        rgb=(0.34, 0.53, 0.62),
        hex="#57879E",
        standard="GB 50400 / 海绵城市",
        note="下沉庭院与生物滞留带，调蓄容积按 24 h 降雨计",
    ),
    "FOLIAGE": Material(
        key="FOLIAGE",
        name_zh="乔木冠层",
        name_en="Tree canopy (vegetation)",
        category="vegetation",
        density_kg_m3=80.0,
        lambda_w_mk=0.10,
        gwp_kg_per_kg=0.02,
        rgb=(0.36, 0.52, 0.32),
        hex="#5C8552",
        standard="CJJ 75-97",
        note="按树冠体积折算的生物量，仅用于质量与遮荫面积统计",
    ),
    "FIGURE": Material(
        key="FIGURE",
        name_zh="行人 / 乘客（当量体）",
        name_en="Pedestrian / passenger proxy",
        category="people",
        density_kg_m3=430.0,
        lambda_w_mk=0.35,
        gwp_kg_per_kg=0.45,
        rgb=(0.55, 0.44, 0.38),
        hex="#8C7061",
        standard="ISO 7250 人体尺度",
        note="0.19 m³ 当量体 × 185 kg/m³ ≈ 70 kg/人，仅用于场景与质量统计",
    ),
    "VEHICLE": Material(
        key="VEHICLE",
        name_zh="车辆（公交 / 小汽车当量）",
        name_en="Vehicle proxy",
        category="vehicle",
        density_kg_m3=120.0,
        lambda_w_mk=0.50,
        gwp_kg_per_kg=0.90,
        rgb=(0.29, 0.33, 0.40),
        hex="#4A5466",
        standard="GB 1589 车辆外廓尺寸",
        note="按外形体积折减的当量密度，公交车约 12 t、小汽车约 1.5 t",
    ),
    "ANIMAL": Material(
        key="ANIMAL",
        name_zh="动物（犬 / 鸟当量）",
        name_en="Animal proxy",
        category="animal",
        density_kg_m3=210.0,
        lambda_w_mk=0.30,
        gwp_kg_per_kg=0.10,
        rgb=(0.42, 0.32, 0.25),
        hex="#6B5240",
        standard="—",
        note="场景生物量，仅用于仿真与视觉，不参与结构校核",
    ),
    "MARKING": Material(
        key="MARKING",
        name_zh="路面标线（热熔反光）",
        name_en="Road marking (thermoplastic)",
        category="coating",
        density_kg_m3=1900.0,
        lambda_w_mk=0.40,
        gwp_kg_per_kg=2.40,
        rgb=(0.94, 0.93, 0.88),
        hex="#F0EDE0",
        standard="GB 5768.3 / JT/T 280",
        note="斑马线与停止线，20 mm 厚热熔标线",
    ),
}


def get(key: str) -> Material:
    try:
        return MATERIALS[key]
    except KeyError as exc:
        raise KeyError(f"unknown material {key!r}; known: {sorted(MATERIALS)}") from exc


def by_category(category: str) -> list[Material]:
    return [m for m in MATERIALS.values() if m.category == category]


def density(key: str) -> float:
    return get(key).density_kg_m3


def gwp(key: str) -> float:
    return get(key).gwp_kg_per_kg


__all__ = ["Material", "MATERIALS", "get", "by_category", "density", "gwp"]
