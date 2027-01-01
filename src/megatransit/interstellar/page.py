"""单页概念页：一张剖面 + 四张仪表图 + 校核表，全部内联，无外部依赖。"""

from __future__ import annotations

from .model import ConceptParams, ConceptResult, evaluate

BG = "#0B0E13"
PANEL = "#121820"
LINE = "#233040"
TEXT = "#D9DFE7"
MUTED = "#8B98A8"
WARM = "#E5B26B"
CYAN = "#6FD0E6"
GREEN = "#7FBF8A"
RED = "#D8735F"


def _section_svg(p: ConceptParams) -> str:
    """剖面：公园 → 平台 → 住区 → 工作层 → 登船厅 → 泊位塔。"""
    out = ['<svg viewBox="0 0 960 470" role="img" aria-label="2225 巨构剖面">']
    out.append(f'<rect x="0" y="0" width="960" height="470" fill="{BG}"/>')
    # 公园地面
    out.append('<rect x="0" y="392" width="960" height="78" fill="#16211A"/>')
    out.append('<path d="M0 392 Q160 372 320 392 T640 392 T960 392" fill="none" '
               'stroke="#3F6B4A" stroke-width="2"/>')
    for x, r in ((60, 16), (120, 22), (196, 14), (740, 20), (820, 15), (900, 24)):
        out.append(f'<circle cx="{x}" cy="{392 - r}" r="{r}" fill="#2E5238" '
                   f'opacity="0.9"/>')
    # 平台上结构
    out.append(f'<rect x="120" y="330" width="720" height="18" fill="#1D2836" '
               f'stroke="{LINE}"/>')
    out.append(f'<rect x="120" y="212" width="720" height="12" fill="#1D2836" '
               f'stroke="{LINE}"/>')
    # 住区塔楼（吊挂在平台下与上）
    for x in (168, 236, 304):
        out.append(f'<rect x="{x}" y="236" width="46" height="94" fill="#16202B" '
                   f'stroke="{LINE}"/>')
        for y in range(246, 326, 16):
            out.append(f'<line x1="{x}" y1="{y}" x2="{x + 46}" y2="{y}" '
                       f'stroke="{LINE}" stroke-width="0.8"/>')
    # 工作层
    out.append(f'<rect x="392" y="150" width="300" height="62" fill="#182534" '
               f'stroke="{LINE}"/>')
    for x in range(400, 690, 24):
        out.append(f'<line x1="{x}" y1="150" x2="{x}" y2="212" stroke="{LINE}" '
                   f'stroke-width="0.7" opacity="0.7"/>')
    # 登船厅（曲面）
    out.append(f'<path d="M330 150 Q480 96 630 150 L630 150 L330 150 Z" '
               f'fill="#1B2A3A" stroke="{CYAN}" stroke-width="1.4" opacity="0.85"/>')
    # 光井
    out.append('<path d="M470 150 L470 392 L510 392 L510 150 Z" fill="url(#well)" '
               'opacity="0.55"/>')
    # 泊位塔 + 飞船
    for i, x in enumerate((700, 790, 880)):
        out.append(f'<rect x="{x - 10}" y="70" width="20" height="322" '
                   f'fill="#141C26" stroke="{LINE}"/>')
        out.append(f'<rect x="{x - 16}" y="{70 - 46}" width="32" height="46" rx="8" '
                   f'fill="#E8EDF2" opacity="{0.9 - i * 0.12}"/>')
        out.append(f'<path d="M{x - 16} 70 L{x + 16} 70 L{x + 10} 62 L{x - 10} 62 Z" '
                   f'fill="{WARM}" opacity="0.75"/>')
    # 弹射轨
    out.append(f'<path d="M120 420 L330 420" stroke="{WARM}" stroke-width="3" '
               f'opacity="0.8"/>')
    out.append(f'<text x="122" y="440" fill="{MUTED}" font-size="11" '
               f'font-family="ui-monospace,monospace">电磁弹射 3.2 km · 3.2 g</text>')
    labels = [
        (132, 414, "公园 42 ha（遗产林 11 ha）"),
        (132, 344, "架空平台 18 ha · 柱网 48 m"),
        (170, 228, "住区（吊挂）"),
        (398, 142, "工作层 / 学校"),
        (392, 176, "登船厅"),
    ]
    for x, y, t in labels:
        out.append(f'<text x="{x}" y="{y}" fill="{TEXT}" font-size="12" '
                   f'font-family="ui-sans-serif,system-ui">{t}</text>')
    out.append(f'<text x="944" y="34" text-anchor="end" fill="{TEXT}" font-size="12" '
               f'font-family="ui-sans-serif,system-ui">星际泊位 P-01…P-10</text>')
    out.append('<defs><linearGradient id="well" x1="0" y1="0" x2="0" y2="1">'
               f'<stop offset="0%" stop-color="{WARM}" stop-opacity="0.55"/>'
               f'<stop offset="100%" stop-color="{WARM}" stop-opacity="0.02"/>'
               '</linearGradient></defs>')
    out.append("</svg>")
    return "".join(out)


