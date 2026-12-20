# 悬浮隧道波流动力响应分析

使用 [SFT_v4](APLD_MODEL/SFT_v4/) 进行参数化建模、MAPDL 批量求解、响应统计和绘图。默认工况是 WH1、5 km、浮重比 1.1。

| 任务 | 入口 |
|---|---|
| 让 Agent 配置环境并运行工况 | [自动化操作指南与任务模板](SFT_v4_Agent操作指南.md) |
| 了解物理模型、时间窗与输出字段 | [SFT_v4 程序说明](APLD_MODEL/SFT_v4/README.md) |
| 调整五组浮重比或波流参数 | [工况输入清单](APLD_MODEL/SFT_v4/cases.csv) · [波流工况库](APLD_MODEL/wave_cases/) |
| 查看本版改动与历史数据复用限制 | [SFT_v4 修改说明](APLD_MODEL/SFT_v4/CHANGELOG.md) |

新求解需要 Windows 版 MAPDL 和可用许可。先按操作指南配置 Python 环境，再运行 `run_sft_study.py --check` 检查输入。省略 `--check` 会进入求解流程。

SFT_v4 的计算结果和交接压缩包保存在本地。历史模型 [SFT_WH1_v3](wh1-baseline/Code/SFT_WH1_v3.ans) 和 [FULL02](APLD_MODEL/FULL02.ans) 保留供复现与对照。
