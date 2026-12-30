# MEGATRANSIT · 格构通衢

巨构交通综合体的参数化模型：三套知识体系压进同一组参数，改一个数，几何、图纸、性能与审核同步重算。

<p align="center">
  <img src="docs/assets/axon.svg" alt="MEGATRANSIT 轴测" width="900">
</p>

## 是什么

264 m × 120 m、4 层加重檐屋盖的换乘枢纽，脊高 52 m、角楼 66.5 m。24 m 巨柱网格落地，
站台层 220 m 连续无柱，中轴三间贯通为 72 m × 27 m 巨门洞；屋盖按宋式举折八折生成，
四角起翘，脊上立鸱尾。零运行时依赖，只用 Python 标准库；长度一律毫米，
几何为凸平面 B-rep，导出网格、A3 构造大样与多视角渲染。

## 三个知识体系如何咬合

- **巨构理论**：巨柱加转换桁架，楼板全悬挂，换来站台层无柱。
- **交通工程**：GB 50157 定站台与扶梯，疏散、换乘按条文校核。
- **林徽因学术**：材分制、侧脚、生起、举折，比例可回算可审计。

咬合不在排版：无柱要求迫使楼板悬挂，悬挂需要节点，节点按材分制放大，出跳再定檐口与起坡。

## 快速开始

```bash
python -m pip install -e ".[dev]"

megatransit build --out build   # 模型、6 张 A3 大样、分析、报告
megatransit verify              # 几何与公差审核
pytest -q
```

## 工程结构

```
src/megatransit/
├── params.py     参数数据类、校验、SHA-256 指纹
├── kernel/       凸平面 B-rep，水密不变量
├── model/        巨柱、悬挂楼板、重檐围护、交通、装饰族、台基角楼
├── analysis/     结构、容量、行人、环境、碳排
├── detail/       ISO 7200 图框与 6 张节点大样
└── export/       OBJ、STL、DXF、IfcLite、透视/轴测/爆炸渲染
```

文档：[概念](docs/01-concept.md) · [体系](docs/02-system.md) · [遗产](docs/03-heritage.md) · [性能与复现](docs/04-performance-and-reproducibility.md)

## 许可与引用

代码与文档以 [Apache-2.0](LICENSE) 发布；贡献流程见 [CONTRIBUTING.md](CONTRIBUTING.md)。
引用本工作请用 [CITATION.cff](CITATION.cff)。
