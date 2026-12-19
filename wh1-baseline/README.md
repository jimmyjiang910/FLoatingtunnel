# 悬浮隧道 WH1 基准工况（2直2斜）

本目录为论文第 3 章配套的代码、数据、图件与文稿。所有数据均可由 `Code/SFT_WH1_v3.ans` 一次运行复现。

## 目录结构

```
wh1-baseline/
├─ Code/
│   └─ SFT_WH1_v3.ans        主程序（2直2斜 + 附加质量，建模→求解→CSV→图）
├─ Scripts/
│   └─ make_figures.py       由 CSV 重绘论文图
├─ Data/                     计算结果 CSV（论文数据源）
├─ Figures/                  论文用图（PNG）
└─ Docs/                     第 3 章（Markdown + Word）
```

> 说明：ANSYS 的运行产物（`.rst/.db/.out` 等，总体积约 7 GB）未包含在本目录中，运行后会在工作目录自动生成。

## 运行方法

1. 环境：ANSYS Mechanical APDL 2024 R1（已测试）。
2. 新建一个空目录作为工作目录，避免输出文件混入 `Code`。
3. 在 ANSYS 中先执行 `File > Change Directory...` 切到该目录。
4. 执行 `File > Read Input from...`，选择 `Code/SFT_WH1_v3.ans`；或命令行：
   ```
   ansys -b -i SFT_WH1_v3.ans -o run.out
   ```
5. 5 km、25 周期、T/40 工况在测试机器上约 13 分钟。
6. 输出文件：`summary.csv`、`hist_mid.csv`、`hist_cable.csv`、`env_nodes.csv`、
   `env_elems.csv`、`env_cables.csv`、`shape_peak.csv`、`elem_static.csv`，以及 7 张 ANSYS 快图。

## 重绘论文图

```
python Scripts/make_figures.py Data Figures
```

需要 Python 3 + pandas + matplotlib。

## 当前版本

- 2026-12-09：WH1 基准工况，2 直 2 斜，含附加质量（Ca = 1.0），第 3 章 v3。
