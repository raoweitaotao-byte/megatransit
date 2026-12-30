# Changelog

本项目遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。
参数含义发生不兼容变化时提升主版本号，并在条目中标注 `BREAKING`。

## [1.0.0] — 2026-12-30

首个可发布版本：完整的参数化建模工程、构造图集、性能分析、审核器与开源工程化配置。

### Added

- **几何内核**：`Vec3` / `Frame` / 凸平面 `Solid`（共面 ≤ 0.001 mm、正体积、边流形）、
  拉伸/扫掠/斜柱六面体、三角化与 OBJ/STL 写出，全部零第三方依赖。
- **参数体系**：`ProjectParams` 六大参数组（网格 / 标高 / 框架 / 交通 / 遗产 / 环境），
  带 `__post_init__` 校验与 SHA-256 指纹。
- **巨构主体**：12×6 巨柱网格（2.4 m 箱形柱、60 mm 板）、4 道 4.8 m 转换桁架、
  端跨交叉支撑、带生起的檐口圈梁。
- **悬挂楼板**：3 层 24 m 组合楼板舱 + Ø120 吊杆，实现站台层 220 m 无柱。
- **举折屋面**：6 段折屋、11 间 × 2 坡屋面舱、明间 ETFE 采光带、GL28h 椽与脊槫。
- **交通系统**：4 座 220 m 岛式站台、6 线轨道与钢轨、8 樘站台门、4 组核心筒、16 台扶梯。
- **遗产转译**：材分制斗拱 → 8 组铸钢节点（11 件/组）、侧脚 1/100、生起 60 mm/间、
  彩画丹青绿白色板。
- **性能分析**：EN 1993-1-1 筛选级结构验算、GB 50157/50016 容量与疏散、
  Dijkstra + Fruin 换乘评价、GB 50189 围护与 BRE 采光、Sabine 混响、A1–A3 碳排。
- **审核器**：把柱网、站台、侧脚、板厚从几何量回并与 DIN ISO 2768-m / EN 1090-2 比对。
- **图纸**：ISO 128 线型 + ISO 7200 图框的 2D 绘图模型，6 张 A3 大样，DXF R12 + SVG 双输出。
- **轴测渲染器**：正交投影 + 背面剔除 + 画家算法 + 平面着色的纯 Python SVG 渲染。
- **报告**：单文件 HTML 技术报告（内联 CSS、无 JS），12 个章节、条文化校核表。
- **工程化**：`pyproject.toml`、Makefile、GitHub Actions（3 OS × 3 Python）、
  86 项测试、Contributing、Code of Conduct、CITATION、Apache-2.0。

### Fixed

- Windows 控制台使用 legacy code page（cp936 / cp1252）时，`megatransit verify`
  打印中文审核表会抛 `UnicodeEncodeError`；该异常是 `ValueError` 子类，被 CLI 的
  统一错误处理器捕获，导致**本应通过的审核**返回非零退出码，CI 的 Windows 矩阵假失败。
  CLI 现在在入口强制 stdout/stderr 为 UTF-8（`errors="replace"`），行为与平台无关。

### Known limitations

- 结构为线弹性单构件筛选，不含整体屈曲、二阶效应与地震时程。
- 焊缝符号为示意，未做节点承载力计算。
- 碳排采用行业均值 EPD。
- 行人模型为确定性最短路，不含排队与拥挤传播。
