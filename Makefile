# 常用门禁一键跑。全部走 uv(全局铁律);真机相关目标需要 :9445 CDP Chrome 已登录。
UVT = uv run --with pytest --with playwright --with "ruff>=0.12,<0.13"
MUTATE ?= tools/mutate.py   # 自带的最小变异执行器(公开版)
# 变异命令单独定义:UVT 里的 "ruff…" 双引号会截断外层 --cmd "…"(实测 /bin/sh 报 No such file)
UVM = uv run --with pytest --with playwright

.PHONY: coverage coverage-strict check lint test numbers mutate doctor browser prepush

check: lint test numbers           ## 推前必跑:lint + 无真机测试 + README 数字核对

lint:
	$(UVT) ruff check scripts/ tests/ tests_browser/ tools/
	$(UVT) ruff check --isolated --target-version py310 --select E9 scripts/ tests/ tests_browser/ tools/

test:
	$(UVT) python -m pytest tests/ -m "not realmachine" -p no:cacheprovider -q

browser:                           ## 页面里跑的 JS 放进真 Chromium 测(固定假页面,不碰真机)
	$(UVT) python -m pytest tests_browser/ -p no:cacheprovider -q

numbers:                           ## README 数字与现状一致(要写回:去掉 --check 手跑)
	$(UVT) python tools/numbers.py --check

mutate:                            ## 变异验证:每条必须变红
	uv run python $(MUTATE) tests/mutations.ini --cmd '$(UVM) python -m pytest -q -p no:cacheprovider'

doctor:                            ## 网页通道只读真机体检;APP=<app_id> 时加查已发布页与编辑器
	cd scripts && $(UVT) python pipeline_doctor.py $(if $(APP),--app $(APP),)

coverage:                          ## 命令覆盖度:清单 / 帮助 / 登记表一致(CI 里由测试覆盖);要重跑真机见 tools/cmd_coverage.py
	uv run python tools/cmd_coverage.py --check

coverage-strict:                   ## 发版前本机跑:每条命令都在当前 Quick 版本上验过
	uv run python tools/cmd_coverage.py --strict

prepush: check browser mutate