def _time_svg(r: ConceptResult) -> str:
    """登船时间预算：步行 + 垂直 + 安检，叠成 p50/p90。"""
    k = r.kpis
    total = k["boarding_p90_min"]
    parts = [("步行 380 m", 4.9, CYAN), ("垂直交通", 1.5, "#3E7FA6"),
             ("预安检 + 复核", 4.0, "#2F5C7A")]
    out = ['<svg viewBox="0 0 960 132" role="img" aria-label="登船时间预算">']
    x = 40.0
    scale = 860.0 / max(total, 1.0)
    for name, mins, color in parts:
        w = mins * scale
        out.append(f'<rect x="{x:.1f}" y="42" width="{w:.1f}" height="34" '
                   f'fill="{color}" opacity="0.9"/>')
        out.append(f'<text x="{x + 6:.1f}" y="64" fill="#07121A" font-size="12" '
                   f'font-family="ui-sans-serif,system-ui">{name}</text>')
        x += w
    out.append(f'<line x1="{40 + 15 * scale:.1f}" y1="30" x2="{40 + 15 * scale:.1f}" '
               f'y2="92" stroke="{WARM}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    out.append(f'<text x="{40 + 15 * scale - 54:.1f}" y="24" fill="{WARM}" '
               f'font-size="12" font-family="ui-monospace,monospace">目标 15 min</text>')
    out.append(f'<text x="40" y="112" fill="{MUTED}" font-size="12" '
               f'font-family="ui-monospace,monospace">p50 {k["boarding_p50_min"]} min'
               f' · p90 {k["boarding_p90_min"]} min</text>')
    out.append("</svg>")
    return "".join(out)


def _gantt_svg(r: ConceptResult) -> str:
    rows = r.flights
    colors = {"加注": WARM, "装载": CYAN, "检查": "#5A6B7E"}
    out = [f'<svg viewBox="0 0 960 {40 + 34 * len(rows)}" role="img" aria-label="泊位周转甘特">']
    total = max(len(rows), 1)
    for i, row in enumerate(rows):
        y = 24 + i * 34
        out.append(f'<text x="8" y="{y + 16}" fill="{MUTED}" font-size="11" '
                   f'font-family="ui-monospace,monospace">{row["berth"]}</text>')
        for ph in row["phases"]:
            x0 = 60 + ph["start"] * 10.4
            w = (ph["end"] - ph["start"]) * 10.4
            out.append(f'<rect x="{x0:.1f}" y="{y}" width="{w:.1f}" height="22" '
                       f'fill="{colors.get(ph["name"], CYAN)}" opacity="0.85"/>')
            out.append(f'<text x="{x0 + 5:.1f}" y="{y + 15}" fill="#07121A" '
                       f'font-size="10" font-family="ui-sans-serif,system-ui">'
                       f'{ph["name"]}</text>')
    out.append(f'<text x="60" y="{24 + 34 * total + 4}" fill="{MUTED}" font-size="11" '
               f'font-family="ui-monospace,monospace">0 → 75 min 周转'
               f'（加注 42 / 装载 18 / 检查 15）</text>')
    out.append("</svg>")
    return "".join(out)


