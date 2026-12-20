# SFT_v4 · 悬浮隧道波流动力响应分析

SFT_v4 用于比较不同浮重比、锚索布置和波流条件下的管体运动、梁内力与索力。**每个工况求解一次，同一份 MAPDL 结果生成 14 张参数筛选表、8 张论文数据表，默认另绘 8 张图。** 已有求解结果可以重新统计末段周期，无须重新求解。

[求解主程序](SFT_v4.ans) · [工况清单](cases.csv) · [运行入口](run_sft_study.py) · [MAPDL 后处理](SFT_POST.ans)

**组员首次使用**　先读项目根目录的 [SFT_v4 Agent 操作指南](../../SFT_v4_Agent操作指南.md)。可将其中的任务模板直接交给能访问本机文件和终端的 Agent。版本差异和兼容性说明见 [修改记录](CHANGELOG.md)。

## 先按问题找结果

正常求解后，在项目的 `OUTPUT/<批次>/<case_id>/` 下查找下列表格。默认 WH1 输入为隧道长 5 km，BWR 为 1.1，波高 1.5 m，周期 8 s，流速 0 m/s。

| 想回答的问题 | 先打开 | 怎么读 |
|---|---|---|
| 哪个工况的横向振动较小？ | `screen/scheme_summary.csv` | 选 `window=2`、`metric=DUZ`、`stat=HALFAMP`，比较各方案全管体最大的单节点半幅 |
| 跨中怎样运动，启动阶段有没有更大峰值？ | `screen/mid_history.csv` | 按 `t_wave_s` 画 UY、UZ、ROTX、AY、AZ，`in_window2=1` 标出末段 |
| 管体弯矩最大的位置在哪里？ | `screen/bending_envelope.csv` | 选 `window=1` 和 `metric=MB`，按 `max` 降序，查看单元、梁端、X 和发生时刻 |
| 哪根索承载最大，哪根索张力最低？ | `screen/worst_cables.csv` | 按索类型分组，`criterion=1/2/3` 分别查最大张力、最小张力、同索最大张力范围 |
| 末段响应是否足够稳定？ | `screen/mid_cycle_check.csv` | 对比逐周期覆盖率、半幅和均值，再检查控制索时程 |
| 怎样复核论文图表？ | `paper/` · `figures/` | 由 `hist_mid.csv` 取末 8 周期复算半幅，峰值形态查 `shape_peak.csv` |

## 整合了哪些功能

| 来源 | v4 保留或新增的能力 |
|---|---|
| [SFT_WH1_v3](../../wh1-baseline/Code/SFT_WH1_v3.ans) | 保留 BEAM188 管体和刚臂、MPC184 连接、两类仅受拉 LINK180 索、Y/Z 方向 MASS21 附加质量。沿用非线性静力、预应力模态、瑞利阻尼及全瞬态求解，保留原 8 张论文表的文件名。原版独立保存。 |
| [FULL02](../FULL02.ans) 和 [波流工况库](../wave_cases/) | 复用 WH1–WH5、WT1–WT5、WC1–WC8 共 18 个文件。按 FULL02 的相位约定修正 v3 的 `vy`、`az` 符号，使两方向的水质点加速度均与对应速度的时间导数一致。 |
| `PARAM_POST` 和原批处理脚本 | 沿用静力参考态、双时间窗、两端弯矩、固定身份控制索、时间加权统计和 14 表结构。v4 用 [SFT_POST.ans](SFT_POST.ans) 按真实结果集号提取全部保存子步，再由 [post.py](post.py) 和 [paper.py](paper.py) 分别生成两套表。 |
| v4 批处理与检查 | [cases.py](cases.py) 读取清单，逐个准备独立作业。[solver.py](solver.py) 调用本机 MAPDL 批处理，[extract.py](extract.py) 恢复数据库并提取数据，[checks.py](checks.py) 独立抽查 RST、反力平衡和表间一致性，[figures.py](figures.py) 画图并汇总批次。 |

