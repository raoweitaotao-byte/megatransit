"""Perspective / orthographic SVG renderer for publication-grade illustrations.

设计意图
--------
同一份 B-rep 模型要同时承担两种表达：轴测与平面这类"技术图"，以及带透视、
空气透视与投影的"效果图"。本模块把两者压进同一条渲染管线：

    相机基 → 近平面裁剪 → 双光 + 半球环境明暗 → 空气透视插值
    → 画家算法排序 → SVG 多边形

只有标准库。为了在 5 000 个实体 / 12 万个面上跑得动，每个可见面被压成一个
tuple（不为每面构造对象），调色板按量化后的颜色值缓存字符串，实体级包围盒
先做屏幕面积与出画剔除；这样绝大部分面在进入排序之前就已经消失。

坐标约定：模型单位为 mm，+Z 向上；屏幕像素原点在左上角，+Y 向下。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from operator import itemgetter
from xml.sax.saxutils import escape

from ..kernel.vec import Vec3
from ..model import materials
from ..model.entity import Model
from ..model.zones import TOD_ZONES, ZONE_RGB

#: 主光方向（指向光源），从左上后方打过来，让屋顶受光、正立面进入阴影
LIGHT_KEY = Vec3(-0.52, 0.60, 0.74).normalized()
#: 补光方向（指向光源），从右前方低位打过来，避免暗面死黑
LIGHT_FILL = Vec3(0.74, -0.50, 0.22).normalized()


def sun_vector(azimuth_deg: float, elevation_deg: float) -> Vec3:
    """Unit vector towards the sun for a compass azimuth and altitude."""
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    return Vec3(math.cos(el) * math.cos(az),
                math.cos(el) * math.sin(az),
                math.sin(el)).normalized()


def fill_vector(key: Vec3) -> Vec3:
    """A low, opposite-side fill so shadowed faces never go to pure black."""
    return Vec3(-key.y, key.x, 0.22).normalized()

#: 玻璃与膜材以半透明绘制，让内部结构读得出来
TRANSLUCENT = {"GLASS": 0.42, "ETFE": 0.46}

#: TOD 街区的"毛坯"洗白基色：向这个颜色混合，让骨架读起来轻而透
WASH_RGB = (0.93, 0.92, 0.88)

#: 明暗系数（每通道）：环境项托底，主光项拉开受光/背光反差
_AMB = (0.395, 0.400, 0.420)
_KEY = (0.780, 0.745, 0.670)
_FILL = (0.235, 0.265, 0.330)
_HEMI = (0.105, 0.115, 0.135)

_LO, _HI = 0.045, 0.965
_INF = float("inf")
_LEVEL_ORDER = ("L0", "L1", "L2", "L3", "L4")

#: 量化后的颜色字符串缓存，键是 18 bit 的整数颜色
_PALETTE: dict[int, str] = {}
_DEPTH = itemgetter(0)


class RenderError(ValueError):
    """Raised when a view cannot produce any geometry."""


# ---------------------------------------------------------------------------
# cameras
# ---------------------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Camera:
    """Perspective camera: ``eye`` looks at ``target`` with a vertical FOV."""

    eye: Vec3
    target: Vec3
    fov_deg: float = 54.0
    near_mm: float = 250.0
    up_hint: Vec3 = Vec3(0.0, 0.0, 1.0)

    def distance(self) -> float:
        return (self.target - self.eye).length


@dataclass(frozen=True, slots=True)
class OrthoCamera:
    """Parallel projection described by azimuth / elevation (technical views)."""

    azimuth_deg: float = 38.0
    elevation_deg: float = 26.0
    distance_mm: float = 1.5e6

    def direction(self) -> Vec3:
        """Unit vector from the target towards the eye."""
        az = math.radians(self.azimuth_deg)
        el = math.radians(self.elevation_deg)
        return Vec3(math.cos(el) * math.cos(az),
                    math.cos(el) * math.sin(az),
                    math.sin(el))


@dataclass(frozen=True, slots=True)
class Look:
    """Colour and atmosphere of a view; shared by every helper."""

    background: str = "#F5F2EC"
    sky_top: str = "#5E7FA6"
    sky_mid: str = "#A9C0CE"
    sky_horizon: str = "#F2E3C8"
    ground_horizon: str = "#E4D8BF"
    ground_far: str = "#C6BEA9"
    ground_near: str = "#7E7868"
    horizon_line: str = "#D8CEB9"
    shadow_fill: str = "#25303B"
    shadow_opacity: float = 0.22
    #: 太阳方位 / 高度角（度）：决定主光方向、阴影长度与天空辉光
    sun_azimuth_deg: float = 128.0
    sun_elevation_deg: float = 34.0
    #: 阴影柔化半径（px）与近地环境光遮蔽强度（0 = 关）
    shadow_soft_px: float = 6.0
    ambient_occlusion: float = 0.22
    #: 太阳辉光强度（0 = 不画）
    sun_glow: float = 0.40
    fog_rgb: tuple[float, float, float] = (0.900, 0.888, 0.855)
    fog_start_mm: float = 120_000.0
    fog_end_mm: float = 1_650_000.0
    fog_strength: float = 0.50
    line_px: float = 0.52
    sky: bool = True
    ground: bool = True
    vignette: float = 0.08
    #: 色调曲线（<1 提亮暗部；1.0 = 线性）
    tone_gamma: float = 0.80
    #: TOD 分区构件的透明度与"毛坯洗白"量（1.0 = 完全实色）
    zone_alpha: float = 0.82
    zone_wash: float = 0.10
    #: 把无分区构件强制当作某个功能区着色（分区平面图用）
    force_zone: str = ""

    def shrunk(self, **changes: object) -> Look:
        """Copy with a few fields replaced (view variants)."""
        return replace(self, **changes)  # type: ignore[arg-type]


#: 技术图用的"纸面"外观：无天空、无雾、细线
TECHNICAL = Look(background="#FFFFFF", sky=False, ground=False,
                 fog_strength=0.0, line_px=0.34, vignette=0.0,
                 shadow_opacity=0.0, zone_alpha=1.0, zone_wash=0.0)

#: 爆炸轴测：保留天空但把雾调弱，避免层叠关系被雾吃掉
EXPLODE_LOOK = Look(fog_strength=0.40, shadow_opacity=0.0, line_px=0.50,
                    zone_alpha=0.9, zone_wash=0.05)

#: 毛坯街区：更透明、更洗白、线更清楚——骨架读得出来，体量不压人
GHOST_LOOK = Look(zone_alpha=0.82, zone_wash=0.045, line_px=0.62,
                  fog_strength=0.34, shadow_opacity=0.12)

#: 功能分区平面：实色、无阴影，色彩即图例
ZONE_PLAN_LOOK = Look(background="#FFFFFF", sky=False, ground=False,
                      fog_strength=0.0, line_px=0.46, vignette=0.0,
                      shadow_opacity=0.0, zone_alpha=1.0, zone_wash=0.0,
                      force_zone="TRA")

#: 枢纽本体（用于把 TOD 从枢纽视角里排除）
HUB_ONLY: frozenset[str] = frozenset(TOD_ZONES)


@dataclass(frozen=True, slots=True)
class _View:
    """Precomputed camera basis + viewport, consumed by the hot loop."""

    right: Vec3
    up: Vec3
    fwd: Vec3
    eye: Vec3
    focal: float
    ortho: bool
    width: float
    height: float
    cx: float
    cy: float
    near: float


def _basis(fwd: Vec3, up_hint: Vec3) -> tuple[Vec3, Vec3]:
    hint = up_hint if abs(fwd.dot(up_hint)) < 0.9995 else Vec3(0.0, 1.0, 0.0)
    right = fwd.cross(hint).normalized()
    up = right.cross(fwd).normalized()
    return right, up


def _make_view(camera: Camera | OrthoCamera, box, width: float,
               height: float) -> _View:
    if isinstance(camera, Camera):
        fwd = (camera.target - camera.eye).normalized()
        right, up = _basis(fwd, camera.up_hint)
        focal = (height / 2.0) / math.tan(math.radians(camera.fov_deg) / 2.0)
        return _View(right, up, fwd, camera.eye, focal, False, width, height,
                     width / 2.0, height / 2.0, max(camera.near_mm, 1.0))
    forward = -camera.direction()
    right, up = _basis(forward, Vec3(0.0, 0.0, 1.0))
    eye = Vec3(*box.center) - forward * camera.distance_mm
    return _View(right, up, forward, eye, 0.0, True, width, height,
                 width / 2.0, height / 2.0, 0.0)


# ---------------------------------------------------------------------------
# colour
# ---------------------------------------------------------------------------
def _hex_of(r: float, g: float, b: float) -> str:
    """Quantised colour lookup (18 bit key, cached) — keeps formatting cheap."""
    rq = 0 if r <= 0.0 else (63 if r >= 1.0 else int(r * 63.0 + 0.5))
    gq = 0 if g <= 0.0 else (63 if g >= 1.0 else int(g * 63.0 + 0.5))
    bq = 0 if b <= 0.0 else (63 if b >= 1.0 else int(b * 63.0 + 0.5))
    key = (rq << 12) | (gq << 6) | bq
    value = _PALETTE.get(key)
    if value is None:
        if len(_PALETTE) > 40_000:
            _PALETTE.clear()
        value = (f"#{rq * 4 + (rq >> 4):02X}{gq * 4 + (gq >> 4):02X}"
                 f"{bq * 4 + (bq >> 4):02X}")
        _PALETTE[key] = value
    return value


def _clamp(v: float) -> float:
    return _LO if v < _LO else (_HI if v > _HI else v)


# ---------------------------------------------------------------------------
# geometry preparation
# ---------------------------------------------------------------------------
def _level_offsets(model: Model, gap_mm: float) -> dict[str, float]:
    """Exploded-view lift per level key; combined keys (``L0-L4``) stay put."""
    offsets: dict[str, float] = {}
    for element in model.elements:
        level = element.level
        if level in offsets:
            continue
        index = 0
        for i, name in enumerate(_LEVEL_ORDER):
            if name in level:
                index = i
                break
        offsets[level] = index * gap_mm
    return offsets


def _box_near(box, centre: Vec3, radius: float) -> bool:
    """True when the AABB comes within ``radius`` of ``centre``."""
    dx = 0.0
    if centre.x < box.xmin:
        dx = box.xmin - centre.x
    elif centre.x > box.xmax:
        dx = centre.x - box.xmax
    dy = 0.0
    if centre.y < box.ymin:
        dy = box.ymin - centre.y
    elif centre.y > box.ymax:
        dy = centre.y - box.ymax
    dz = 0.0
    if centre.z < box.zmin:
        dz = box.zmin - centre.z
    elif centre.z > box.zmax:
        dz = centre.z - box.zmax
    return dx * dx + dy * dy + dz * dz <= radius * radius


def _clip_near(xs: list[float], ys: list[float], zs: list[float],
               near: float) -> tuple[list[float], list[float], list[float]]:
    """Sutherland–Hodgman against the single plane ``z = near`` (convex faces)."""
    out_x: list[float] = []
    out_y: list[float] = []
    out_z: list[float] = []
    n = len(xs)
    for i in range(n):
        j = i + 1 if i + 1 < n else 0
        zi = zs[i]
        zj = zs[j]
        inside = zi >= near
        if inside:
            out_x.append(xs[i])
            out_y.append(ys[i])
            out_z.append(zi)
        if inside != (zj >= near):
            t = (near - zi) / (zj - zi)
            out_x.append(xs[i] + (xs[j] - xs[i]) * t)
            out_y.append(ys[i] + (ys[j] - ys[i]) * t)
            out_z.append(near)
    return out_x, out_y, out_z


def _collect(
    model: Model,
    view: _View,
    look: Look,
    *,
    include: set[str] | None,
    exclude_zones: set[str] | None = None,
    min_area_px: float,
    lift: dict[str, float] | None,
    shadows: bool,
    ground_z: float,
    centre: Vec3 | None,
    radius_mm: float | None,
) -> tuple[list[tuple], list[str], tuple[float, float, float, float]]:
    """Project, clip, shade and sort every visible face.

    Returns ``(records, shadow_subpaths, bounds)``; ``bounds`` is only
    meaningful in orthographic mode, where the fitting scale is unknown until
    the geometry has been walked once.
    """
    records: list[tuple] = []
    casters: list[tuple[float, object, float]] = []

    right, up, fwd = view.right, view.up, view.fwd
    rx, ry, rz = right.x, right.y, right.z
    ux, uy, uz = up.x, up.y, up.z
    fx, fy, fz = fwd.x, fwd.y, fwd.z
    ex, ey, ez = view.eye.x, view.eye.y, view.eye.z
    near = view.near
    ortho = view.ortho
    focal = view.focal
    scr_x, scr_y = view.cx, view.cy
    vw, vh = view.width, view.height

    sun = sun_vector(look.sun_azimuth_deg, look.sun_elevation_deg)
    fill_dir = fill_vector(sun)
    kx, ky, kz = sun.x, sun.y, sun.z
    gx, gy, gz = fill_dir.x, fill_dir.y, fill_dir.z
    ao_k = look.ambient_occlusion
    a_r, a_g, a_b = _AMB
    k_r, k_g, k_b = _KEY
    f_r, f_g, f_b = _FILL
    h_r, h_g, h_b = _HEMI

    fog_start = look.fog_start_mm
    fog_span = max(look.fog_end_mm - look.fog_start_mm, 1.0)
    fog_k = look.fog_strength
    tone_gamma = look.tone_gamma
    fog_r, fog_g, fog_b = look.fog_rgb
    line_px = look.line_px
    want_shadow = shadows and not ortho and look.shadow_opacity > 0.0 and kz > 1e-3
    min_box_area = min_area_px * 4.0 if min_area_px > 0.0 else 0.0

    min_x = min_y = _INF
    max_x = max_y = -_INF

    for element in model.elements:
        if include is not None and element.material_key not in include:
            continue
        if exclude_zones is not None and element.zone in exclude_zones:
            continue
        zone_rgb = (ZONE_RGB.get(element.zone or look.force_zone)
                    if "scene" not in element.tags else None)
        if zone_rgb is None:
            base_r, base_g, base_b = materials.get(element.material_key).rgb
            opacity = TRANSLUCENT.get(element.material_key, 1.0)
            glass = opacity < 1.0
        else:
            base_r, base_g, base_b = zone_rgb
            opacity = look.zone_alpha
            glass = False
        wash = look.zone_wash if zone_rgb is not None else 0.0
        dz = lift.get(element.level, 0.0) if lift is not None else 0.0
        for solid in element.solids:
            box = solid.bbox
            if (radius_mm is not None and centre is not None
                    and not _box_near(box, centre, radius_mm)):
                continue

            # 实体级剔除：把包围盒 8 个角投影到屏幕，完全出画或低于像素面积就
            # 整块跳过。正交投影的缩放比此刻还未知，因此只在透视模式下做。
            if min_box_area > 0.0 and not ortho:
                lo_x = lo_y = _INF
                hi_x = hi_y = -_INF
                testable = True
                for cxv in (box.xmin, box.xmax):
                    for cyv in (box.ymin, box.ymax):
                        for czv in (box.zmin + dz, box.zmax + dz):
                            wx = cxv - ex
                            wy = cyv - ey
                            wz = czv - ez
                            vz = wx * fx + wy * fy + wz * fz
                            if vz < near:
                                testable = False  # 跨越近平面，交给面级裁剪
                                break
                            inv = focal / vz
                            sx = scr_x + (wx * rx + wy * ry + wz * rz) * inv
                            sy = scr_y - (wx * ux + wy * uy + wz * uz) * inv
                            if sx < lo_x:
                                lo_x = sx
                            if sx > hi_x:
                                hi_x = sx
                            if sy < lo_y:
                                lo_y = sy
                            if sy > hi_y:
                                hi_y = sy
                        if not testable:
                            break
                    if not testable:
                        break
                if testable and (
                        hi_x < -8.0 or lo_x > vw + 8.0
                        or hi_y < -8.0 or lo_y > vh + 8.0
                        or (hi_x - lo_x) * (hi_y - lo_y) < min_box_area):
                    continue

            if want_shadow and box.dx * box.dy > 1.0e6:
                casters.append((box.dx * box.dy * max(box.zmax - box.zmin, 1.0),
                                solid, dz))

            for face in solid.faces:
                nf = len(face)
                if nf < 3:
                    continue
                # Newell 法向 + 质心，一次遍历同时得到两者
                nx = ny = nz = 0.0
                mx = my = mz = 0.0
                for i in range(nf):
                    a = face[i]
                    b = face[i + 1] if i + 1 < nf else face[0]
                    ax = a.x
                    ay = a.y
                    az = a.z + dz
                    bx = b.x
                    by = b.y
                    bz = b.z + dz
                    nx += (ay - by) * (az + bz)
                    ny += (az - bz) * (ax + bx)
                    nz += (ax - bx) * (ay + by)
                    mx += ax
                    my += ay
                    mz += az
                nlen2 = nx * nx + ny * ny + nz * nz
                if nlen2 < 1e-6:
                    continue  # 退化面
                inv_nf = 1.0 / nf
                mx *= inv_nf
                my *= inv_nf
                mz *= inv_nf
                if ortho:
                    if nx * fx + ny * fy + nz * fz >= 0.0:
                        continue  # 背面
                elif nx * (ex - mx) + ny * (ey - my) + nz * (ez - mz) <= 0.0:
                    continue

                vxs: list[float] = []
                vys: list[float] = []
                vzs: list[float] = []
                behind = False
                for p in face:
                    wx = p.x - ex
                    wy = p.y - ey
                    wz = p.z + dz - ez
                    vxs.append(wx * rx + wy * ry + wz * rz)
                    vys.append(wx * ux + wy * uy + wz * uz)
                    vz = wx * fx + wy * fy + wz * fz
                    vzs.append(vz)
                    if vz < near:
                        behind = True
                if behind:
                    if ortho:
                        continue
                    vxs, vys, vzs = _clip_near(vxs, vys, vzs, near)
                    if len(vxs) < 3:
                        continue

                count = len(vxs)
                if ortho:
                    sxs = vxs
                    sys_ = vys
                else:
                    sxs = []
                    sys_ = []
                    for i in range(count):
                        inv = focal / vzs[i]
                        sxs.append(scr_x + vxs[i] * inv)
                        sys_.append(scr_y - vys[i] * inv)

                area2 = 0.0
                for i in range(count):
                    j = i + 1 if i + 1 < count else 0
                    area2 += sxs[i] * sys_[j] - sxs[j] * sys_[i]
                area = abs(area2) * 0.5
                if math.isnan(area) or (not ortho and area < min_area_px):
                    continue
                if ortho:
                    # 正交投影的缩放比在收集阶段还未知，面积剔除留到装配阶段
                    for value in sxs:
                        if value < min_x:
                            min_x = value
                        if value > max_x:
                            max_x = value
                    for value in sys_:
                        if value < min_y:
                            min_y = value
                        if value > max_y:
                            max_y = value

                depth = 0.0
                for value in vzs:
                    depth += value
                depth /= count

                inv_n = 1.0 / math.sqrt(nlen2)
                unx = nx * inv_n
                uny = ny * inv_n
                unz = nz * inv_n

                kd = unx * kx + uny * ky + unz * kz
                if kd < 0.0:
                    kd = 0.0
                fd = unx * gx + uny * gy + unz * gz
                if fd < 0.0:
                    fd = 0.0
                hemi = 0.5 + 0.5 * unz

                t = (depth - fog_start) / fog_span
                if t < 0.0:
                    t = 0.0
                elif t > 1.0:
                    t = 1.0
                t = t * t * (3.0 - 2.0 * t)
                fog = t * fog_k

                cr = base_r * (a_r + k_r * kd + f_r * fd + h_r * hemi)
                cg = base_g * (a_g + k_g * kd + f_g * fd + h_g * hemi)
                cb = base_b * (a_b + k_b * kd + f_b * fd + h_b * hemi)
                if wash > 0.0:
                    # 毛坯洗白：向浅色混合，骨架轻而不腻
                    inv_wash = 1.0 - wash
                    cr = cr * inv_wash + WASH_RGB[0] * wash
                    cg = cg * inv_wash + WASH_RGB[1] * wash
                    cb = cb * inv_wash + WASH_RGB[2] * wash
                if ao_k > 0.0 and mz < 9_000.0:
                    # 近地环境光遮蔽：贴地的面压暗，体量才"落"在地面上
                    ao = 1.0 - ao_k * (1.0 - max(mz, 0.0) / 9_000.0)
                    cr *= ao
                    cg *= ao
                    cb *= ao
                if glass:
                    # 半透明材质向浅色压缩，保留"玻璃"读感；分区色不做此处理，
                    # 否则毛坯街区会被洗成一片灰
                    cr = cr * 0.45 + 0.56
                    cg = cg * 0.45 + 0.56
                    cb = cb * 0.45 + 0.56
                if fog > 0.0:
                    inv_fog = 1.0 - fog
                    cr = cr * inv_fog + fog_r * fog
                    cg = cg * inv_fog + fog_g * fog
                    cb = cb * inv_fog + fog_b * fog
                if tone_gamma != 1.0:
                    # 提亮中暗调（<1 的伽马），保持相对明暗关系，避免死黑
                    cr = 0.0 if cr <= 0.0 else cr ** tone_gamma
                    cg = 0.0 if cg <= 0.0 else cg ** tone_gamma
                    cb = 0.0 if cb <= 0.0 else cb ** tone_gamma
                fill = _hex_of(_clamp(cr), _clamp(cg), _clamp(cb))

                # 深度相关的线宽：近处更暗更粗，远处融进空气透视
                if line_px > 0.0:
                    if unz > 0.62 and fog < 0.5:
                        # 顶面边缘高光
                        stroke = _hex_of(_clamp(cr * 1.30 + 0.05),
                                         _clamp(cg * 1.30 + 0.05),
                                         _clamp(cb * 1.30 + 0.05))
                    else:
                        dark = 0.42 + 0.34 * t
                        stroke = _hex_of(_clamp(cr * dark + fog_r * fog * 0.45),
                                         _clamp(cg * dark + fog_g * fog * 0.45),
                                         _clamp(cb * dark + fog_b * fog * 0.45))
                    stroke_w = line_px * (0.35 + 0.90 * (1.0 - t))
                else:
                    stroke = fill
                    stroke_w = 0.0

                records.append((depth, area, tuple(sxs), tuple(sys_),
                                fill, stroke, stroke_w, opacity))

    shadow_paths = (_shadow_paths(casters, view, ground_z, sun)
                    if want_shadow and casters else [])
    if ortho and records:
        bounds = (min_x, min_y, max_x, max_y)
    else:
        bounds = (0.0, 0.0, 0.0, 0.0)
    records.sort(key=_DEPTH)
    return records, shadow_paths, bounds


def _shadow_paths(casters: list[tuple[float, object, float]], view: _View,
                  ground_z: float, light: Vec3) -> list[str]:
    """Ground shadows: the big casters' faces are projected along the key light
    onto ``z = ground_z``.  Every subpath is forced into one winding so that a
    single non-zero fill unions them without double darkening."""
    casters.sort(key=_DEPTH, reverse=True)
    lx, ly, lz = light.x, light.y, light.z
    rx, ry, rz = view.right.x, view.right.y, view.right.z
    ux, uy, uz = view.up.x, view.up.y, view.up.z
    fx, fy, fz = view.fwd.x, view.fwd.y, view.fwd.z
    ex, ey, ez = view.eye.x, view.eye.y, view.eye.z
    focal = view.focal
    near = view.near
    cx_s, cy_s = view.cx, view.cy
    parts: list[str] = []
    for _score, solid, dz in casters[:320]:
        for face in solid.faces:  # type: ignore[attr-defined]
            xs: list[float] = []
            ys: list[float] = []
            ok = True
            for p in face:
                drop = (p.z + dz - ground_z) / lz
                vx = p.x - lx * drop - ex
                vy = p.y - ly * drop - ey
                vz = ground_z - ez
                cz = vx * fx + vy * fy + vz * fz
                if cz < near * 2.0:
                    ok = False  # 相机背后的投影不画
                    break
                inv = focal / cz
                xs.append(cx_s + (vx * rx + vy * ry + vz * rz) * inv)
                ys.append(cy_s - (vx * ux + vy * uy + vz * uz) * inv)
            n = len(xs)
            if not ok or n < 3:
                continue
            signed = 0.0
            for i in range(n):
                j = i + 1 if i + 1 < n else 0
                signed += xs[i] * ys[j] - xs[j] * ys[i]
            if signed < 0.0:
                xs.reverse()
                ys.reverse()
            parts.append("M" + "L".join(
                f"{x:.0f} {y:.0f}" for x, y in zip(xs, ys, strict=True)) + "Z")
    return ["".join(parts)] if parts else []


# ---------------------------------------------------------------------------
# SVG assembly
# ---------------------------------------------------------------------------
def _horizon_y(view: _View) -> float | None:
    """Screen row of the horizon (perspective only); ``None`` means no horizon."""
    if view.ortho or view.focal <= 0.0:
        return None
    fx, fy = view.fwd.x, view.fwd.y
    horizontal = math.hypot(fx, fy)
    if horizontal < 1e-4:
        return None
    d_up = (fx * view.up.x + fy * view.up.y) / horizontal
    return view.cy - view.focal * (d_up / horizontal)


def _sun_screen(view: _View, look: Look,
                elevation_deg: float | None = None) -> tuple[float, float] | None:
    """Screen position of the sun (perspective only); ``None`` if it is behind."""
    if view.ortho:
        return None
    sun = sun_vector(look.sun_azimuth_deg,
                     look.sun_elevation_deg if elevation_deg is None
                     else elevation_deg)
    px = view.eye.x + sun.x * 4.0e6
    py = view.eye.y + sun.y * 4.0e6
    pz = view.eye.z + sun.z * 4.0e6
    wx, wy, wz = px - view.eye.x, py - view.eye.y, pz - view.eye.z
    cz = wx * view.fwd.x + wy * view.fwd.y + wz * view.fwd.z
    if cz < view.near * 4.0:
        return None
    inv = view.focal / cz
    sx = view.cx + (wx * view.right.x + wy * view.right.y + wz * view.right.z) * inv
    sy = view.cy - (wx * view.up.x + wy * view.up.y + wz * view.up.z) * inv
    if not (-view.width * 0.6 <= sx <= view.width * 1.6
            and -view.height * 0.8 <= sy <= view.height * 1.2):
        return None
    return sx, sy


def _sun_spot(view: _View | None, look: Look,
              width: float = 1200.0) -> tuple[float, float] | None:
    """Where to paint the sun haze: the disc if it is in frame, else the
    horizon point under it — a high sun still glows along the skyline."""
    if view is None or view.ortho or look.sun_glow <= 0.0 or not look.sky:
        return None
    spot = _sun_screen(view, look)
    if spot is not None:
        return spot
    spot = _sun_screen(view, look, 0.0)
    if spot is None:
        return None
    return min(max(spot[0], width * 0.06), width * 0.94), spot[1]


def _background(width: float, height: float, look: Look,
                horizon: float | None, view: _View | None = None) -> list[str]:
    out: list[str] = ["<defs>"]
    if look.sky or look.ground:
        sky_end = max(horizon if horizon is not None else height, 1.0)
        ground_start = horizon if horizon is not None else height
        out.append('<linearGradient id="mt-sky" gradientUnits="userSpaceOnUse" '
                   f'x1="0" y1="0" x2="0" y2="{sky_end:.1f}">'
                   f'<stop offset="0%" stop-color="{look.sky_top}"/>'
                   f'<stop offset="58%" stop-color="{look.sky_mid}"/>'
                   f'<stop offset="100%" stop-color="{look.sky_horizon}"/>'
                   '</linearGradient>')
        out.append('<linearGradient id="mt-ground" gradientUnits="userSpaceOnUse" '
                   f'x1="0" y1="{ground_start:.1f}" x2="0" y2="{height:.1f}">'
                   f'<stop offset="0%" stop-color="{look.ground_horizon}"/>'
                   f'<stop offset="16%" stop-color="{look.ground_far}"/>'
                   f'<stop offset="100%" stop-color="{look.ground_near}"/>'
                   '</linearGradient>')
    if look.vignette > 0.0:
        out.append('<radialGradient id="mt-vig" cx="50%" cy="46%" r="74%">'
                   '<stop offset="52%" stop-color="#101418" stop-opacity="0"/>'
                   '<stop offset="100%" stop-color="#101418" '
                   f'stop-opacity="{look.vignette:.2f}"/></radialGradient>')
    if look.shadow_opacity > 0.0 and look.shadow_soft_px > 0.0:
        out.append('<filter id="mt-shadow" x="-30%" y="-30%" width="160%" '
                   'height="160%">'
                   f'<feGaussianBlur stdDeviation="{look.shadow_soft_px:.1f}"/>'
                   '</filter>')
    spot = _sun_spot(view, look, width)
    if spot is not None:
        radius = max(width, height) * 0.60
        out.append('<radialGradient id="mt-sun" gradientUnits="userSpaceOnUse" '
                   f'cx="{spot[0]:.1f}" cy="{spot[1]:.1f}" r="{radius:.1f}">'
                   '<stop offset="0%" stop-color="#FFF8E4" stop-opacity="0.98"/>'
                   '<stop offset="26%" stop-color="#FFEDC4" stop-opacity="0.62"/>'
                   '<stop offset="62%" stop-color="#FFE3AE" stop-opacity="0.22"/>'
                   '<stop offset="100%" stop-color="#FFE7B8" stop-opacity="0"/>'
                   '</radialGradient>')
    out.append("</defs>")

    if look.sky:
        top_h = height if horizon is None else min(max(horizon, 0.0), height)
        out.append(f'<rect x="0" y="0" width="{width:.1f}" height="{top_h:.1f}" '
                   'fill="url(#mt-sky)"/>')
    else:
        out.append(f'<rect x="0" y="0" width="{width:.1f}" height="{height:.1f}" '
                   f'fill="{look.background}"/>')

    if spot is not None:
        radius = max(width, height) * 0.60
        out.append(f'<circle cx="{spot[0]:.1f}" cy="{spot[1]:.1f}" '
                   f'r="{radius:.1f}" fill="url(#mt-sun)" '
                   f'opacity="{look.sun_glow:.2f}"/>')

    if look.ground and horizon is not None and horizon < height:
        top = max(horizon, 0.0)
        out.append(f'<rect x="0" y="{top:.1f}" width="{width:.1f}" '
                   f'height="{height - top:.1f}" fill="url(#mt-ground)"/>')
        if 0.0 < horizon < height:
            out.append(f'<line x1="0" y1="{horizon:.1f}" x2="{width:.1f}" '
                       f'y2="{horizon:.1f}" stroke="{look.horizon_line}" '
                       'stroke-width="1" stroke-opacity="0.55"/>')
    return out


def _emit(records: list[tuple], view: _View, look: Look, caption: str,
          shadows: list[str], bounds: tuple[float, float, float, float],
          margin: float, min_area_px: float) -> str:
    width, height = view.width, view.height
    out = _background(width, height, look, _horizon_y(view), view)

    if shadows and look.shadow_opacity > 0.0:
        # 两层阴影：模糊的软影负责体量，锐利的近影负责接触，合起来才有"落地"
        blur = (' filter="url(#mt-shadow)"'
                if look.shadow_soft_px > 0.0 else "")
        out.append(f'<g{blur}><path d="{shadows[0]}" fill="{look.shadow_fill}" '
                   f'fill-opacity="{look.shadow_opacity:.2f}" '
                   'fill-rule="nonzero"/></g>')
        out.append(f'<path d="{shadows[0]}" fill="{look.shadow_fill}" '
                   f'fill-opacity="{look.shadow_opacity * 0.45:.2f}" '
                   'fill-rule="nonzero"/>')

    out.append('<g shape-rendering="geometricPrecision" '
               'stroke-linejoin="round" stroke-linecap="round">')

    if view.ortho:
        min_x, min_y, max_x, max_y = bounds
        span_x = max(max_x - min_x, 1e-6)
        span_y = max(max_y - min_y, 1e-6)
        avail_w = max(width - 2.0 * margin, 1.0)
        avail_h = max(height - 2.0 * margin, 1.0)
        scale = min(avail_w / span_x, avail_h / span_y)
        off_x = margin + (avail_w - span_x * scale) / 2.0 - min_x * scale
        off_y = margin + (avail_h - span_y * scale) / 2.0 - min_y * scale
        floor_area = min_area_px / (scale * scale)
        for _depth, area, xs, ys, fill, stroke, stroke_w, opacity in records:
            if area < floor_area:
                continue
            points = " ".join([f"{off_x + xs[i] * scale:.1f},"
                               f"{height - (off_y + ys[i] * scale):.1f}"
                               for i in range(len(xs))])
            out.append(f'<polygon points="{points}" fill="{fill}" '
                       f'fill-opacity="{opacity:.2f}" stroke="{stroke}" '
                       f'stroke-width="{stroke_w:.2f}"/>')
    else:
        for _depth, _area, xs, ys, fill, stroke, stroke_w, opacity in records:
            points = " ".join([f"{xs[i]:.1f},{ys[i]:.1f}" for i in range(len(xs))])
            out.append(f'<polygon points="{points}" fill="{fill}" '
                       f'fill-opacity="{opacity:.2f}" stroke="{stroke}" '
                       f'stroke-width="{stroke_w:.2f}"/>')
    out.append("</g>")

    if _sun_spot(view, look, width) is not None:
        # 逆光空气感：把同一处暖光以极低不透明度叠在建筑上，避免"贴纸"感
        out.append(f'<rect x="0" y="0" width="{width:.1f}" height="{height:.1f}" '
                   'fill="url(#mt-sun)" opacity="0.13"/>')

    if look.vignette > 0.0:
        out.append(f'<rect x="0" y="0" width="{width:.1f}" height="{height:.1f}" '
                   'fill="url(#mt-vig)"/>')

    if caption:
        size = max(9.0, min(width, height) * 0.020)
        out.append(
            '<g font-family="Inter, Segoe UI, PingFang SC, Microsoft YaHei, '
            f'sans-serif" font-size="{size:.1f}" fill="#2C3038" fill-opacity="0.82">'
            f'<text x="{margin:.1f}" y="{height - size * 0.9:.1f}" '
            f'letter-spacing="{size * 0.06:.2f}">{escape(caption)}</text></g>')

    out.insert(0, f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" '
                  f'height="{height:.0f}" viewBox="0 0 {width:.0f} {height:.0f}" '
                  'preserveAspectRatio="xMidYMid meet">')
    out.append("</svg>")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# public entry points
# ---------------------------------------------------------------------------
def _bbox_for(model: Model, exclude_zones: set[str] | None):
    """Model bounding box ignoring the excluded zones (framing helper)."""
    boxes = [e.bbox for e in model.elements
             if not (exclude_zones is not None and e.zone in exclude_zones)]
    if not boxes:
        raise RenderError("no geometry left after excluding zones")
    box = boxes[0]
    for item in boxes[1:]:
        box = box.union(item)
    return box


def render_view(
    model: Model,
    camera: Camera | OrthoCamera,
    *,
    width: float = 1200.0,
    height: float = 675.0,
    caption: str = "",
    look: Look | None = None,
    include: set[str] | None = None,
    exclude_zones: set[str] | None = None,
    min_area_px: float = 0.30,
    ground_z: float | None = None,
    shadows: bool | None = None,
    margin: float = 14.0,
    lift: dict[str, float] | None = None,
    centre: Vec3 | None = None,
    radius_mm: float | None = None,
) -> str:
    """Render ``model`` from ``camera``; returns a standalone ``<svg>`` string."""
    style = look or Look()
    box = model.bbox
    view = _make_view(camera, box, float(width), float(height))
    if ground_z is None:
        ground_z = box.zmin
    draw_shadows = style.shadow_opacity > 0.0 if shadows is None else shadows
    records, shadow_paths, bounds = _collect(
        model, view, style,
        include=include,
        exclude_zones=exclude_zones,
        min_area_px=max(min_area_px, 0.0),
        lift=lift,
        shadows=draw_shadows,
        ground_z=ground_z,
        centre=centre,
        radius_mm=radius_mm,
    )
    if not records:
        raise RenderError("nothing to render — empty model, over-aggressive "
                          "filter, or a camera that misses the geometry")
    return _emit(records, view, style, caption, shadow_paths, bounds, margin,
                 max(min_area_px, 0.0))


def render_hero(
    model: Model,
    width: float = 1200.0,
    height: float = 675.0,
    *,
    caption: str = "",
    fov_deg: float = 42.0,
    look: Look | None = None,
    include: set[str] | None = None,
    exclude_zones: set[str] | None = HUB_ONLY,
    min_area_px: float = 0.30,
    margin: float = 14.0,
) -> str:
    """Low two-point perspective from the south-west — the "epic" shot."""
    box = _bbox_for(model, exclude_zones)
    cx, cy, _cz = box.center
    span = max(box.dx, box.dy)
    dist = span * 1.02
    az = math.radians(58.0)
    eye = Vec3(cx + math.cos(az) * dist, cy - math.sin(az) * dist,
               box.zmin + 22_000.0)
    # aim slightly above mid-height and dead on the axis: a centred, tilting-up
    # frame is what makes the hall read as monumental rather than as a long shed
    target = Vec3(cx, cy, box.zmin + 0.55 * box.dz)
    return render_view(model, Camera(eye, target, fov_deg=fov_deg),
                       width=width, height=height, caption=caption, look=look,
                       include=include, exclude_zones=exclude_zones,
                       min_area_px=min_area_px, margin=margin)


def render_aerial(
    model: Model,
    width: float = 1200.0,
    height: float = 675.0,
    *,
    caption: str = "",
    fov_deg: float = 42.0,
    look: Look | None = None,
    include: set[str] | None = None,
    min_area_px: float = 0.25,
    margin: float = 14.0,
) -> str:
    """Elevated three-quarter bird's eye: reads the whole interchange plate."""
    box = model.bbox
    cx, cy, _cz = box.center
    span = max(box.dx, box.dy)
    dist = span * 1.55
    # 从东南看：太阳方位 128°，相机与主光同侧，受光面朝向观者
    eye = Vec3(cx + 0.46 * dist, cy - 0.60 * dist, box.zmax + 0.72 * dist)
    target = Vec3(cx, cy, box.zmin + 0.22 * box.dz)
    return render_view(model, Camera(eye, target, fov_deg=fov_deg),
                       width=width, height=height, caption=caption, look=look,
                       include=include, min_area_px=min_area_px, margin=margin)


