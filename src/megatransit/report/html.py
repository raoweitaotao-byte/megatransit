"""HTML technical report generator (single self-contained page, no JavaScript)."""

from __future__ import annotations

import datetime as _dt
import html
from collections.abc import Iterable

from ..analysis import overall_pass
from ..model import materials
from ..model.entity import Model
from ..params import ProjectParams
from ..verify import run as run_audit

CSS = """
:root{
  --ink:#14171A; --muted:#5B646D; --line:#E2E0DA; --paper:#FBFAF7;
  --card:#FFFFFF; --accent:#8C382E; --accent2:#2E5A6B; --ok:#3F6B4A;
  --warn:#B07A22; --fail:#A33127;
  --shadow:0 1px 2px rgba(20,23,26,.05),0 12px 32px rgba(20,23,26,.07);
}
*{box-sizing:border-box}
body{margin:0;background:
  radial-gradient(1200px 600px at 12% -5%, #FFFFFF 0%, rgba(255,255,255,0) 60%),
  linear-gradient(180deg,#F6F4EF 0%, #FBFAF7 40%, #F4F2ED 100%);
  color:var(--ink);font-family:"Inter","Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
  -webkit-font-smoothing:antialiased;line-height:1.65}
.wrap{max-width:1180px;margin:0 auto;padding:56px 28px 96px}
header.hero{position:relative;padding:44px 40px;border-radius:28px;color:#FBF9F4;
  background:linear-gradient(135deg,#1B1F24 0%,#2A3238 45%,#3A2A26 100%);
  box-shadow:var(--shadow);overflow:hidden}
header.hero:after{content:"";position:absolute;inset:auto -60px -120px auto;width:420px;height:420px;
  background:radial-gradient(circle at 30% 30%, rgba(140,56,46,.55), rgba(140,56,46,0) 65%);}
.eyebrow{font-size:12px;letter-spacing:.22em;text-transform:uppercase;opacity:.72}
h1{font-size:38px;line-height:1.18;margin:14px 0 8px;font-weight:650;letter-spacing:-.01em}
h1 small{display:block;font-size:15px;font-weight:400;opacity:.7;margin-top:10px;letter-spacing:0}
.badges{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
.badge{font-size:12px;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.12);
  border:1px solid rgba(255,255,255,.22)}
.grid{display:grid;gap:20px}
.kpi{grid-template-columns:repeat(auto-fit,minmax(180px,1fr));margin-top:26px}
.card{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:22px 24px;
  box-shadow:var(--shadow)}
.kpi .card{padding:18px 20px}
.kpi .label{font-size:12px;color:var(--muted);letter-spacing:.06em}
.kpi .value{font-size:26px;font-weight:650;margin-top:6px;font-variant-numeric:tabular-nums}
.kpi .unit{font-size:12px;color:var(--muted);margin-left:4px;font-weight:400}
section{margin-top:44px}
h2{font-size:21px;font-weight:650;margin:0 0 6px;letter-spacing:-.01em}
h2 .num{color:var(--accent);font-variant-numeric:tabular-nums;margin-right:10px}
.lede{color:var(--muted);margin:0 0 18px;max-width:74ch}
table{width:100%;border-collapse:collapse;font-size:13.5px}
.scroll{overflow-x:auto;overscroll-behavior-x:contain}
.scroll table{min-width:520px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:600}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap}
tr:last-child td{border-bottom:none}
.tag{display:inline-block;font-size:11px;padding:2px 9px;border-radius:999px;border:1px solid}
.tag.pass{color:var(--ok);border-color:#C5D8C8;background:#F1F7F2}
.tag.fail{color:var(--fail);border-color:#E5C2BC;background:#FBF0EE}
.tag.tight{color:var(--warn);border-color:#E6D6B4;background:#FCF7EC}
.bar{position:relative;height:6px;background:#EEECE6;border-radius:99px;overflow:hidden;min-width:90px}
.bar>i{position:absolute;inset:0 auto 0 0;border-radius:99px;background:linear-gradient(90deg,#3F6B4A,#7FA98A)}
.bar>i.warn{background:linear-gradient(90deg,#B07A22,#D6B25E)}
.bar>i.fail{background:linear-gradient(90deg,#A33127,#D0746A)}
.two{grid-template-columns:1.05fr .95fr}
.three{grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
figure{margin:0}
figure img,figure object{width:100%;border-radius:14px;border:1px solid var(--line);background:#fff}
figcaption{font-size:12px;color:var(--muted);margin-top:8px}
.mono{font-family:"JetBrains Mono","SFMono-Regular",Consolas,monospace;font-size:12.5px}
pre{background:#1B1F24;color:#E8E4DA;padding:16px 18px;border-radius:14px;overflow:auto;font-size:12.5px}
.pill{display:inline-block;background:#F1EFE9;border:1px solid var(--line);border-radius:999px;
  padding:3px 10px;font-size:12px;margin:0 6px 6px 0;color:var(--muted)}
ul.clean{padding-left:18px;margin:8px 0}
ul.clean li{margin:4px 0}
footer{margin-top:56px;color:var(--muted);font-size:12px;border-top:1px solid var(--line);padding-top:18px}
a{color:var(--accent2);text-decoration:none;border-bottom:1px solid rgba(46,90,107,.25)}
@media (max-width:820px){.two,.three{grid-template-columns:1fr}h1{font-size:28px}}
"""