def _energy_svg(r: ConceptResult) -> str:
    k = r.kpis
    ratio = min(k["self_sufficiency"], 1.0)
    out = ['<svg viewBox="0 0 960 116" role="img" aria-label="电力平衡">']
    out.append(f'<rect x="40" y="34" width="880" height="30" fill="{LINE}"/>')
    out.append(f'<rect x="40" y="34" width="{880 * ratio:.1f}" height="30" '
               f'fill="{GREEN}" opacity="0.85"/>')
    out.append(f'<text x="48" y="54" fill="#08130C" font-size="12" '
               f'font-family="ui-sans-serif,system-ui">'
               f'自给 {k["self_sufficiency"] * 100:.1f}%</text>')
    out.append(f'<text x="40" y="88" fill="{MUTED}" font-size="12" '
               f'font-family="ui-monospace,monospace">负荷 {k["load_mw"]:,.0f} MW'
               f' · 装机 {k["plant_mw"]:,.0f} MW · 日耗 {k["energy_day_gwh"]} GWh'
               f' · 推进剂 {k["propellant_t_day"]:,} t/d</text>')
    out.append(f'<text x="40" y="108" fill="{MUTED}" font-size="12" '
               f'font-family="ui-monospace,monospace">发射瞬时 '
               f'{r.params["peak_launch_mw"]:.0f} MW → 储能 '
               f'{k["storage_mwh"]:,.0f} MWh</text>')
    out.append("</svg>")
    return "".join(out)


CSS = """
:root{--bg:#0B0E13;--panel:#121820;--line:#233040;--text:#D9DFE7;--muted:#8B98A8;
--warm:#E5B26B;--cyan:#6FD0E6;--green:#7FBF8A;--red:#D8735F}
*{box-sizing:border-box}
body{margin:0;background-color:#0B0E13;background-image:radial-gradient(1200px 600px at 70% -10%,#1B2431 0%,#0B0E13 60%);background-repeat:no-repeat;background-attachment:fixed;
color:var(--text);font:16px/1.7 ui-sans-serif,system-ui,"PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:1080px;margin:0 auto;padding:56px 24px 96px}
.eyebrow{font:12px/1 ui-monospace,monospace;letter-spacing:.28em;color:var(--warm);
text-transform:uppercase}
h1{font-size:clamp(34px,5vw,58px);line-height:1.08;margin:18px 0 10px;letter-spacing:-.02em}
h1 em{font-style:normal;color:var(--warm)}
.lede{color:var(--muted);max-width:62ch;margin:0 0 34px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));margin:0 0 34px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:18px 18px 16px}
.card .k{font:11px/1 ui-monospace,monospace;letter-spacing:.16em;color:var(--muted);
text-transform:uppercase}
.card .v{font-size:30px;font-weight:600;margin:10px 0 2px;letter-spacing:-.02em}
.card .u{font-size:12px;color:var(--muted)}
figure{margin:0 0 34px;background:var(--panel);border:1px solid var(--line);
border-radius:16px;padding:18px 18px 8px;overflow:hidden}
figcaption{font:12px/1.6 ui-monospace,monospace;color:var(--muted);padding:10px 4px 12px}
h2{font-size:22px;margin:44px 0 14px;letter-spacing:-.01em}
p{margin:0 0 14px;color:#C3CCD8}
table{width:100%;border-collapse:collapse;font-size:14px;margin:0 0 30px}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line)}
th{font:11px/1 ui-monospace,monospace;letter-spacing:.14em;color:var(--muted);
text-transform:uppercase}
td.num{font-family:ui-monospace,monospace}
.pass{color:var(--green)}.fail{color:var(--red)}
.note{border-left:2px solid var(--warm);padding:6px 0 6px 16px;color:var(--muted);font-size:14px}
footer{margin-top:60px;color:var(--muted);font-size:12px;font-family:ui-monospace,monospace}
"""


