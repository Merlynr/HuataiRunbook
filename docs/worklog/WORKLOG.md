# Worklog

## Logging Rule
- Before each new modification, read this file first.
- After each modification, append a new record with an Asia/Shanghai timestamp.
- Each record should include: objective, changed files, validation, risks or next steps.

## 2026-03-23 16:33:13 +08:00
### Objective
建立持续执行记录机制，并补录当前仓库已完成的阶段性建设内容。

### Completed Work Summary
- 初始化半自动 A 股实盘 MVP 项目骨架。
- 建立本地快照输入：`data/account_snapshot.json`、`data/market_snapshot.csv`。
- 实现小资金低频轮动策略 `small_cap_rotation`。
- 实现风控、交易计划生成、华泰人工委托单 CSV 导出。
- 实现人工 OMS：订单登记、状态流转、成交记录、持久化到账本。
- 实现成交回写到账户快照，并支持去重补账。
- 实现日报生成，并改为按日期归档到 `output/reports/YYYY-MM-DD/`。

### Main Changed Files
- `F:\project\codex\A\semi_auto_quant\config.py`
- `F:\project\codex\A\semi_auto_quant\models.py`
- `F:\project\codex\A\semi_auto_quant\data_io.py`
- `F:\project\codex\A\semi_auto_quant\strategy.py`
- `F:\project\codex\A\semi_auto_quant\planner.py`
- `F:\project\codex\A\semi_auto_quant\risk.py`
- `F:\project\codex\A\semi_auto_quant\broker.py`
- `F:\project\codex\A\semi_auto_quant\oms.py`
- `F:\project\codex\A\semi_auto_quant\workflow.py`
- `F:\project\codex\A\semi_auto_quant\report.py`
- `F:\project\codex\A\semi_auto_quant\cli.py`
- `F:\project\codex\A\configs\base.json`
- `F:\project\codex\A\README.md`

### Validation Summary
- 已验证 `plan`、`submit`、`orders`、`update-order`、`sync-account`、`account`、`report` 命令可运行。
- 已验证买入成交回写账户。
- 已验证卖出成交回写账户并移除归零持仓。
- 已验证日报按日期目录归档，重复生成不会覆盖。

### Current State
- 人工 OMS 账本：`F:\project\codex\A\output\manual_oms_orders.json`
- 账户快照：`F:\project\codex\A\data\account_snapshot.json`
- 最新日报目录：`F:\project\codex\A\output\reports\2026-03-23`

### Next Candidate Work
- 对账检查：计划、OMS、账户快照三方一致性校验。
- 计划与导出文件按日期归档。
- 交易日历与 A 股规则层。

## 2026-03-23 16:37:36 +08:00
### Objective
实现对账检查功能，校验最新计划、人工 OMS 和账户快照之间的一致性。

### Completed Work Summary
- 新增 `reconcile` 命令。
- 新增对账模块，覆盖计划与 OMS 对应关系、OMS 字段自洽性、账户快照基础合法性检查。
- 更新说明文档，补充对账能力和使用命令。

### Main Changed Files
- `F:\project\codex\A\semi_auto_quant\reconcile.py`
- `F:\project\codex\A\semi_auto_quant\cli.py`
- `F:\project\codex\A\README.md`

### Validation Summary
- 已执行：`py -3 -m semi_auto_quant.cli reconcile --config configs/base.json`
- 当前对账发现 2 条错误：
- 最新计划 `trade_plan_small_cap_rotation.json` 中批准了 1 笔 `BUY 601899.SH 800 @ 18.60`
- 该计划对应的 OMS 订单未登记，导致 `plan=1 oms=0`

### Current State
- 对账功能可用，能够发现计划和 OMS 之间的脱节。
- 当前系统存在一个真实待处理问题：最新计划未经过 `submit`，所以 OMS 中没有对应订单。

### Next Candidate Work
- 计划与导出文件按日期归档，避免最新文件覆盖造成对账歧义。
- 对账报告落盘为 Markdown 或 JSON，便于盘后留痕。
- 交易日历与 A 股规则层。

## 2026-03-23 16:55:40 +08:00
### Objective
实现计划文件和导出文件按日期归档，减少最新文件覆盖导致的对账歧义。

### Completed Work Summary
- 计划文件归档到 `output/runs/YYYY-MM-DD/HHMMSS_strategy/`。
- `submit` 导出的华泰 CSV 归档到同类 run 目录。
- `report` 也改为输出到 run 目录。
- 增加基于归档计划文件的对账验证路径。

### Main Changed Files
- `F:\project\codex\A\semi_auto_quant\workflow.py`
- `F:\project\codex\A\semi_auto_quant\broker.py`
- `F:\project\codex\A\semi_auto_quant\report.py`