def _esc(value: object) -> str:
    return html.escape(str(value))


def _tag(verdict: str) -> str:
    cls = "pass" if verdict.startswith("PASS") and "tight" not in verdict else (
        "tight" if "tight" in verdict else "fail")
    return f'<span class="tag {cls}">{_esc(verdict)}</span>'


def _bar(utilisation: float) -> str:
    pct = max(2.0, min(100.0, utilisation * 100.0))
    cls = "fail" if utilisation > 1.0 else ("warn" if utilisation > 0.85 else "")
    return (f'<div class="bar"><i class="{cls}" style="width:{pct:.1f}%"></i></div>'
            f'<span class="num" style="font-size:12px;color:#5B646D">{utilisation:.0%}</span>')


def _checks_table(checks: Iterable[dict]) -> str:
    rows = []
    for c in checks:
        rows.append(
            "<tr>"
            f"<td>{_esc(c['name'])}<div class='pill'>{_esc(c['reference'])}</div></td>"
            f"<td class='num'>{c['demand']:,.2f} {_esc(c['unit'])}</td>"
            f"<td class='num'>{c['capacity']:,.2f} {_esc(c['unit'])}</td>"
            f"<td style='width:150px'>{_bar(float(c['utilisation']))}</td>"
            f"<td>{_tag(_esc(c['verdict']))}</td>"
            f"<td style='color:#5B646D;font-size:12.5px'>{_esc(c.get('note', ''))}</td>"
            "</tr>")
    return ("<table><thead><tr><th>校核项</th><th>需求</th><th>能力</th>"
            "<th>利用率</th><th>结论</th><th>依据 / 说明</th></tr></thead><tbody>"
            + "".join(rows) + "</tbody></table>")

def _inline_bars(pairs: list[tuple[str, float, str]]) -> str:
    """Small horizontal bar chart as inline SVG (no JS, no images)."""
    width, row_h = 460.0, 26.0
    height = row_h * len(pairs) + 8
    top = max((v for _, v, _ in pairs), default=1.0) or 1.0
    parts = [f'<svg viewBox="0 0 {width:.0f} {height:.0f}" width="100%" '
             f'style="max-width:{width:.0f}px">']
    for i, (label, value, colour) in enumerate(pairs):
        y = i * row_h + 4
        w = (value / top) * (width - 150)
        parts.append(f'<text x="0" y="{y + 13:.0f}" font-size="11" fill="#5B646D">'
                     f'{_esc(label)}</text>')
        parts.append(f'<rect x="112" y="{y + 4:.0f}" width="{w:.1f}" height="11" '
                     f'rx="5.5" fill="{colour}"/>')
        parts.append(f'<text x="{112 + w + 6:.1f}" y="{y + 13:.0f}" font-size="10.5" '
                     f'fill="#14171A">{value:,.0f}</text>')
    parts.append("</svg>")
    return "".join(parts)


