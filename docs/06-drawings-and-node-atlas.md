# 06 · 图纸系统与构造节点图集

## 1. 绘图模型

`detail/drawing.py` 是一个只做必要事情的 2D 绘图模型：

| 层 | 线宽 (mm) | 颜色 | 用途 |
|---|---|---|---|
| `cut` | 0.50 | 黑 | 剖切轮廓 |
| `visible` | 0.35 | 黑 | 可见轮廓 |
| `hidden` | 0.25 | 灰 | 不可见轮廓 |
| `centre` | 0.18 | 红 | 中心线 |
| `dim` | 0.18 | 蓝 | 尺寸线与标注 |
| `hatch` | 0.13 | 灰 | 材料填充 |
| `text` | 0.25 | 深 | 文字 |
| `frame` | 0.70 | 黑 | 图框与标题栏 |
| `accent` | 0.35 | 丹 | 遗产要素强调 |

### 1.1 坐标与比例

* 图面单位：**毫米**（A3 = 420 × 297）；
* `sheet.set_transform(ox, oy, scale)` 之后，所有图元用**真实建筑毫米**书写，
  由 `xy()` 统一换算 —— 于是"1:20"不是标签，而是真实比例；
* 文字高度直接用图面毫米（不随比例缩放），保证任何比例下都可读；
* `scale_bar()` 的长度由 `metres × 1000 × scale` 推导，缩印后仍能量取。

### 1.2 尺寸标注

`dim_h` / `dim_v` 生成：尺寸界线、尺寸线、实心箭头（SOLID 图元）、
居中文字（默认显示**模型毫米**真值）。标注文字永远与几何一致，
因为二者读的是同一组坐标。

## 2. 图集

| 图号 | 名称 | 比例 | 生成源 |
|---|---|---|---|
| N-01 | 巨柱—转换桁架铸钢节点 | 1:20 | `frame.column_*`、`frame.chord_*` |
| N-02 | 悬挂楼板吊杆节点 | 1:10 | `frame.hanger_d_mm`、`frame.slab_t_mm` |
| N-03 | 斗拱转译铸钢节点 | 1:10 | `CAI_FEN_TABLE` × `fen_mm` |
| N-04 | 屋面举折与檐口构造 | 1:500 + 1:10 | `juzhe_profile()` |
| N-05 | 幕墙—楼板连接 | 1:5 | 幕墙板厚、支座 |
| N-06 | 站台边缘与轨道 | 1:20 | `transit.*` |

### 2.1 N-03 的特殊性

N-03 是唯一一张**完全由比例表驱动**的图：栌斗 32 分、华拱 72 分、慢拱 92 分、
耍头 72 分、下昂 100 分/垂 45 分，纵向依次叠合，左侧画出 15 分/材的模数标尺。
把 `fen_mm` 从 24 改成 30，整张图所有尺寸与标注同步按比例放大 —— 不需要重画。

### 2.2 N-04 的双比例

一张图纸上放两个比例（1:500 剖面 + 1:10 檐口大样）是常规做法。
`Sheet.set_transform` 可以在同一张图上调用多次，
因此两个视图各自用自己的比例与原点，互不影响。

## 3. 输出格式

### 3.1 DXF R12（AC1009）

选择 R12 的理由：任何 CNC 后处理、任何 CAD、任何看图软件都无需转换即可打开。

* `$INSUNITS = 4`（毫米）；
* 图层表携带线宽（组码 370）与颜色（62）；
* 图元只用 `LINE` / `CIRCLE` / `TEXT` / `SOLID` 四种，兼容性最好；
* 文字使用组码 72 的对齐方式，与 SVG 的 `text-anchor` 语义对齐。

### 3.2 SVG

* `width="420mm" height="297mm" viewBox="0 0 420 297"` —— 打印即 1:1；
* 每个图元带 `stroke-width`，与 ISO 128 线宽组一致；
* 中文字体栈 `Inter, Segoe UI, PingFang SC` 保证跨平台；
* 可直接嵌入 HTML 报告（`<object type="image/svg+xml">`）。

## 4. 节点图的表达边界

* 焊缝用 ISO 2553 的简化符号（参考线 + 三角 + 焊脚尺寸），**不表达坡口细节**；
* 螺栓画中心线 + 圆 + 十字，不画螺纹；
* 铸钢节点用倒角轮廓表达，不做铸造工艺（冒口、拔模斜度）；
* 图上的材料标注（G20Mn5、S355J2、GL28h）与材料库一致，可反查 GWP 与密度。

这些边界在 [09](09-reproducibility-and-roadmap.md) 的"后续工作"中列为
"节点承载力验算"与"加工图深化"的前置条件。

## 5. 扩展一张新图

```python
from megatransit.detail.drawing import Sheet
from megatransit.detail.node_atlas import META


def n07(params):
    sheet = Sheet(title="新节点", drawing_no="N-07", scale_label="1:10")
    sheet.frame({**META, "title": "新节点", "drawing_no": "N-07", "scale": "1:10"})
    sheet.set_transform(80.0, 80.0, 0.1)      # 1:10
    sheet.rect(0, 0, 600, 300, "cut")          # 真实毫米
    sheet.hatch_rect(0, 0, 600, 300, 50, 45)
    sheet.dim_h(0, 600, 0, offset=-200)
    sheet.scale_bar(20, 24, 0.5)
    return sheet
```

把该函数加入 `build_atlas()` 的列表即可自动进入 `build/drawings/` 与报告图集。
