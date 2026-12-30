# 贡献指南 · Contributing to MEGATRANSIT

感谢你愿意改进这个项目。本项目同时承载**工程**与**学术**两种严谨性要求，
因此贡献流程比一般脚本仓库略严格：任何改动都必须可复现、可审核、可回溯。

## 1. 开发环境

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
ruff check src tests
```

要求 Python ≥ 3.10。**运行时不引入任何第三方依赖**（这是本项目的硬约束：
模型必须在十年后的任何一台机器上仅凭标准库重建）。

## 2. 提交前自查清单

- [ ] `pytest -q` 全绿（86 项）
- [ ] `ruff check src tests` 无告警
- [ ] `megatransit verify` 输出 `PASS`
- [ ] 若改动影响几何：`manifest.json` 中的 `fingerprint` 变化已写入提交说明
- [ ] 若改动影响分析：`analysis/*.json` 中的数字变化在提交说明里给出前后对照
- [ ] 新增尺寸参数已进入 `params.py` 并带校验，未在建模代码中硬编码

## 3. 编码约定

| 约定 | 说明 |
|---|---|
| 单位 | 所有长度一律为 `float` 毫米，变量名以 `_mm` 结尾；面积/体积/质量在分析层换算 |
| 几何 | 只用 `kernel` 的构造器；不得绕过 `Solid` 的不变量校验 |
| 实体 | 凸平面、外向 CCW 绕序、每条边恰两个面；禁止自相交或零厚度壳 |
| 参数 | 新增参数必须写进数据类、加 `__post_init__` 校验、并在 `params.py` 中登记 |
| 分析 | 每个 `Check` 必须带 `reference`（条文号）；新公式须在 [docs/04](docs/04-performance-and-reproducibility.md) 写明假设 |
| 文档 | 中文为主，专业术语首次出现时附英文；数字必须能被代码复现 |
| 注释 | 解释「为什么」，不解释「是什么」；不要为显而易见的代码加注释 |

## 4. 提交信息

采用 Conventional Commits：

```
feat(heritage): 增加慢拱 92 分的第二跳转译
fix(kernel): 修正斜面实体平面度判定使用相对误差
docs(transit): 补充 GB 50157 站台宽度推导
test(tolerance): 覆盖 >4 m 尺寸的 EN 1090-2 分支
```

类型：`feat` `fix` `docs` `test` `refactor` `perf` `build` `ci` `chore`。
破坏参数含义的改动必须在正文写 `BREAKING CHANGE:` 并说明指纹影响。

## 5. 分支与评审

1. 从 `main` 切出 `feat/<slug>` 或 `fix/<slug>`；
2. 一个 PR 只做一件事，附「改了什么 / 为什么 / 如何验证」；
3. CI 必须全绿（Ubuntu + Windows，Python 3.10–3.12，lint + test + build + verify）；
4. 涉及几何/公差的改动需要至少一位维护者复核 `verify` 输出。

## 6. 学术诚信

* 引用《营造法式》《中国建筑史》《中国建筑彩画图案》等文献时，必须给出卷次/章节；
* 不得为让校核"通过"而调参到极限——若指标贴着限值，请在 PR 中说明理由；
* 不得引入无法追溯来源的材料常数：新常数须写明标准号或 EPD 出处。

## 7. 报告问题

提交 Issue 时请附：`manifest.json` 的 `fingerprint`、复现命令、期望与实际输出。
几何类问题请附 `megatransit verify --json` 的输出片段。

---

再次感谢。这个项目的价值不在于模型好看，而在于**每一个数字都能被下一个接手的人重新算一遍**。