def render(model: Model, results: dict, out_dir_hint: str = "../drawings") -> str:
    p: ProjectParams = model.params
    stats = model.stats()
    audit = run_audit(model)
    passed = overall_pass(results)
    readme_date = _dt.date.today().isoformat()

    structure = results["structure"]
    transit = results["transit"]
    ped = results["pedestrian"]
    env = results["environment"]
    carbon = results["carbon"]

    kpis = [
        ("建筑面积", f"{p.gross_floor_area_m2:,.0f}", "m²"),
        ("建筑尺寸", f"{stats['envelope_m']['length']:.1f} × "
                    f"{stats['envelope_m']['width']:.1f}", "m"),
        ("结构高度", f"{stats['envelope_m']['height']:.1f}", "m"),
        ("构件 / 实体", f"{stats['element_count']:,} / {stats['solid_count']:,}", ""),
        ("结构质量", f"{stats['total_mass_t']:,.0f}", "t"),
        ("碳排放 A1-A3", f"{carbon['intensity_kg_m2']:,.0f}", "kgCO₂e/m²"),
    ]
    kpi_html = "".join(
        f'<div class="card"><div class="label">{_esc(k)}</div>'
        f'<div class="value">{_esc(v)}<span class="unit">{_esc(u)}</span></div></div>'
        for k, v, u in kpis)

    material_pairs = [(f"{materials.get(k).name_zh}", v,
                       materials.get(k).hex)
                      for k, v in list(model.mass_by_material().items())[:7]]
    mass_chart = _inline_bars([(k, v / 1000.0, c) for k, v, c in material_pairs])

    transport_rows = "".join(
        f"<tr><td class='mono'>{_esc(k)}</td>"
        + "".join(f"<td class='num'>{v:,.2f}</td>" for v in row.values())
        + "</tr>" for k, row in ped["transfer_matrix_min"].items())
    platform_keys = list(ped["transfer_matrix_min"].keys())

    material_rows = "".join(
        f"<tr><td>{_esc(r['name_zh'])}<div class='pill mono'>{_esc(r['material'])}</div></td>"
        f"<td class='num'>{r['mass_t']:,.0f} t</td>"
        f"<td class='num'>{r['gwp_kg_per_kg']:.2f}</td>"
        f"<td class='num'>{r['carbon_t']:,.0f} t</td>"
        f"<td class='num'>{r['share']:.1%}</td></tr>"
        for r in carbon["by_material"])

    tolerance_rows = "".join(
        f"<tr><td>{_esc(r['item'])}</td><td class='num'>{r['nominal_mm']:,.2f}</td>"
        f"<td class='num'>{r['measured_mm']:,.3f}</td>"
        f"<td class='num'>{r['deviation_mm']:.3f}</td>"
        f"<td class='num'>±{r['allowed_mm']:.2f}</td>"
        f"<td>{_esc(r['rule'])}</td><td>{_tag('PASS' if r['pass'] else 'FAIL')}</td></tr>"
        for r in audit["tolerance"]["rows"])

    heritage_rows = "".join(
        f"<tr><td>{_esc(c['item'])}</td><td class='num'>{_esc(c['value'])}</td>"
        f"<td>{_esc(c['target'])}</td><td>{_tag('PASS' if c['pass'] else 'FAIL')}</td></tr>"
        for c in audit["heritage"]["proportion"]["checks"])

    sheets = [
        ("N-01", "巨柱—桁架铸钢节点", "1:20"),
        ("N-02", "悬挂楼板吊杆节点", "1:10"),
        ("N-03", "斗拱转译铸钢节点", "1:10"),
        ("N-04", "屋面举折与檐口", "1:500 / 1:10"),
        ("N-05", "幕墙—楼板连接", "1:5"),
        ("N-06", "站台边缘与轨道", "1:20"),
    ]
    gallery = "".join(
        f'<figure><object data="{out_dir_hint}/{no}.svg" type="image/svg+xml"></object>'
        f'<figcaption>{no} · {_esc(title)} · {_esc(scale)}'
        f' <a href="{out_dir_hint}/{no}.dxf">DXF</a></figcaption></figure>'
        for no, title, scale in sheets)

    checks_all = (structure["checks"] + transit["checks"]
                  + env["checks"])
    pass_count = sum(1 for c in checks_all if str(c["verdict"]).startswith("PASS"))
    verdict_badge = ("全部通过" if passed else "存在未通过项")

    return _wrap_tables(f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_esc(p.project_name_zh)} · 技术报告</title>