**模型约定**　X 沿隧道，Y 竖直向上，Z 为横向。BWR 是浮力与管体自重之比，程序据此反算管体等效密度。索材料及水中重量计算均取 7937 kg/m³，静力净浮力中扣除一次索水中重量。附加质量系数默认 `CA=1`，流体惯性系数按 `Cm=1+CA` 联动。改变 CA 会同时影响结构附加质量和流体惯性力。

## 两套数据的统计范围

`t_wave_s = t_total_s − t_dyn0`，当前平衡末态 `t_dyn0=2.2 s`。筛选表使用波浪相对时间，论文时程的 `time` 列保留 MAPDL 总时间。下表以 WH1 的 25 个周期、每周期 40 个名义步为例，样本数包含两端。

| 用途 | 选择方式 | 波浪相对时间 | WH1 样本数 |
|---|---|---:|---:|
| 全过程筛选 | `window=1`，含初始平衡点 | 0–200 s | 1001 |
| 末段候选窗口 | `window=2`，末 `PP_NCYC=3` 周期 | 176–200 s | 121 |
| 论文时程、包络和峰值形态 | `TSTART=3`，略去前 3 周期 | 24–200 s | 881 |
| 第 3 章表 3-2 对照 | 末 8 周期，论文时程取 `time=138.2–202.2 s` | 136–200 s | 321 |

**略去前 3 周期与只取末 3 周期的用途不同。** 评估启动峰值时使用全过程。复核末段半幅时，在同一测点、同一时间窗取最大值与最小值之差的一半。

自动二分时以实际保存时刻为准。v4 统计包络使用全部已保存样本，取消了 v3 默认的隔步取样。程序检查窗口端点及周期边界，保留 `candidate_steady_confirmed=0`，需要结合时程判断是否进入稳态。

## 后处理文件清单

### `screen/` 下的 14 张参数筛选表

CSV 使用 SI 单位。位移用 m，加速度用 m/s²，转角用 rad，力用 N，弯矩及扭矩用 N·m。图件按坐标轴标注换算为 mm、MN、MN·m 或 km。

| 文件 | 主要内容 |
|---|---|
| `case_meta.csv` | 工况编号、波流编号、结构和波流参数、时间窗、网格数量、MAPDL 版本、结果文件位置 |
| `entity_map.csv` | 管体节点、梁端、索单元中心的编号与坐标，按 Z 坐标区分左右侧 |
| `static_reference.csv` | 波浪开始前每个管体节点的 UY、UZ、ROTX 平衡值 |
| `mid_history.csv` | 跨中位移、转角及加速度完整时程，总时间、相对时间和候选窗口标识 |
| `displacement_envelope.csv` | 各节点 UY、UZ、ROTX、AY、AZ、DUY、DUZ、DROTX、DUYZ 的极值与时刻 |
| `bending_envelope.csv` | 每个管体梁 I、J 两端局部 MY、MZ 及合成弯矩 MB 的极值与时刻 |
| `cable_envelope.csv` | 每个 LINK180 索单元的最大、最小总张力与时刻 |
| `cable_station_envelope.csv` | 按 X 和类型归并同站左右索，保留最大、最小值及各自控制单元 |
| `worst_cables.csv` | 分窗口、分类型识别最大张力、最小张力和最大张力范围控制索 |
| `cable_history.csv` | 控制索及距跨中最近的代表索全时程，按 `element_id` 固定对象，按 `window` 和 `in_window` 选择范围 |
| `response_statistics.csv` | 各节点、梁端和索单元的半幅、时间加权均值和均方根 RMS |
| `mid_cycle_check.csv` | 末段窗口内跨中五种响应逐周期的起止时间、覆盖率、极值、半幅及均值 |
| `scheme_summary.csv` | 全结构各指标的 MIN、MAX、ABSMAX、HALFAMP、RANGE、MEANABS、RMS 和控制对象 |
| `run_status.csv` | 提取完成标志、窗口样本数和选中索数。求解与反力检查另见工况目录下的 `run_manifest.json` |

