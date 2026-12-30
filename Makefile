.PHONY: help install build verify test lint format clean release

PY ?= python

help:
	@echo "MEGATRANSIT — 参数化巨构交通综合体"
	@echo ""
	@echo "  make install   安装开发依赖 (pip install -e '.[dev]')"
	@echo "  make build     生成完整成果 (模型/图纸/分析/报告)"
	@echo "  make verify    几何与公差审核"
	@echo "  make test      运行测试"
	@echo "  make lint      ruff 静态检查"
	@echo "  make release   生成 release/ 可发布成果目录"
	@echo "  make clean     清理构建产物"

install:
	$(PY) -m pip install -e ".[dev]"

build:
	$(PY) -m megatransit build --out build --strict

verify:
	$(PY) -m megatransit verify

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests
	$(PY) -m ruff format --check src tests

format:
	$(PY) -m ruff format src tests

release: build
	rm -rf release
	mkdir -p release
	cp -r build/report release/report
	cp -r build/drawings release/drawings
	cp -r build/analysis release/analysis
	mkdir -p release/model
	cp build/model/megatransit.obj build/model/megatransit.mtl \
	   build/model/model.ifclite.json build/model/parameters.json release/model/
	cp build/manifest.json release/manifest.json
	@echo "release/ ready: $$(du -sh release | cut -f1)"

clean:
	rm -rf build release .pytest_cache .ruff_cache
	find . -name "__pycache__" -type d -prune -exec rm -rf {} +