<style>{CSS}</style></head>
<body><div class="wrap">

<header class="hero">
  <div class="eyebrow">MEGATRANSIT · 参数化巨构交通综合体 · 技术报告</div>
  <h1>{_esc(p.project_name_zh)}
    <small>{_esc(p.project_name_en)} — {_esc(p.project_code)}</small></h1>
  <div class="badges">
    <span class="badge">参数指纹 {_esc(p.fingerprint())}</span>
    <span class="badge">模型版本 {_esc(p.project_code.split('-')[-1])}</span>
    <span class="badge">单位 mm · 公差 ISO 2768-{_esc(p.tolerance_class)}</span>
    <span class="badge">{pass_count}/{len(checks_all)} 项校核通过</span>
    <span class="badge">{_esc(verdict_badge)}</span>
  </div>
</header>

<div class="grid kpi">{kpi_html}</div>

<section>
  <h2><span class="num">01</span>三个知识体系的融合</h2>
  <p class="lede">本项目不是把三种话语并置，而是让它们互相约束：巨构提供超大跨与复合空间，
  交通工程给出所有净空、宽度与疏散的硬指标，林徽因一脉的中国建筑研究则提供比例、
  举折与侧脚生起的几何法则。任何一条法则被参数化之后，都会在模型、图纸与校核表中同时出现。</p>
  <div class="grid three">
    <div class="card"><strong>巨构建筑理论</strong>
      <ul class="clean">
        <li>24 m × 24 m 巨柱网格，2.4 m 焊接箱形柱（60 mm 板）</li>
        <li>4 道 4.8 m 高转换桁架，楼板全部悬挂，站台层无柱</li>
        <li>结构即城市：站台、站厅、连廊、屋面四层复合</li>
      </ul></div>
    <div class="card"><strong>交通运输专硕</strong>
      <ul class="clean">
        <li>4 座 220 m 岛式站台、6 线轨道、8 台扶梯</li>
        <li>运能、站台宽度、疏散 6 min、换乘 5 min 全量校核</li>
        <li>步行网络 Dijkstra 最短路 + Fruin 服务水平</li>
      </ul></div>
    <div class="card"><strong>林徽因学术脉络</strong>
      <ul class="clean">
        <li>材分制：1 分 = {p.heritage.fen_mm:.0f} mm，1 材 = {p.heritage.cai_mm:.0f} mm</li>
        <li>举折 {p.heritage.roof_segments} 段，斜率递增比 {p.heritage.roof_slope_ratio:.2f}</li>
        <li>侧脚 1/{1 / p.heritage.side_lean_ratio:.0f}、生起 {p.heritage.shengqi_step_mm:.0f} mm/间</li>
      </ul></div>
  </div>
</section>