读表时要注意以下定义。

- **运动增量**　DUY、DUZ、DROTX 均相对各节点自身的静力平衡值。DUYZ 为同一节点同一时刻的 `√(DUY² + DUZ²)`。RMS 包含均值，比较波动可优先看增量或半幅。
- **梁端内力**　`end=1/2` 对应 I/J 端。MB 取同一梁端、同一时刻的 `√(MY² + MZ²)`。相邻单元在同一 X 可有两条记录。MY、MZ 采用梁局部轴，绘制沿程曲线前按对象、梁端和 X 排序。
- **索力**　`type=3/4` 对应第 1/2 类索。基准布置分别为斜索和竖索，改角度后按实际倾角解释。总张力包含静力张力。RANGE 必须在同一根索上计算，站级最大值和最小值可能来自不同索。
- **索的角色**　`role` 是可相加的标志位。1 代表中部索，2 代表最大张力控制索，4 代表最小张力控制索，8 代表张力范围控制索。区间统计项的 `t_wave_s=-1` 表示没有唯一发生时刻。

### `paper/` 下的 8 张论文表和 `figures/` 下的 8 张图

| 论文数据 | 可查看的内容 | 对应图件 |
|---|---|---|
| `summary.csv` | 工况、管体密度、扣索重前后线荷载、静位移、第 1/10 阶频率、阻尼系数、网格与步数。沿用三组表头和值的六行格式 | 完整 20 阶频率见 `run_manifest.json` 的 `checks.frequency_Hz` |
| `hist_mid.csv` | 跨中 UY、UZ 和两处四分点附近的 UY 时程 | `01_mid.png` |
| `shape_peak.csv` | 跨中绝对 UZ 达峰的同一时刻，整条管体的 UY、UZ | `02_shape.png` |
| `env_nodes.csv` | 沿程 UY、UZ 最大及最小值 | `03_displacements.png` |
| `env_elems.csv` | 管体梁 I 端 MY、MZ、QY、QZ、轴力 N、扭矩 MX 包络 | `04_bending.png`、`05_shear.png`、`06_axial_torsion.png` |
| `elem_static.csv` | 平衡态 I 端 MZ、MY、N、MX，可用于静力与动力分量对照 | 与 `env_elems.csv` 配套 |
| `env_cables.csv` | 论文窗口各根索的总张力极值 | `07_cables.png` |
| `hist_cable.csv` | 论文窗口第 1 类和第 2 类最大张力控制索时程，列名沿用 FD_W、FV_W | `08_cable_history.png` |

论文梁表沿用 v3 的单元中心 X 标注 I 端内力。需要定位实际控制梁端时使用筛选表。当前 5 km 网格的两个四分点取对称近邻节点，实际位置随网格变化。节点号、坐标、控制索编号、峰值时刻及末 8 周期跨中半幅保存在 `run_manifest.json` 的 `paper` 项。

### 多工况对比

正常求解流程结束后，批次目录生成 `case_comparison.csv`，每个工况按两种窗口各占一行。除编号和 BWR 外，分组参数相同且包含至少两个不同 BWR 时，另生成 `bwr_group_XX.png`，对比候选窗口的横向位移增量半幅、横向加速度绝对峰值、合成弯矩绝对峰值及第 1 类索张力范围。

筛选时应同时查看全过程峰值和最小张力。程序提供比较指标，最佳 BWR 仍取决于位移、加速度、内力和索力的允许值及权衡标准。

## 设置工况与运行

[当前清单](cases.csv) 每行一个方案，`caseBWR_001` 至 `caseBWR_005` 依次对应 BWR 1.1、1.3、1.5、1.7、1.9。默认仅运行 `caseBWR_001`。改变波流工况时，在清单中填写 [wave_cases](../wave_cases/) 内的文件名主干，例如 `WT4` 或 `WC6`。程序从对应文件读取 `Hwave`、`Twave`、`Uc`。

