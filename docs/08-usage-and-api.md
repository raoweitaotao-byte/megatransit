# 08 · 使用说明与二次开发

## 1. 安装

```bash
python -m pip install -e .            # 仅运行
python -m pip install -e ".[dev]"     # 含 pytest / ruff
```

要求 Python ≥ 3.10，**无运行时依赖**。

## 2. CLI

```
megatransit build  [--out DIR] [--config FILE] [--no-render] [--strict]
megatransit verify [--json] [--config FILE]
megatransit params [--out FILE] [--config FILE]
megatransit --version
```

### 2.1 `build`

生成模型、图纸、分析与报告，并写 `manifest.json`。

```bash
megatransit build --out build --strict
```

| 选项 | 作用 |
|---|---|
| `--out` | 输出目录（默认 `build`） |
| `--config` | 参数 JSON；缺省用 `ProjectParams()` 默认值 |
| `--no-render` | 跳过 2.3 MB 级轴测 SVG，CI 快速通道用 |
| `--strict` | 任何性能项失败即返回码 1（默认仅审核失败才 1） |

### 2.2 `verify`

把几何量回来核对公差与流形，输出人读表或 JSON。退出码 0 = 通过。

### 2.3 `params`

打印/导出解析后的完整参数集（含 `derived` 派生量与 `fingerprint`）。

## 3. Python API

```python
from megatransit.params import ProjectParams, variant
from megatransit.model.scene import build_model
from megatransit.analysis import run_all, overall_pass
from megatransit.export import ifclite, obj, svg_axon
from megatransit.detail.node_atlas import build_atlas

params = ProjectParams()
model = build_model(params)

print(model.element_count, model.total_mass_kg / 1000, model.params.fingerprint())

results = run_all(params, model)
print(results["structure"]["utilisation_max"])
print(results["carbon"]["intensity_kg_m2"])
print(overall_pass(results))

svg = svg_axon.render(model, width=760, height=430,
                      camera=svg_axon.Camera(azimuth_deg=38, elevation_deg=26))
obj_text, mtl_text = obj.write_obj(model, "megatransit")
payload = ifclite.build(model)
```

### 3.1 遍历构件

```python
for element in model.elements:
    print(element.id, element.ifc_class, element.material_key,
          round(element.volume_m3, 3), round(element.mass_kg, 1))
```

### 3.2 只取某一专业

```python
deck = model.assembly("A-02")
print(len(deck.elements), deck.mass_kg)
```

## 4. 改参数：三种方式

### 4.1 改 JSON

```bash
# config/baseline.json 中修改后
megatransit build --config config/baseline.json --out build-alt
```

### 4.2 代码里派生（推荐用于方案比选）

```python
from dataclasses import replace

from megatransit.params import ProjectParams, FrameParams

fast = ProjectParams(frame=FrameParams(column_plate_mm=40.0))
alt = replace(fast, tolerance_class="f")
```

### 4.3 校验规则

所有参数在 `__post_init__` 中校验，非法组合立即抛 `ParamError`：

```python
from megatransit.params import GridParams

GridParams(bays_long=10)     # ParamError: bays_long must be an odd number >= 3
```

## 5. 扩展点

| 想做的事 | 改哪里 |
|---|---|
| 增加一种材料 | `model/materials.py::MATERIALS`（含密度、λ、GWP、颜色、标准号） |
| 增加一个构件族 | 在 `model/` 下新建模块，返回 `Assembly`，在 `scene.build_model` 注册 |
| 增加一项校核 | `analysis/` 下新建模块，返回 `Check` 列表（必须带 `reference`） |
| 增加一张图纸 | `detail/node_atlas.py` 新增函数并加入 `build_atlas()` |
| 增加导出格式 | `export/` 下新建模块，`cli.cmd_build` 中写文件 |
| 换气候区 | `params.environment`（城市、纬度、U 值限值、采光/混响目标） |
| 换结构体系 | `model/megaframe.py`，注意保持 `truss_members()` 的签名以便测试复用 |

## 6. 测试

```bash
pytest -q                     # 86 项
pytest tests/test_kernel.py   # 只跑几何内核
pytest -k heritage            # 只跑遗产转译
```

测试分四组：内核（体积/流形/变换）、参数与遗产（公差表、比例、举折）、
整模型与分析（装配、确定性、五项分析、审核）、导出与 CLI（OBJ/STL/DXF/SVG/IfcLite/端到端）。

## 7. 常见问题

**Q：为什么 OBJ 有几十万三角形？**
每个 `Solid` 的每个面做扇形三角化，5 210 个实体约 6 万面。这是精确 B-rep 的代价，
也是 STL/OBJ 能直接用于打印与渲染的原因。需要轻量时可只导出某个装配。

**Q：能导出 STEP / IFC 吗？**
当前输出 IfcLite（JSON 空间树）+ OBJ/STL。完整 STEP 需要 B-rep 内核（OCC），
属于路线图中的"外部内核适配"。

**Q：为什么柱网间距容许偏差是 ±24 mm？**
见 [05](05-tolerance-and-quality.md) §4：24 m 超出 DIN ISO 2768 的 4 m 上限，
按 EN 1090-2 取 L/1000。

**Q：`--strict` 和默认退出码有什么区别？**
默认只要求审核（几何/公差/遗产/交通）通过；`--strict` 还要求所有性能项通过。
CI 使用 `--strict`。