def render_explode(
    model: Model,
    gap_mm: float = 6_000.0,
    width: float = 1200.0,
    height: float = 675.0,
    *,
    caption: str = "",
    fov_deg: float = 50.0,
    look: Look | None = None,
    include: set[str] | None = None,
    exclude_zones: set[str] | None = HUB_ONLY,
    min_area_px: float = 0.25,
    margin: float = 14.0,
) -> str:
    """Exploded axonometric: each storey group lifted by ``index * gap_mm``."""
    box = _bbox_for(model, exclude_zones)
    cx, cy, _cz = box.center
    span = max(box.dx, box.dy)
    dist = span * 1.35
    az = math.radians(52.0)
    eye = Vec3(cx + math.cos(az) * dist, cy - math.sin(az) * dist,
               box.zmax + 2.2 * gap_mm + 88_000.0)
    target = Vec3(cx, cy, box.zmin + 0.55 * box.dz + 2.0 * gap_mm)
    lift = _level_offsets(model, gap_mm)
    return render_view(model, Camera(eye, target, fov_deg=fov_deg),
                       width=width, height=height, caption=caption,
                       look=look or EXPLODE_LOOK, include=include,
                       exclude_zones=exclude_zones,
                       min_area_px=min_area_px, margin=margin, lift=lift,
                       shadows=False)


