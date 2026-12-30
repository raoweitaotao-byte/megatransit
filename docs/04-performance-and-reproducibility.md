# 性能、公差与复现

## 性能模型

结果见 `analysis/`。

- 结构：柱稳定 EN 1993-1-1 §6.3.1.2 曲线 b；桁架 `δ=5wL⁴/384EI`，限 L/400。
- 交通：运能 `n·C·3600/h`、站台长 `L≥n·L_car`（GB 50157）；疏散 `t=P/(37w)`（GB 50016）；换乘 Dijkstra（GB/T 51328）。
- 围护：面积加权 U（GB 50189）、采光 BRE 309、混响 Sabine（GB/T 50121）；碳排 `Σmᵢ·GWPᵢ/GFA`，均值 EPD。

基线：候车 0.27 p/m²（限 2.0）、疏散 264 s（限 360 s）、换乘 2.85 min（预算 5 min）。

## 公差

≤ 4 m 用 DIN ISO 2768-m；> 4 m 切 EN 1090-2，取 `max(3, L/1000)`，24 m 柱距即 ±24 mm；柱垂直度 H/1500。`verify` 从几何反算 6 项并断言每条边恰 2 面。

## 指纹与复现

指纹 = 参数 JSON 的 SHA-256 前 16 位，写入 `manifest.json` 与报告页眉。

```bash
python -m pip install -e ".[dev]"
megatransit build --out build --strict
megatransit verify
pytest -q
```

判据：指纹稳定、`verify.json` 的 `pass` 为 `true`。