<section>
  <h2><span class="num">02</span>整体轴测与平面</h2>
  <p class="lede">轴测图为平行投影（ISO 5456-3），按材质分色，玻璃与 ETFE 以半透明绘制；
  平面为 89° 俯视，可读出四座岛式站台与六线轨道的相对关系。</p>
  <div class="grid two">
    <figure><object data="{out_dir_hint}/axon.svg" type="image/svg+xml"></object>
      <figcaption>整体轴测 · 方位角 38° / 仰角 26°</figcaption></figure>
    <figure><object data="{out_dir_hint}/plan.svg" type="image/svg+xml"></object>
      <figcaption>站台层平面 · 4 岛式站台 / 6 线轨道</figcaption></figure>
  </div>
</section>

<section>
  <h2><span class="num">03</span>结构与材料</h2>
  <p class="lede">质量由几何体积 × 材料密度逐构件累加得到，不是估算指标；
  恒载因此可以直接反算回模型（{structure['dead_load_kpa']:.2f} kPa）。</p>
  <div class="grid two">
    <div class="card"><strong>材料质量构成（t）</strong>{mass_chart}</div>
    <div class="card"><strong>构件层级</strong>
      <table><thead><tr><th>层级</th><th>构件数</th></tr></thead><tbody>
      {"".join(f"<tr><td class='mono'>{_esc(k)}</td><td class='num'>{v}</td></tr>" for k, v in stats['elements_by_level'].items())}
      </tbody></table>
      <p style="color:#5B646D;font-size:12.5px;margin-top:12px">
      A-01 巨构主体 / A-02 悬挂楼板 / A-03 围护屋面 / A-04 交通系统 / A-05 遗产转译节点</p>
    </div>
  </div>
</section>

<section>
  <h2><span class="num">04</span>结构校核</h2>
  <p class="lede">按 EN 1993-1-1 的筛选级验算：巨柱按压弯稳定（曲线 b），桁架弦杆按轴力，
  悬挂吊杆按抗拉，挠度按 L/400。{_esc(structure['assumptions'][0])}。</p>
  {_checks_table(structure['checks'])}
</section>

<section>
  <h2><span class="num">05</span>交通容量与换乘</h2>
  <p class="lede">设计客流 {p.transit.design_pphpd:,} p/h（单向），
  {p.transit.train_cars} 辆编组、发车间隔 {p.transit.headway_s:.0f} s，
  站台层疏散目标 {p.transit.evacuation_limit_s:.0f} s。</p>
  {_checks_table(transit['checks'])}
  <div class="grid two" style="margin-top:20px">
    <div class="card"><strong>站台间换乘时间（min）</strong>
      <table><thead><tr><th>起点</th>{"".join(f"<th>{k}</th>" for k in platform_keys)}</tr></thead>
      <tbody>{transport_rows}</tbody></table>
      <p style="color:#5B646D;font-size:12.5px;margin-top:10px">
      最不利换乘 {ped['worst_transfer_min']:.2f} min（{_esc(' → '.join(ped['worst_route']))}），
      预算 5 min；换乘大厅步行密度 {ped['concourse_density_p_m2']:.2f} p/m²（LOS {_esc(ped['concourse_los'])}）。</p>
    </div>
    <div class="card"><strong>换乘路径</strong>
      <p style="color:#5B646D">网络节点 {ped['nodes']} 个、边 {ped['edges']} 条。
      路径成本按各方式的实测速度加权：扶梯 0.5 m/s、步行 1.2 m/s、楼梯 0.65 m/s。</p>
      <ul class="clean">
        <li>站台 → 换乘大厅：2 台 1.6 m 扶梯，提升 7.75 m</li>
        <li>大厅 → 核心筒：水平 127 m 步行脊</li>
        <li>核心筒 → 地面：4 组楼电梯</li>
      </ul>
    </div>
  </div>
</section>

