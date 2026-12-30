# MEGATRANSIT · 格构通衢

**参数化巨构交通综合体 — 交通运输工程 × 巨构建筑理论 × 林徽因建筑学术的三元耦合建模内核**

> 一个零第三方依赖（仅 Python 标准库）的参数化建模工程：从 24 m 巨柱网格出发，
> 生成 765 个构件、5 210 个水密实体、6 张 A3 构造大样、4 类性能校核与一份可复现的技术报告；
> 所有长度以 **毫米** 为单位，所有尺寸标注挂在 **DIN ISO 2768** / **EN 1090-2** 公差体系上，
> 并配有把建成几何**量回来**的自动审核。

```
264 m × 126 m × 48.7 m  ·  142 560 m²  ·  111 214 t  ·  602 kgCO₂e/m²  ·  fingerprint 654103ce3bee9f26
```

<p align="center">
  <img src="docs/assets/axon.svg" alt="MEGATRANSIT axonometric" width="900">
</p>

---

## 1. 这个项目在做什么

把三套彼此不相干的知识体系，压进同一组参数里：

| 知识体系 | 在本项目中的落点 | 可验证的东西 |
|---|---|---|
| **巨构建筑理论**（Friedman / Kurokawa / Archigram） | 2.4 m 焊接箱形巨柱、4 道 4.8 m 高转换桁架、楼板全悬挂、站台层 220 m 无柱 | 结构利用率、悬挂吊杆抗拉、挠度 |
| **交通运输专硕**（规划 / 场站 / 系统优化） | 4 座 220 m 岛式站台、6 线轨道、8 台扶梯、4 组核心筒 | 运能、站台宽度、6 min 疏散、5 min 换乘 |
| **林徽因学术脉络**（营造法式 / 中国建筑史 / 彩画） | 材分制斗拱铸钢节点、侧脚 1/100、生起 60 mm/间、举折 6 段递增 | 比例审计、举折闭合误差 0.000 mm |

三者的耦合点不是排版，而是**互相约束**：巨构给出 24 m 跨度，交通工程要求站台层无柱，
于是楼板必须悬挂；悬挂带来节点，节点按材分制放大为铸钢斗拱；斗拱出跳又把檐口推出 2.88 m，
反过来决定了屋面举折的起坡位置。

## 2. 快速开始

```bash
git clone https://github.com/OWNER/megatransit.git
cd megatransit
python -m pip install -e ".[dev]"

megatransit build --out build      # 模型 + 图纸 + 分析 + 报告（约 15 s）
megatransit verify                 # 几何/公差审核（CI 以此判定失败）
pytest -q                          # 86 项测试
```

生成的成果：

```
build/
├── model/
│   ├── megatransit.obj / .mtl     # 按材质分组的三角网格（mm）
│   ├── megatransit.stl            # 二进制 STL
│   ├── model.ifclite.json         # IfcLite 空间树（Project→Site→Building→Storey→Element）
│   └── parameters.json            # 解析后的完整参数集
├── drawings/
│   ├── N-01 … N-06 .dxf / .svg    # 6 张 A3 构造大样（ISO 7200 图框）
│   └── axon.svg / plan.svg        # 整体轴测 / 站台层平面
├── analysis/
│   ├── structure.json  transit.json  pedestrian.json
│   ├── environment.json  carbon.json  verify.json
├── report/index.html              # 单文件技术报告（无 JS）
└── manifest.json                  # 指纹 + 文件清单 + 耗时 + 版本
```

## 3. 结果一览（由 `manifest.json` 实测）

| 指标 | 数值 | 来源 |
|---|---|---|
| 构件 / 实体 | 765 / 5 210 | 模型遍历 |
| 建筑尺寸 | 266.4 × 126.0 × 48.7 m | 包围盒 |
| 结构质量 | 111 214 t（钢 41 401 t / 混凝土 64 526 t） | Σ 体积 × 密度 |
| 恒载（反算） | 7.66 kPa | 模型质量 / 建筑面积 |
| 巨柱轴压利用率 | 0.19 | EN 1993-1-1 §6.3.1.2 |
| 桁架挠度 | 5.8 mm / 限值 60 mm | L/400 |
| 站台候车密度 | 0.27 p/m² | GB 50157 |
| 站台疏散 | 264 s / 限值 360 s | GB 50016 §5.5.17 |
| 最不利换乘 | 2.85 min / 预算 5 min | Dijkstra + Fruin LOS C |
| 屋面 U 值 | 0.364 W/(m²K) / 限值 0.45 | GB 50189 |
| 混响时间 | 1.49 s（未处理 6.80 s） | Sabine |
| 隐含碳 A1–A3 | 85 751 tCO₂e / 602 kgCO₂e/m² | 模型质量 × EPD 均值 |
| 公差审核 | 6/6 项通过（最大偏差 0.000 mm） | DIN ISO 2768-m / EN 1090-2 |

> 这些数字不是写死的常量：它们全部从 `config/baseline.json` 推导，
> 改一个板厚，模型、图纸、分析表和报告同时变化。

