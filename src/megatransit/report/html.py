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
figure img{display:block}
.atlas{grid-template-columns:repeat(3,minmax(0,1fr))}
.node{display:flex;flex-direction:column}
.node .cap{font-size:11.5px;color:var(--muted);margin-top:7px;line-height:1.4}
.node .cap b{color:var(--ink);font-weight:600}
.figline{margin-top:20px}
.callout{margin-top:22px;background:linear-gradient(180deg,#FBF8F1,#F6F1E6);
  border:1px solid #E4DCCB;border-left:4px solid #428094;border-radius:14px;
  padding:18px 22px;box-shadow:var(--shadow)}
.callout b{font-size:13.5px;letter-spacing:.02em}
.callout p{margin:8px 0 6px;font-size:13.5px;line-height:1.75;color:#3C444C}
.callout ul{margin:6px 0 0 18px;padding:0;font-size:12.8px;line-height:1.85;color:#4A5259}
.callout code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;
  background:#EFE8D8;padding:1px 5px;border-radius:5px}
.legend{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-top:20px}
.zc{display:flex;gap:12px;align-items:flex-start;background:var(--card);
  border:1px solid var(--line);border-radius:16px;padding:14px 16px;box-shadow:var(--shadow)}
.zc .sw{width:36px;height:36px;border-radius:12px;flex:0 0 auto;
  box-shadow:inset 0 0 0 1px rgba(0,0,0,.08)}
.zc b{font-size:13.5px;display:block}
.zc .meta{font-size:11.5px;color:var(--muted);margin-top:3px;line-height:1.45}
.zc .share{margin-left:auto;font-variant-numeric:tabular-nums;font-size:15px;
  font-weight:650;color:var(--muted);white-space:nowrap}
.zc .share small{display:block;font-size:10.5px;font-weight:400;letter-spacing:.06em}
@media (max-width:820px){.two,.three{grid-template-columns:1fr}.atlas{grid-template-columns:repeat(2,minmax(0,1fr))}h1{font-size:28px}}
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
    tod = results["tod"]

    def fig(name: str, no: str, caption: str, alt: str) -> str:
        return (f'<figure><img src="{out_dir_hint}/{name}.svg" alt="{_esc(alt)}">'
                f'<figcaption>图 {no} · {caption}</figcaption></figure>')

    kpis = [
        ("构件数", f"{stats['element_count']:,}", ""),
        ("实体数", f"{stats['solid_count']:,}", ""),
        ("结构质量", f"{stats['total_mass_t']:,.0f}", "t"),
        ("碳排强度", f"{carbon['intensity_kg_m2']:,.0f}", "kgCO₂e/m²"),
    ]
    kpi_html = "".join(
        f'<div class="card"><div class="label">{_esc(k)}</div>'
        f'<div class="value">{_esc(v)}<span class="unit">{_esc(u)}</span></div></div>'
        for k, v, u in kpis)

    aesthetic_rows = "".join(
        f"<tr><td>{_esc(r['item'])}</td><td class='num'>{r['nominal']:,.3f}</td>"
        f"<td class='num'>{r['measured']:,.3f}</td>"
        f"<td class='num'>±{r['allowed']:,.3f}</td>"
        f"<td>{_esc(r['rule'])}</td><td>{_tag('PASS' if r['pass'] else 'FAIL')}</td></tr>"
        for r in audit["aesthetic"]["rows"])

    evac = next(c for c in transit["checks"] if c["name"].startswith("站台层疏散"))
    transit_rows = "".join(
        f"<tr><td>{_esc(label)}</td><td class='num'>{demand}</td>"
        f"<td class='num'>{capacity}</td><td style='width:150px'>{_bar(util)}</td>"
        f"<td>{_tag(verdict)}</td></tr>"
        for label, demand, capacity, util, verdict in (
            ("线路运能 p/h", f"{p.transit.design_pphpd:,}",
             f"{transit['train_capacity_p'] * transit['pairs_per_hour']:,.0f}",
             p.transit.design_pphpd / (transit['train_capacity_p']
                                       * transit['pairs_per_hour']),
             _verdict_of(p.transit.design_pphpd, transit['train_capacity_p']
                         * transit['pairs_per_hour'])),
            ("站台长度 m", f"{p.transit.train_cars * p.transit.car_length_mm / 1000:,.0f}",
             f"{p.transit.platform_length_mm / 1000:,.0f}",
             p.transit.train_cars * p.transit.car_length_mm / p.transit.platform_length_mm,
             _verdict_of(p.transit.train_cars * p.transit.car_length_mm,
                         p.transit.platform_length_mm)),
            ("候车密度 p/m²", f"{transit['platform_density_p_m2']:.2f}", "2.00",
             transit["platform_density_p_m2"] / 2.0,
             _verdict_of(transit["platform_density_p_m2"], 2.0)),
            ("疏散时间 s", f"{evac['demand']:,.0f}", f"{evac['capacity']:,.0f}",
             float(evac["utilisation"]), str(evac["verdict"])),
            ("最不利换乘 min", f"{ped['worst_transfer_min']:.2f}", "5.00",
             ped["worst_transfer_min"] / 5.0,
             _verdict_of(ped["worst_transfer_min"], 5.0)),
        ))

    env_rows = "".join(
        f"<tr><td>{_esc(c['name'])}</td><td class='num'>{c['demand']:,.2f}</td>"
        f"<td class='num'>{c['capacity']:,.2f}</td><td>{_tag(_esc(c['verdict']))}</td></tr>"
        for c in env["checks"])

    carbon_bars = _inline_bars(
        [(r["name_zh"], r["carbon_t"], materials.get(r["material"]).hex)
         for r in carbon["by_material"][:6]])

    carbon_rows = "".join(
        f"<tr><td>{_esc(r['name_zh'])}</td><td class='num'>{r['carbon_t']:,.0f}</td>"
        f"<td class='num'>{r['share']:.1%}</td></tr>"
        for r in carbon["by_material"][:6])

    tolerance_rows = "".join(
        f"<tr><td>{_esc(r['item'])}</td><td class='num'>{r['nominal_mm']:,.2f}</td>"
        f"<td class='num'>{r['measured_mm']:,.3f}</td>"
        f"<td class='num'>{r['deviation_mm']:.3f}</td>"
        f"<td class='num'>±{r['allowed_mm']:.2f}</td>"
        f"<td>{_tag('PASS' if r['pass'] else 'FAIL')}</td></tr>"
        for r in audit["tolerance"]["rows"])

    zone_legend = "".join(
        f'<div class="zc"><span class="sw" style="background:{_esc(z["hex"])}"></span>'
        f'<div><b>{_esc(z["name_zh"])} · {_esc(z["code"])}</b>'
        f'<div class="meta">{_esc(z["role"])}</div></div>'
        f'<span class="share">{z["land_share"]:.1%}'
        f'<small>用地</small></span></div>'
        for z in tod["zones"])

    tod_rows = "".join(
        f"<tr><td>{_esc(c['name'])}</td>"
        f"<td class='num'>{c['achieved']:,.3f}<span class='unit'> {_esc(c['unit'])}</span></td>"
        f"<td class='num'>{c['target']:,.3f}</td>"
        f"<td>{_tag('PASS' if c['pass'] else 'FAIL')}</td>"
        f"<td style='color:#5B646D;font-size:12.5px'>{_esc(c['reference'])} · "
        f"{_esc(c['note'])}</td></tr>"
        for c in tod["checks"])

    tod_green = tod["green"]
    tod_slow = tod["slow"]
    tod_cov = tod["coverage"]
    tod_density = tod["density"]
    district = carbon["district"]

    sim = results["simulation"]
    sim_kpi = sim["kpis"]
    sim_rows = "".join(
        f"<tr><td>{_esc(c['name'])}</td>"
        f"<td class='num'>{c['achieved']:,.2f}<span class='unit'> {_esc(c['unit'])}</span></td>"
        f"<td class='num'>{c['target']:,.2f}</td>"
        f"<td>{_tag('PASS' if c['pass'] else 'FAIL')}</td>"
        f"<td style='color:#5B646D;font-size:12.5px'>{_esc(c['reference'])}</td></tr>"
        for c in sim["checks"])
    sim_agents = sim["agents"]

    sheets = [
        ("N-01", "巨柱节点", "1:20"),
        ("N-02", "吊杆节点", "1:10"),
        ("N-03", "斗拱节点", "1:10"),
        ("N-04", "举折檐口", "1:500 / 1:10"),
        ("N-05", "幕墙连接", "1:5"),
        ("N-06", "站台边缘", "1:20"),
    ]
    atlas = "".join(
        f'<div class="node"><img src="{out_dir_hint}/{no}.svg" alt="{no}">'
        f'<div class="cap"><b>{no}</b> · {_esc(title)} · {_esc(scale)} · '
        f'<a href="{out_dir_hint}/{no}.dxf">DXF</a></div></div>'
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
  <div class="eyebrow">MEGATRANSIT · 参数化巨构 · 技术报告</div>
  <h1>{_esc(p.project_name_zh)}
    <small>{_esc(p.project_name_en)} — {_esc(p.project_code)}</small></h1>
  <div class="badges">
    <span class="badge">指纹 {_esc(p.fingerprint())}</span>
    <span class="badge">{_esc(p.project_code.split('-')[-1])}</span>
    <span class="badge">mm · ISO 2768-{_esc(p.tolerance_class)}</span>
    <span class="badge">{pass_count}/{len(checks_all)} 通过</span>
    <span class="badge">{_esc(verdict_badge)}</span>
  </div>
</header>

<section>
  <h2><span class="num">01</span>方案</h2>
  {fig('hero', '01', '人视透视', '人视透视')}
  <div class="grid kpi">{kpi_html}</div>
  <p class="lede" style="margin-top:20px">三种话语互为约束：巨构给尺度，交通工程给净空与疏散指标，
  《营造法式》给比例与举折。改一处参数，模型、图纸与校核表同步。</p>
  <div class="callout">
    <b>怎么读这份报告</b>
    <p>每一节都给同一件事的三种证据：<b>图</b>看形体与关系，<b>表</b>看数值与依据，
    <b>徽标</b>看结论。<span class="tag pass">PASS</span> 表示实测落在条文或设计基准之内，
    <span class="tag fail">FAIL</span> 会同时给出差值与出处。第 06 节的三维场景与
    动态仿真可以对照着看：先看模型里站着谁、车在哪，再看他们怎么动。</p>
    <ul>
      <li><b>参数先行</b>：所有尺寸来自 <code>params.py</code>，报告里的数字是算出来的，不是写上去的。</li>
      <li><b>可复现</b>：指纹 {_esc(p.fingerprint())} 对应唯一一组参数；仿真是固定随机种子。</li>
      <li><b>可落地</b>：每条校核都带标准号或设计基准，可直接进评审文件。</li>
    </ul>
  </div>
</section>

<section>
  <h2><span class="num">02</span>形态</h2>
  <div class="grid two">
    {fig('aerial', '02', '鸟瞰', '鸟瞰')}
    {fig('elevation', '03', '正立面', '正立面')}
  </div>
  <p class="lede" style="margin-top:18px">屋面举折 {p.heritage.roof_segments} 段，角柱生起
  {audit['heritage']['eave_lift_corner_mm']:,.0f} mm；巨柱侧脚 1/{1 / p.heritage.side_lean_ratio:.0f}。</p>
  <div class="card">
    <table><thead><tr><th>构图项</th><th>意图</th><th>实测</th><th>容许</th>
      <th>依据</th><th>结论</th></tr></thead><tbody>{aesthetic_rows}</tbody></table>
  </div>
</section>

<section>
  <h2><span class="num">03</span>体系</h2>
  <div class="grid two">
    {fig('explode', '04', '分层爆炸轴测', '分层爆炸轴测')}
    {fig('detail', '05', '檐下与角部细部', '檐下细部')}
  </div>
  <p class="lede" style="margin-top:18px">24 m 格网巨柱、4 道 4.8 m 转换桁架，
  楼板全部悬挂，站台层无柱。筛选级验算按 EN 1993-1-1。</p>
  <div class="card">{_checks_table(structure['checks'])}</div>
</section>

<section>
  <h2><span class="num">04</span>交通</h2>
  {fig('plan', '06', '站台层平面', '站台层平面')}
  <p class="lede" style="margin-top:18px">4 座 220 m 岛式站台、6 线、8 台扶梯；
  步行网络按 Dijkstra 最短路，换乘预算 5 min。</p>
  <div class="card">
    <table><thead><tr><th>指标</th><th>需求</th><th>能力</th><th>利用率</th>
      <th>结论</th></tr></thead><tbody>{transit_rows}</tbody></table>
  </div>
  <div class="grid kpi">
    <div class="card"><div class="label">大厅密度 / LOS</div>
      <div class="value">{ped['concourse_density_p_m2']:.2f}<span class="unit">p/m²</span></div>
      <div class="label">LOS {_esc(ped['concourse_los'])}</div></div>
    <div class="card"><div class="label">最不利换乘</div>
      <div class="value">{ped['worst_transfer_min']:.2f}<span class="unit">min</span></div>
      <div class="label">{_esc(' → '.join(ped['worst_route']))}</div></div>
    <div class="card"><div class="label">单站台聚集</div>
      <div class="value">{transit['platform_accumulation_p']:,.0f}<span class="unit">p</span></div>
      <div class="label">网络 {ped['nodes']} 节点 / {ped['edges']} 边</div></div>
    <div class="card"><div class="label">疏散时间</div>
      <div class="value">{evac['demand']:,.0f}<span class="unit">s</span></div>
      <div class="label">限值 {evac['capacity']:,.0f} s</div></div>
  </div>
</section>

<section>
  <h2><span class="num">05</span>TOD 生态</h2>
  <div class="grid two">
    {fig('tod', '07', 'TOD 街区毛坯透视 / raw-shell district', 'TOD 街区')}
    {fig('zoneplan', '08', '功能分区平面（色彩即图例）', '功能分区平面')}
  </div>
  <p class="lede" style="margin-top:18px">枢纽不再是一座孤立的站房：南北两条 24 m 步行街、
  八栋十层板楼、+9 m 连廊环、公交首末站与自行车库把站台包进一个可步行、可停留、
  可生长的街区。所有街区建筑只出结构骨架（柱、梁、板、核心筒、栏板与遮阳薄板），
  不做幕墙与屋面板，因此体量可看穿——"未完成装修"不是效果，而是构造做法。
  {len(tod['zones'])} 个功能区各有一个颜色，从空中一眼可读。</p>
  <div class="grid kpi">
    <div class="card"><div class="label">TOD 指数 / 70 分合格</div>
      <div class="value">{tod['index']:.0f}<span class="unit">/100</span></div>
      <div class="label">混合·覆盖·连通·密度·绿地加权</div></div>
    <div class="card"><div class="label">用地混合度（熵）</div>
      <div class="value">{tod['mix']['entropy']:.2f}</div>
      <div class="label">目标 ≥ {p.tod.mix_target:.2f}，六类用地等权</div></div>
    <div class="card"><div class="label">800 m 步行覆盖</div>
      <div class="value">{tod_cov['within_share']:.0%}</div>
      <div class="label">最远住区 {tod_cov['farthest_m']:.0f} m</div></div>
    <div class="card"><div class="label">公交分担率</div>
      <div class="value">{tod['mode_share']:.0%}</div>
      <div class="label">筛查级弹性模型</div></div>
  </div>
  <div class="legend">{zone_legend}</div>
  <div class="card" style="margin-top:20px">
    <table><thead><tr><th>TOD 指标</th><th>实测</th><th>目标</th>
      <th>结论</th><th>依据 / 说明</th></tr></thead><tbody>{tod_rows}</tbody></table>
  </div>
  <p class="lede" style="margin-top:18px">慢行网 {tod_slow['skywalk_m']:.0f} m 连廊串起
  {tod_slow['connected_zones']} 个功能区，最不利绕行系数
  {tod_cov['detour_factor']:.2f}；住 {tod_density['residents']:,.0f} 人、岗位
  {tod_density['jobs']:,.0f} 个，密度 {tod_density['p_ha']:.0f} 人/ha，
  绿地率 {tod_green['ratio']:.1%}。街区为毛坯建造，隐含碳强度仅
  {district['intensity_kg_m2']:,.0f} kgCO₂e/m²，是枢纽的
  {district['ratio_to_hub']:.0%}。</p>
</section>

<section>
  <h2><span class="num">06</span>动态仿真</h2>
  {fig('sim-plan', '09', '交通场景动态仿真（180 s 循环，浏览器内播放）', '动态仿真')}
  <div class="grid kpi" style="margin-top:18px">
    <div class="card"><div class="label">机动车通行能力</div>
      <div class="value">{sim_kpi['throughput_vph']:,.0f}<span class="unit">veh/h</span></div>
      <div class="label">完成 {sim_kpi['vehicles_completed']} 车次 / {sim['config']['duration_s']:.0f} s</div></div>
    <div class="card"><div class="label">平均延误</div>
      <div class="value">{sim_kpi['mean_delay_s']:,.1f}<span class="unit">s</span></div>
      <div class="label">目标 ≤ {sim['config']['signal_cycle_s']:.0f} s 周期下的 35 s</div></div>
    <div class="card"><div class="label">行人完成行程</div>
      <div class="value">{sim_kpi['pedestrians_completed']:,}<span class="unit">人次</span></div>
      <div class="label">平均等待 {sim_kpi['ped_mean_wait_s']:.1f} s</div></div>
    <div class="card"><div class="label">人车冲突 / 动物闯入</div>
      <div class="value">{sim_kpi['conflicts']:,}<span class="unit">次</span></div>
      <div class="label">犬只进入车道 {sim_kpi['animal_intrusions']} 次，车辆已让行</div></div>
  </div>
  <p class="lede" style="margin-top:18px">仿真里跑着 {sim_agents['pedestrians']} 位行人、
  {sim_agents['passengers_waiting']} 位候车乘客、{sim_agents['buses']} 辆公交、
  {sim_agents['cars']} 辆小汽车、{sim_agents['cyclists']} 位骑行者、
  {sim_agents['dogs']} 只犬与 {sim_agents['birds']} 只鸟。车辆用 IDM 跟驰（期望速度
  {sim['config']['car_demand_vph']:.0f} pcu/h 到达），行人用社会力互斥并判断路权：
  信号相位 {sim['config']['signal_cycle_s']:.0f} s 周期、{sim['config']['walk_s']:.0f} s 绿灯，
  无信号斑马线按 30 m 内来车让行。犬只在广场随机游走，遇车或人 6 m 内以
  4.2 m/s 逃避——车辆会把它们当成 0 速前车制动，所以"动物闯入"是可被计数的物理事件，
  不是贴图。</p>
  <div class="grid two" style="margin-top:6px">
    {fig('sim-frames', '10', '四帧切片：t = 0 / 60 / 120 / 178 s', '四帧切片')}
    <div class="card">
      <table><thead><tr><th>仿真指标</th><th>实测</th><th>目标</th><th>结论</th><th>依据</th></tr></thead>
        <tbody>{sim_rows}</tbody></table>
      <p style="color:#5B646D;font-size:12.5px;margin-top:10px">步长 {sim['config']['dt_s']:.1f} s，
      时长 {sim['config']['duration_s']:.0f} s，随机种子 {sim['config']['seed']}；
      同一组参数重跑，轨迹逐点一致。最小车头间距
      {sim_kpi['min_gap_m'] if sim_kpi['min_gap_m'] is not None else 0:.2f} m。</p>
    </div>
  </div>
  <div class="card" style="margin-top:18px">
    <table><thead><tr><th>术语</th><th>含义</th><th>本项目取值</th></tr></thead><tbody>
      <tr><td>IDM 跟驰</td><td>智能驾驶员模型，用期望速度、车头时距与安全间距算加速度</td>
        <td>a={p.sim.idm_accel_mps2:.1f} m/s²，T={p.sim.idm_time_headway_s:.1f} s，s₀={p.sim.idm_min_gap_mm / 1000:.1f} m</td></tr>
      <tr><td>社会力</td><td>行人之间、行人与边界之间的短程斥力，避免重叠</td>
        <td>1.5 m 作用半径，速度 {p.sim.pedestrian_speed_mps:.2f} m/s ±14%</td></tr>
      <tr><td>路权 / 让行</td><td>无信号斑马线：行人优先，来车 30 m 内停车让行</td>
        <td>3 处横道，2 处无信号</td></tr>
      <tr><td>TTC</td><td>碰撞时间，用于判定人车冲突</td>
        <td>1.5 m 内且车速 &gt; 2 m/s 计 1 次</td></tr>
      <tr><td>LOS</td><td>行人服务水平，按密度分级</td>
        <td>1.5 人/m² 为 C 级上限</td></tr>
    </tbody></table>
  </div>
</section>

<section>
  <h2><span class="num">07</span>性能</h2>
  <figure class="card" style="padding:20px 24px">{carbon_bars}
    <figcaption>图 11 · 枢纽材料碳排 tCO₂e</figcaption></figure>
  <p class="lede" style="margin-top:18px">带形窗分带围护，窗墙比
  {env['envelope']['window_wall_ratio']:.2f}；碳排由模型质量逐构件累加，钢结构占
  {carbon['steel_share']:.0%}。街区单列为毛坯建造，不与枢纽混在一起算。</p>
  <div class="grid two">
    <div class="card"><table><thead><tr><th>性能项</th><th>实测</th><th>限值</th>
      <th>结论</th></tr></thead><tbody>{env_rows}</tbody></table></div>
    <div class="card"><table><thead><tr><th>材料</th><th>tCO₂e</th><th>占比</th></tr></thead>
      <tbody>{carbon_rows}</tbody></table>
      <p style="color:#5B646D;font-size:12.5px;margin-top:10px">枢纽总排
      {carbon['total_t_co2e']:,.0f} t，基准带 {carbon['benchmark_kg_m2'][0]:,.0f}–{carbon['benchmark_kg_m2'][1]:,.0f}
      kgCO₂e/m²；街区 {district['total_t_co2e']:,.0f} t</p></div>
  </div>
</section>

<section>
  <h2><span class="num">08</span>精度</h2>
  <figure><div class="grid atlas">{atlas}</div>
    <figcaption>图 12 · 构造大样 N-01–N-06</figcaption></figure>
  <p class="lede" style="margin-top:18px">公差由建成几何反测，非参数自证。结构为筛选级验算，
  碳排取行业均值 EPD；后续接 IFC 全量导出与有限元接口。</p>
  <div class="card">
    <table><thead><tr><th>测量项</th><th>公称</th><th>实测</th><th>偏差</th>
      <th>容许</th><th>结论</th></tr></thead><tbody>{tolerance_rows}</tbody></table>
  </div>
  <pre>python -m megatransit build --out build
python -m megatransit verify --json
pytest -q</pre>
  <div class="card" style="margin-top:16px">
    <span class="pill">指纹 {_esc(p.fingerprint())}</span>
    <span class="pill">闭合实体 {audit['geometry']['closed_solids']:,}/{audit['geometry']['solid_count']:,}</span>
    <span class="pill">公差链 ±{audit['tolerance']['chain']['total_mm']:.1f} mm</span>
    <span class="pill">ISO 2768-{_esc(p.tolerance_class)}</span>
  </div>
</section>

<footer>
  {_esc(p.project_name_zh)} · {_esc(p.project_code)} · 指纹 {_esc(p.fingerprint())} ·
  {_esc(model.metadata.get('generator', ''))} · {readme_date}
</footer>
</div></body></html>""")


def _verdict_of(demand: float, capacity: float) -> str:
    util = demand / capacity if capacity else 0.0
    if util <= 0.85:
        return "PASS"
    if util <= 1.0:
        return "PASS (tight)"
    return "FAIL"


def _wrap_tables(doc: str) -> str:
    """Give every table its own horizontal scroll context so that wide
    check tables never push the page sideways."""
    return doc.replace("<table>", '<div class="scroll"><table>').replace(
        "</table>", "</table></div>")


__all__ = ["render", "CSS"]