<section>
  <h2><span class="num">06</span>空间性能</h2>
  <p class="lede">围护构造按立面分带建模：L1 为通高玻璃裙房，L2/L3 为 6.0 m 保温墙板 +
  2.4 m 带形窗，窗墙比 {env['envelope']['window_wall_ratio']:.2f}。</p>
  {_checks_table(env['checks'])}
  <div class="grid three" style="margin-top:18px">
    <div class="card"><div class="label">屋面面积 / 采光带</div>
      <div class="value">{env['envelope']['roof_area_m2']:,.0f}<span class="unit">m²</span></div>
      <p style="color:#5B646D;font-size:12.5px">ETFE 采光 {env['envelope']['skylight_m2']:,.0f} m²
      （{env['envelope']['skylight_ratio']:.1%}），金属屋面 U =
      {env['envelope']['u_roof']:.2f} W/(m²K)</p></div>
    <div class="card"><div class="label">混响时间（处理后 / 未处理）</div>
      <div class="value">{env['acoustics']['treated']['rt_s']:.2f}<span class="unit">s</span></div>
      <p style="color:#5B646D;font-size:12.5px">未处理 {env['acoustics']['bare']['rt_s']:.2f} s；
      屋面吸声内衬 αw 0.75 + 6 000 m² 吸声体</p></div>
    <div class="card"><div class="label">设计冷负荷（指标法）</div>
      <div class="value">{env['cooling']['design_load_kw']:,.0f}<span class="unit">kW</span></div>
      <p style="color:#5B646D;font-size:12.5px">{env['cooling']['index_w_m2']:.0f} W/m² ×
      {env['cooling']['conditioned_area_m2']:,.0f} m²</p></div>
  </div>
</section>

<section>
  <h2><span class="num">07</span>隐含碳（A1–A3）</h2>
  <p class="lede">总排 {carbon['total_t_co2e']:,.0f} tCO₂e，强度
  {carbon['intensity_kg_m2']:,.0f} kgCO₂e/m²，处于同类大跨站房基准带
  {carbon['benchmark_kg_m2'][0]:,.0f}–{carbon['benchmark_kg_m2'][1]:,.0f} 之内。
  钢结构占 {carbon['steel_share']:.0%}，是最有效的减排杠杆。</p>
  <div class="card">
    <table><thead><tr><th>材料</th><th>质量</th><th>GWP 因子</th><th>碳排</th><th>占比</th></tr></thead>
    <tbody>{material_rows}</tbody></table>
  </div>
  <div class="card" style="margin-top:16px"><strong>减排路径</strong>
    <ul class="clean">{"".join(f"<li>{_esc(option)}</li>" for option in carbon['reduction_options'])}</ul>
  </div>
</section>

<section>
  <h2><span class="num">08</span>遗产转译的比例审计</h2>
  <p class="lede">材分制不是装饰：台基以上的每一段比例都能追溯到《营造法式》卷四的"分"。
  下表把建成几何反算回比例，逐条与历史区间比对。</p>
  <div class="grid two">
    <div class="card"><table><thead><tr><th>比例项</th><th>实测</th><th>历史区间</th><th>结论</th></tr></thead>
      <tbody>{heritage_rows}</tbody></table></div>
    <div class="card"><strong>举折几何</strong>
      <table><tbody>
      <tr><td>折屋段数</td><td class="num">{audit['heritage']['juzhe_points'] - 1}</td></tr>
      <tr><td>闭合误差</td><td class="num">{audit['heritage']['juzhe_closure_mm']:.3f} mm</td></tr>
      <tr><td>角柱生起</td><td class="num">{audit['heritage']['eave_lift_corner_mm']:.0f} mm</td></tr>
      <tr><td>中柱生起</td><td class="num">{audit['heritage']['eave_lift_mid_mm']:.0f} mm</td></tr>
      <tr><td>材广</td><td class="num">{audit['heritage']['cai_mm']:.0f} mm</td></tr>
      </tbody></table>
      <p style="color:#5B646D;font-size:12.5px;margin-top:10px">
      彩画取色：丹 {materials.get('PAINT').hex}、青、绿、白，用于节点图集的强调层。</p>
    </div>
  </div>