## 4. 目录结构

```
src/megatransit/
├── units.py            毫米基准的量纲系统
├── tolerance.py        DIN ISO 2768-1/2 · EN 1090-2 · DIN 18202 · 公差链
├── params.py           参数数据类 + 校验 + SHA-256 指纹
├── verify.py           把几何量回来的审核器（公差/流形/遗产/交通）
├── cli.py              build / verify / params
├── kernel/             vec · profile · solid · mesh（凸平面 B-rep，水密保证）
├── model/              materials · entity · megaframe · floors · envelope · transit · heritage · scene
├── analysis/           structure · transit_capacity · pedestrian · environment · carbon
├── detail/             drawing（ISO 128 线型 + ISO 7200 图框）· node_atlas
├── export/             obj · stl · dxf · ifclite · svg_axon（正交轴测渲染器）
└── report/             html（单文件报告，无 JavaScript）
```

## 5. 几何内核为什么可信

* **单位唯一**：任何地方的长度都是 `float` 毫米，不存在 m/mm 混用。
* **实体不变量**：每个 `Solid` 在构造时校验「面共面 ≤ 0.001 mm」「体积为正」「每条边恰被 2 个面共享」。
  测试对全模型 5 210 个实体逐一断言 `is_closed()`。
* **凸平面限制**：型材（箱形柱、钢轨、幕墙龙骨）一律按**四块板**建模，
  这既让三角化精确，也符合钢箱柱的真实做法（4 块板、4 条全熔透焊缝）。
* **可复现**：参数序列化后取 SHA-256 前 16 位作为指纹，写入报告页眉、IfcLite 头部与清单；
  同一参数两次构建的构件 ID、质量、实体数完全一致（有测试）。

## 6. 三个"德国工业级"细节

1. **公差不是口号**。`tolerance.py` 内置 DIN ISO 2768-1 的 f/m/c/v 全表；
   超过 4 m 的尺寸自动切换到 EN 1090-2（L/1000，且不小于 3 mm）；
   `verify` 把柱网间距、站台尺寸、侧脚位移、板厚**从几何里量出来**再比对，
   并给出接口公差链的最坏值与 RSS 值。
2. **图纸是参数的下游**。N-03 斗拱大样直接读 `CAI_FEN_TABLE`（栱长 62/72/92 分、
   栱广 15/21 分、栌斗方 32 分），不是手绘线条；改 `fen_mm` 整张图按比例重画。
3. **分析有出处**。每一项校核都带条文号（EN 1993-1-1、GB 50157、GB 50016、GB 50189、
   GB 16899、EN 1090-2、BRE Digest 309、Sabine），并显式声明自己是筛选级、不是有限元。

## 7. 文档

| 文档 | 内容 |
|---|---|
| [docs/00-scope-and-standards.md](docs/00-scope-and-standards.md) | 范围、交付物、标准清单、单位与精度约定 |
| [docs/01-concept-three-bodies.md](docs/01-concept-three-bodies.md) | 三大知识体系的耦合逻辑 |
| [docs/02-megastructure-system.md](docs/02-megastructure-system.md) | 巨构结构体系与悬挂逻辑 |
| [docs/03-linhuiyin-translation.md](docs/03-linhuiyin-translation.md) | 林徽因学术的六条转译规则 |
| [docs/04-transit-engineering-basis.md](docs/04-transit-engineering-basis.md) | 交通设计基础与容量公式 |
| [docs/05-tolerance-and-quality.md](docs/05-tolerance-and-quality.md) | 公差体系与审核方法 |
| [docs/06-drawings-and-node-atlas.md](docs/06-drawings-and-node-atlas.md) | 图集说明与图层/线宽约定 |
| [docs/07-performance-models.md](docs/07-performance-models.md) | 结构/光/声/热/碳的公式与假设 |
| [docs/08-usage-and-api.md](docs/08-usage-and-api.md) | CLI、Python API、参数替换、二次开发 |
| [docs/09-reproducibility-and-roadmap.md](docs/09-reproducibility-and-roadmap.md) | 复现协议、指纹、已知边界与路线图 |

## 8. 边界声明

这是一个**设计阶段的可复现模型**，不是施工图，也不是有限元计算书：

* 结构为线弹性单构件筛选，不含整体屈曲、二阶效应、地震时程；
* 节点图表达几何与接口关系，焊缝符号为示意，未做节点承载力验算；
* 碳排使用行业均值 EPD（worldsteel / ICE），执行阶段须替换为产品级 EPD；
* 行人模型为确定性最短路，拥挤场景应接微观仿真复核。

## 9. 贡献与许可

贡献流程见 [CONTRIBUTING.md](CONTRIBUTING.md)，行为准则见 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。
代码与文档以 [Apache-2.0](LICENSE) 发布；引用本工作时请使用 [CITATION.cff](CITATION.cff)。

---

<p align="center"><sub>MEGATRANSIT · 以毫米为单位，以条文为依据，以可复现为底线。</sub></p>