### Validation Summary
- 已执行 `plan`，生成归档计划文件：`output/runs/2026-03-23/165523_small_cap_rotation/`。
- 已执行 `submit`，生成归档计划和归档 CSV：`output/runs/2026-03-23/165524_small_cap_rotation/`。
- 已执行 `report`，生成归档日报：`output/runs/2026-03-23/165525_small_cap_rotation/`。
- 已执行：`py -3 -m semi_auto_quant.cli reconcile --config configs/base.json --plan-file F:\project\codex\A\output\runs\2026-03-23\165524_small_cap_rotation\trade_plan_small_cap_rotation.json`
- 对归档后的 `submit` 计划文件，对账结果为 0 条问题。

### Current State
- 归档目录已经可用，但 `plan`、`submit`、`report` 仍然各自产生独立 run 目录。
- 若要实现“一次执行一个目录”，下一步需要引入统一 `run_id` 贯穿整次流程。

### Next Candidate Work
- 引入统一 `run_id`，让计划、导出、日报、对账文件共享同一个目录。
- 对账报告落盘为 Markdown 或 JSON。
- 交易日历与 A 股规则层。

## 2026-03-23 17:04:48 +08:00
### Objective
引入统一 `run_id`，让 plan、submit、report、reconcile 共用同一个归档目录。

### Completed Work Summary
- 新增 `--run-id` 参数，接入 `plan`、`submit`、`report`、`reconcile`。
- `submit` 优先复用指定 `run_id` 下的归档计划文件，而不是重新生成新计划。
- `report` 和 `reconcile` 支持按 `run_id` 解析归档计划文件。
- 修复归档计划从 JSON 读回后，`broker` 和 `oms` 对 `approved_orders` 的字典兼容问题。

### Main Changed Files
- `F:\project\codex\A\semi_auto_quant\workflow.py`
- `F:\project\codex\A\semi_auto_quant\report.py`
- `F:\project\codex\A\semi_auto_quant\reconcile.py`
- `F:\project\codex\A\semi_auto_quant\broker.py`
- `F:\project\codex\A\semi_auto_quant\oms.py`
- `F:\project\codex\A\semi_auto_quant\cli.py`
- `F:\project\codex\A\README.md`

### Validation Summary
- 使用同一 `run_id=170600_small_cap_rotation` 顺序执行 `plan -> submit -> report -> reconcile`。
- 三类文件都落在同一目录：`F:\project\codex\A\output\runs\2026-03-23\170600_small_cap_rotation`
- 目录内已包含：计划 JSON、华泰委托 CSV、日报 Markdown。
- 顺序执行 `reconcile` 后结果为 0 条问题。

### Current State
- 一次完整执行已经可以通过显式 `run_id` 共享同一归档目录。
- 后续盘后查看、对账、复盘都可以围绕同一目录展开。

### Next Candidate Work
- 对账结果落盘为 Markdown 或 JSON。
- 交易日历与 A 股规则层。
- 增加自动释放当日买入 `available_quantity` 的 T+1 更新逻辑。

## 2026-03-23 17:08:25 +08:00
### Objective
实现对账结果落盘，将 `reconcile` 输出保存为同一 run 目录下的 JSON 和 Markdown 文件。

### Completed Work Summary
- 为对账新增结果对象与落盘函数。
- `reconcile` 现在会同时输出终端结果、JSON 结果文件、Markdown 结果文件。
- 对账产物与计划、CSV、日报一起保存在同一 `run_id` 目录下。

### Main Changed Files
- `F:\project\codex\A\semi_auto_quant\reconcile.py`
- `F:\project\codex\A\semi_auto_quant\cli.py`
- `F:\project\codex\A\README.md`

### Validation Summary
- 已执行：`py -3 -m semi_auto_quant.cli reconcile --config configs/base.json --run-id 170600_small_cap_rotation`
- 终端输出结果为 0 条问题。
- 已生成：
- `F:\project\codex\A\output\runs\2026-03-23\170600_small_cap_rotation\reconcile_170806.json`
- `F:\project\codex\A\output\runs\2026-03-23\170600_small_cap_rotation\reconcile_170806.md`
- 已验证 JSON 和 Markdown 文件内容正确。

### Current State
- 同一 `run_id` 目录现已具备：计划 JSON、华泰 CSV、日报 Markdown、对账 JSON、对账 Markdown。
- 一次执行的关键产物已基本成套。

### Next Candidate Work
- 交易日历与 A 股规则层。
- 增加自动释放当日买入 `available_quantity` 的 T+1 更新逻辑。
- 增加盘前/盘后任务编排入口。