def render_plan(
    model: Model,
    width: float = 1000.0,
    height: float = 700.0,
    *,
    caption: str = "",
    look: Look | None = None,
    include: set[str] | None = None,
    exclude_zones: set[str] | None = HUB_ONLY,
    min_area_px: float = 0.25,
    margin: float = 24.0,
) -> str:
    """True top view (orthographic) for the platform / track layout sheet."""
    return render_view(model, OrthoCamera(azimuth_deg=90.0, elevation_deg=90.0),
                       width=width, height=height, caption=caption,
                       look=look or TECHNICAL, include=include,
                       exclude_zones=exclude_zones,
                       min_area_px=min_area_px, margin=margin, shadows=False)


def render_elevation(
    model: Model,
    width: float = 1000.0,
    height: float = 460.0,
    *,
    caption: str = "",
    azimuth_deg: float = 38.0,
    look: Look | None = None,
    include: set[str] | None = None,
    exclude_zones: set[str] | None = HUB_ONLY,
    min_area_px: float = 0.25,
    margin: float = 24.0,
) -> str:
    """Horizontal orthographic elevation (clean technical linework)."""
    return render_view(model, OrthoCamera(azimuth_deg=azimuth_deg,
                                          elevation_deg=0.0),
                       width=width, height=height, caption=caption,
                       look=look or TECHNICAL, include=include,
                       exclude_zones=exclude_zones,
                       min_area_px=min_area_px, margin=margin, shadows=False)