| 字段 | WH1 基准值 | 含义或约束 |
|---|---|---|
| `case_id`、`wave_id` | caseBWR_001、WH1 | 方案编号以英文字母开头，最多 32 位，允许字母、数字和下划线，同一清单内唯一 |
| `LT`、`D0` | 5000、15 | 长度以 m 计，当前要求为 200 的正整数倍。D0 为每 100 m 的管体梁单元数，取正整数 |
| `BWR`、`CA` | 1.1、1 | 浮重比及附加质量系数，均须大于 0 |
| `TH_1`、`TH_2`、`TH_3` | 45、90、60 | 前两项为相对水平面的两类索倾角，第三项为安装角。角度大于 0° 且不超过 90°，两类索倾角须不同 |
| `TPER`、`DTDIV` | 25、40 | 总周期数和每周期名义步数，`dt=Twave/DTDIV`，DTDIV 至少为 4 |
| `PP_NCYC`、`TSTART` | 3、3 | 前者为候选窗口保留的末段周期数，后者为论文输出略去的起始周期数。均取整数，前者介于 1 和 TPER 之间，后者允许 0 且小于 TPER |

已验证环境为 Windows、Python 3.13 和 MAPDL 2022 R1。新环境可从 [requirements.txt](requirements.txt) 安装依赖。求解由 Python 直接启动 MAPDL 批处理，运行前需有可用许可。[solver.py](solver.py) 优先读取环境变量 `SFT_MAPDL`，再查找本机 `AWP_ROOTxxx` 和原有安装位置，优先采用 2022 R1。

在项目根目录的 PowerShell 中先设置两个变量，然后按需选择下面一条命令。

```powershell
$python = '.\.venv-sft\Scripts\python.exe'
$entry = '.\APLD_MODEL\SFT_v4\run_sft_study.py'
```

```powershell
# 检查依赖、求解器路径、存储空间和实际工况，不启动求解器
& $python $entry --check --all

# 只准备清单中全部工况的输入文件
& $python $entry --all --prepare-only

# 运行 WH1 基准工况
& $python $entry --case caseBWR_001

# 顺序求解当前清单中的五组浮重比
& $python $entry --all

# 复用已有 WH1 原始工作目录，先将路径替换为实际目录
$solved = Join-Path $HOME 'SFT_runs\<已有批次>\caseBWR_001'
& $python $entry --repost $solved --cycles 8
```

- `--cases` 可指定其他清单，`--batch` 指定新批次名，`--root` 改原始工作目录的上级路径，`--output` 改导出位置。默认以时间戳生成批次名，已有目录会触发防覆盖检查。
- 新求解的工作目录为 `<工作根目录>/<批次>/<case_id>/`。工作根目录依次取 `--root`、环境变量 `SFT_RUN_ROOT`、已有的 `E:\MAPDL_Automation\studies`，如果均无则用用户主目录下的 `SFT_runs`。其中包含生成的 `case_input.ans`、`wave.ans`、求解日志、`.rst`、`.db`、`.parm` 及原生后处理数据。主程序依赖这些输入文件，日常运行请使用 Python 入口。
- 正常求解导出到项目下的 `OUTPUT/<批次>/<case_id>/`。`--no-plots` 跳过每个工况的 8 张图，批次比较仍会执行。
- `--repost` 接收原始工作目录，直接在新的输出目录中生成单个工况的表和图。已有 `raw/origin.json` 时复用提取数据，缺少缓存时会调用 MAPDL 恢复数据库并重新提取。`--cycles` 仅调整筛选窗口，论文输出仍按原来的 `TSTART` 取值。

## 当前验证范围

已用 WH1、BWR 1.1 对照原版求解段与 v4。复用历史图表前，先核对相位、索号和时间窗。

`run_status.csv` 记录提取状态，`run_manifest.json` 另存求解器版本、输入与结果摘要、反力平衡、抽查时刻和输出记录。其余 BWR 和波流组合尚未逐一完成 v4 求解验证。当前结果用于版本对照和参数筛选，网格与时间步独立性以及工程验收仍需另行评估。