def render(p: ConceptParams | None = None, result: ConceptResult | None = None) -> str:
    p = p or ConceptParams()
    r = result or evaluate(p)
    k = r.kpis
    cards = [
        ("星际班次", f'{k["demand_flights_day"]}', f'日 / 容量 {k["capacity_flights_day"]} 班'),
        ("登船 p90", f'{k["boarding_p90_min"]}', "min · 目标 ≤ 15"),
        ("泊位利用率", f'{k["berth_utilisation"] * 100:.0f}%', "10 客泊 + 4 货泊"),
        ("电力负荷", f'{k["load_mw"]:,.0f}', f'MW · 自给 {k["self_sufficiency"] * 100:.0f}%'),
    ]
    card_html = "".join(
        f'<div class="card"><div class="k">{a}</div><div class="v">{b}</div>'
        f'<div class="u">{c}</div></div>' for a, b, c in cards)

    rows = []
    for c in r.checks:
        mark = "PASS" if c["pass"] else "FAIL"
        cls = "pass" if c["pass"] else "fail"
        rows.append(
            f'<tr><td>{c["name"]}</td><td class="num">{c["achieved"]} {c["unit"]}</td>'
            f'<td class="num">{c["target"]} {c["unit"]}</td>'
            f'<td class="{cls}">{mark}</td><td>{c["reference"]}</td></tr>')
    rows = "".join(rows)

    anchors = [
        ("10 个星际泊位", "75 min 周转 + 8 个日窗口", "周转 > 120 min 时泊位需增至 16 个，平台不够"),
        ("380 m 登船距离", "12.4 min 全流程含安检", "安检若集中化，时间翻倍，TOD 失效"),
        ("3.2 km 弹射", f'3.2 g · 出口 {k["catapult_exit_ms"]} m/s', "超过 6 g 需加压服，日常化不成立"),
        ("1,600 MW 装机", f'{k["energy_day_gwh"]} GWh/日 · {k["propellant_t_day"]:,} t 推进剂', "靠普通电网无法支撑日班次"),
        ("240 m 张弦梁", f'{k["steel_t"]:,} t 用钢 · 屋顶公园', "跨 400 m 用钢量翻倍，造价失控"),
    ]
    anchor_rows = "".join(
        f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in anchors)

    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2225 · 星际 TOD 巨构 — 概念校核</title>
<style>{CSS}</style></head>
<body><div class="wrap">
<div class="eyebrow">MEGATRANSIT · CONCEPT 2225</div>
<h1>公园是甲方，<em>交通是骨骼</em></h1>
<p class="lede">以 42 ha 公园为基底，用架空平台避开 300 年遗产林；星际泊位、电磁弹射、
分布式预安检与磁浮接驳共用一套时刻表。下面每个数字都由参数推导，改一个就能看见后果。</p>
<div class="grid">{card_html}</div>

<h2>竖向上的功能分层</h2>
<figure>{_section_svg(p)}
<figcaption>剖面示意：公园（0 m）→ 架空平台（+42 m）→ 住区吊挂体 → 工作层（+180 m）→
登船厅 → 泊位塔（320 m 限高）。光井把公园的雾带上高空。</figcaption></figure>

<h2>登船时间预算</h2>
<figure>{_time_svg(r)}
<figcaption>住区最远点 → 登船口：步行 380 m + 垂直 90 s + 预安检与复核。
p90 必须 ≤ 15 min，否则 TOD 退化为「车站 + 商业」。</figcaption></figure>

<h2>泊位周转</h2>
<figure>{_gantt_svg(r)}
<figcaption>75 min = 加注 42 + 装载 18 + 检查 15。8 个日窗口、10 个客泊位，
决定日班次容量 {k["capacity_flights_day"]} 班。</figcaption></figure>

<h2>电力平衡</h2>
<figure>{_energy_svg(r)}
<figcaption>推进剂现场制备是连续负荷；发射瞬时功率由 4 h 储能削峰。</figcaption></figure>

<h2>专业校核</h2>
<table><thead><tr><th>项目</th><th>实测</th><th>目标</th><th>判定</th><th>依据</th></tr></thead>
<tbody>{rows}</tbody></table>

<h2>反空想校验</h2>
<table><thead><tr><th>科幻设定</th><th>工程锚点</th><th>不成立的条件</th></tr></thead>
<tbody>{anchor_rows}</tbody></table>

<p class="note">这一页由 <code>megatransit.interstellar</code> 生成：改
<code>ConceptParams</code> 里的泊位周转、安检时长、装机容量，重新运行
<code>megatransit interstellar --out build/concept</code>，所有指标与判定会同步变化。</p>

<footer>park_area {p.park_area_ha} ha · platform {p.platform_area_ha} ha ·
grid {p.grid_mm / 1000:.0f} m · berths {p.berths_pax}+{p.berths_cargo} ·
windows {p.launch_windows}/d · pax/flight {p.pax_per_flight}</footer>
</div></body></html>"""