def render_detail(
    model: Model,
    centre: Vec3 | tuple[float, float, float],
    radius_mm: float,
    width: float = 1000.0,
    height: float = 700.0,
    *,
    caption: str = "",
    fov_deg: float = 46.0,
    azimuth_deg: float = 54.0,
    elevation_deg: float = 17.0,
    look: Look | None = None,
    min_area_px: float = 0.15,
    margin: float = 10.0,
) -> str:
    """Zoomed perspective crop around ``centre`` (construction-node close-up).

    ``radius_mm`` frames the shot; geometry within 2.5x that radius is kept
    for context so the node reads against its surrounding members.
    """
    if radius_mm <= 0.0:
        raise RenderError("render_detail needs a positive radius")
    point = centre if isinstance(centre, Vec3) else Vec3(*centre)
    dist = radius_mm / math.tan(math.radians(fov_deg) / 2.0) * 1.25
    az = math.radians(azimuth_deg)
    el = math.radians(elevation_deg)
    eye = Vec3(point.x + math.cos(el) * math.cos(az) * dist,
               point.y + math.cos(el) * math.sin(az) * dist,
               point.z + math.sin(el) * dist)
    style = (look or Look()).shrunk(fog_start_mm=radius_mm * 6.0,
                                    fog_end_mm=radius_mm * 40.0,
                                    fog_strength=0.34, line_px=0.42)
    return render_view(model, Camera(eye, point, fov_deg=fov_deg),
                       width=width, height=height, caption=caption, look=style,
                       min_area_px=min_area_px, margin=margin,
                       centre=point, radius_mm=radius_mm * 2.5, shadows=False)