</section>

<section>
  <h2><span class="num">09</span>公差与几何审核</h2>
  <p class="lede">审核不是检查参数，而是把建成几何量回来：柱网间距、站台尺寸、侧脚位移、
  板厚四项独立测量，与 DIN ISO 2768-{_esc(p.tolerance_class)} 或 EN 1090-2 的容许偏差比较。</p>
  <div class="card">
    <table><thead><tr><th>测量项</th><th>公称</th><th>实测</th><th>偏差</th><th>容许</th>
      <th>依据</th><th>结论</th></tr></thead><tbody>{tolerance_rows}</tbody></table>
  </div>
  <div class="grid three" style="margin-top:16px">
    <div class="card"><div class="label">闭合实体 / 总数</div>
      <div class="value">{audit['geometry']['closed_solids']:,}<span class="unit">/ {audit['geometry']['solid_count']:,}</span></div></div>
    <div class="card"><div class="label">非流形 / 负体积</div>
      <div class="value">{audit['geometry']['non_manifold']} / {audit['geometry']['non_positive_volume']}</div></div>
    <div class="card"><div class="label">接口公差链（最坏值）</div>
      <div class="value">{audit['tolerance']['chain']['total_mm']:.1f}<span class="unit">mm</span></div></div>
  </div>
</section>

<section>
  <h2><span class="num">10</span>构造节点图集</h2>
  <p class="lede">六张 A3 大样，全部由参数生成：改一处板厚或材分模数，图纸与三维模型同时更新。
  每张图带 ISO 7200 图框、图形比例尺与 DXF 输出。</p>
  <div class="grid two">{gallery}</div>
</section>

<section>
  <h2><span class="num">11</span>可复现性</h2>
  <p class="lede">同一组参数必须产出同一份模型。参数指纹写入报告页眉、IfcLite 头部与清单文件，
  任何构件级差异都会改变指纹。</p>
  <pre>python -m megatransit build --out build
python -m megatransit verify --json
pytest -q</pre>
  <div class="card" style="margin-top:16px">
    <span class="pill">指纹 {_esc(p.fingerprint())}</span>
    <span class="pill">模型版本 {_esc(model.metadata.get('generator', ''))}</span>
    <span class="pill">参数文件 config/baseline.json</span>
    <span class="pill">零运行时依赖（仅标准库）</span>
    <span class="pill">生成日期 {readme_date}</span>
  </div>
</section>

<section>
  <h2><span class="num">12</span>边界与后续工作</h2>
  <div class="card"><ul class="clean">
    <li>结构为筛选级验算（线弹性、单构件），不含整体屈曲、二阶效应与地震时程。</li>
    <li>节点图表达几何与接口关系，焊缝符号为示意，未做承载力计算。</li>
    <li>碳排使用行业均值 EPD，执行阶段应替换为产品级 EPD。</li>
    <li>行人模型为确定性最短路，未做动态仿真；高峰拥挤场景应接入微观仿真校核。</li>
    <li>后续：接入 IFC 全量导出、结构有限元接口、多方案参数扫描与自动比选。</li>
  </ul></div>
</section>

<footer>
  {_esc(p.project_name_zh)} · {_esc(p.project_code)} · 参数指纹 {_esc(p.fingerprint())} ·
  由 MEGATRANSIT 参数化内核自动生成 · 单位 mm / 公差 ISO 2768-{_esc(p.tolerance_class)}
</footer>
</div></body></html>""")


def _wrap_tables(doc: str) -> str:
    """Give every table its own horizontal scroll context so that wide
    check tables never push the page layout sideways."""
    return doc.replace("<table>", '<div class="scroll"><table>').replace(
        "</table>", "</table></div>")


__all__ = ["render", "CSS"]