def render_tod(
    model: Model,
    width: float = 1200.0,
    height: float = 675.0,
    *,
    caption: str = "",
    fov_deg: float = 44.0,
    look: Look | None = None,
    include: set[str] | None = None,
    min_area_px: float = 0.18,
    margin: float = 14.0,
) -> str:
    """District view in the raw-shell rendering: skeleton, colour, and air.

    The camera sits lower than the aerial so the viewer reads the *structure* —
    pilotis, decks, canopies — rather than a roofscape.  ``GHOST_LOOK`` keeps
    the blocks translucent, which is the whole point of the "毛坯" clause.
    """
    box = model.bbox
    cx, cy, _cz = box.center
    span = max(box.dx, box.dy)
    dist = span * 1.12
    az = math.radians(45.0)
    eye = Vec3(cx + math.cos(az) * dist, cy - math.sin(az) * dist,
               box.zmin + 0.55 * box.dz + 34_000.0)
    target = Vec3(cx, cy, box.zmin + 14_000.0)
    return render_view(model, Camera(eye, target, fov_deg=fov_deg),
                       width=width, height=height, caption=caption,
                       look=look or GHOST_LOOK, include=include,
                       min_area_px=min_area_px, margin=margin, shadows=False)


def render_zone_plan(
    model: Model,
    width: float = 1000.0,
    height: float = 780.0,
    *,
    caption: str = "",
    look: Look | None = None,
    include: set[str] | None = None,
    min_area_px: float = 0.6,
    margin: float = 28.0,
) -> str:
    """Top-down functional zoning plan: the palette is the legend."""
    return render_view(model, OrthoCamera(azimuth_deg=90.0, elevation_deg=90.0),
                       width=width, height=height, caption=caption,
                       look=look or ZONE_PLAN_LOOK, include=include,
                       min_area_px=min_area_px, margin=margin, shadows=False)


__all__ = [
    "Camera",
    "OrthoCamera",
    "Look",
    "RenderError",
    "TECHNICAL",
    "EXPLODE_LOOK",
    "GHOST_LOOK",
    "ZONE_PLAN_LOOK",
    "HUB_ONLY",
    "render_view",
    "render_hero",
    "render_aerial",
    "render_explode",
    "render_plan",
    "render_elevation",
    "render_detail",
    "render_tod",
    "render_zone_plan",
]
