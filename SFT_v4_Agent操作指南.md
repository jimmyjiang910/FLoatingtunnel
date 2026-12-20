# SFT_v4 自动化流程 · 组员与 Agent 操作指南

适用环境为 Windows、PowerShell 和能够读写本地项目、运行终端命令的 Agent。此文件放在项目根目录，旁边应有 `APLD_MODEL`。克隆项目或将程序目录复制到可写位置。用 Agent 打开项目根目录，粘贴下面的任务。版本变化见 [修改说明](APLD_MODEL/SFT_v4/CHANGELOG.md)。

## 1　复制给 Agent

```text
请先阅读项目根目录的 SFT_v4_Agent操作指南.md 和 APLD_MODEL/SFT_v4/README.md。
本次任务是运行 WH1 基准工况 caseBWR_001，BWR=1.1，只跑这一组，输出数据和图。
请自行识别本机 Python、MAPDL 和有足够空间的工作盘，优先复用可用环境。
如需执行脚本且缺少 Python 包，在项目独立虚拟环境中安装 APLD_MODEL/SFT_v4/requirements.txt，不改系统环境。
求解或重新统计前执行 --check，核对参数与任务相符，再用原运行入口执行，跟踪到结束。
保留原始程序、默认工况清单、历史结果和运行日志。不要擅改模型、删文件或上传数据。
按本指南核对结果，用中文给出完成情况、主要指标、时间窗、控制位置和文件链接。
若受阻，请给出已完成步骤、具体错误、日志位置和下一步。不要用历史结果代替本次计算。
```

**按需替换“本次任务”这一行**，每次只选一种。若只想检查环境，明确写“到预检为止”，Agent 不应启动求解。没有指定工况时先做预检并确认目标。

| 用途 | 可直接复制的任务句 |
|---|---|
| 换电脑首次检查 | 检查环境并为全部五组生成输入，到预检和准备输入为止，不启动 MAPDL。 |
| 五组浮重比 | 固定 WH1 和 5 km，运行清单中 BWR 为 1.1、1.3、1.5、1.7、1.9 的五组，比较全过程和末 3 周期，列出各指标的控制工况。 |
| 自定义波流 | 以 caseBWR_001 为模板，新建清单，只改变 wave_id，分别使用 WH1、WT4、WC6，保留每个波流编号和实际的 H、T、Uc。 |
| 仅重做统计 | 复用我指定的原始工作目录，候选窗口改成末 8 周期，导出到新目录，不重新求解。请先定位原目录，若有多个同名批次再向我确认。 |
| 只读结果 | 使用我提供的导出目录，按窗口汇总已有数据，不安装环境、不启动 MAPDL、不生成新求解。 |

## 2　确认拿到了哪些文件

运行所需的目录如下。程序和波流库的相对位置要保留，单独一份说明或单个 `.ans` 文件无法执行完整流程。

```text
项目根目录/
├── SFT_v4_Agent操作指南.md
└── APLD_MODEL/
    ├── SFT_v4/
    │   ├── README.md、CHANGELOG.md、requirements.txt、cases.csv
    │   ├── SFT_v4.ans、SFT_POST.ans
    │   ├── run_sft_study.py、cases.py、solver.py、extract.py
    │   └── post.py、paper.py、checks.py、figures.py
    └── wave_cases/       WH1–WH5、WT1–WT5、WC1–WC8 共 18 份 .ans
```

- **重新求解**需要上述文件及本机可用的 MAPDL 许可。程序直接调用 Windows 版 MAPDL 批处理，不依赖作者的 Codex 技能、聊天记录或 PyMAPDL CLI。
- **重新提取**还要取得同一次求解的原始工况目录。**只读对比**则可以直接使用导出的 CSV 和 `run_manifest.json`。
- 新环境需要自行准备 ANSYS、许可和 Python。SFT_v4 的计算结果与交接压缩包仅在本地保存。字段、模型与时间窗定义见 [程序 README](APLD_MODEL/SFT_v4/README.md)。

## 3　设置环境

以下示例在**项目根目录**的同一个 PowerShell 会话执行。换终端时要恢复路径变量。Agent 应将示例路径换成本机实际路径，并检查每条外部命令的退出码。若一条命令失败，先处理原因。

### Python

已验证的组合为 Windows x64、CPython 3.13、MAPDL 2022 R1。依赖版本见 [requirements.txt](APLD_MODEL/SFT_v4/requirements.txt)。已具备相应依赖时直接将 `$python` 设为该解释器的完整路径，跳过创建和安装步骤。新环境可执行以下命令。

```powershell
$entry = '.\APLD_MODEL\SFT_v4\run_sft_study.py'
$cases = '.\APLD_MODEL\SFT_v4\cases.csv'
$python = '.\.venv-sft\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    py -3.13 -m venv .venv-sft
}
& $python -m pip install -r .\APLD_MODEL\SFT_v4\requirements.txt
& $python -m pip check
& $python -B -X utf8 $entry --help
```

若本机没有 `py` 启动器，用本机 Python 3.13 可执行文件的完整路径执行 `-m venv`。若使用离线包，给安装命令加 `--no-index --find-links <本机依赖包目录>`。只运行 `--prepare-only` 或 `--help` 时可使用基础 Python，无须安装绘图和结果读取依赖。

### MAPDL 和工作盘

程序优先采用当前进程的 `SFT_MAPDL`，其次检查 ANSYS 安装提供的 `AWP_ROOTxxx` 和原机的 2022 R1 路径。多个版本并存时优先选择 2022 R1，否则使用识别到的最高版本。若项目指定了版本，在当前终端显式设置即可。

```powershell
Get-ChildItem Env: | Where-Object { $_.Name -match '^AWP_ROOT[0-9]{3}$' }
Get-PSDrive -PSProvider FileSystem
# 仅在需要指定版本时，换成实际存在的程序路径并取消注释
# $env:SFT_MAPDL = 'C:\Program Files\ANSYS Inc\v221\ansys\bin\winx64\ANSYS221.exe'
$work = Join-Path $HOME 'SFT_runs'
$batch = 'WH1_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
```

`$work` 可改为任意空间充足的本地目录。建议使用简短英文路径。原机单个 WH1 工作目录实测约 4.0 GB，求解过程还会写入临时文件，批量计算前留出余量。下文显式传入 `--root`，其他电脑无需建立 E 盘。没有传入时依次采用 `SFT_RUN_ROOT`、已有的 `E:\MAPDL_Automation\studies`、用户主目录下的 `SFT_runs`。

## 4　核对工况并运行

### 确认实际输入

读取 [cases.csv](APLD_MODEL/SFT_v4/cases.csv) 和相应 [波流文件](APLD_MODEL/wave_cases/)，按任务选择工况。新研究在项目内另存 UTF-8 清单，并把 `$cases` 指向新文件。每行一个方案，保留表头。以下为 WH1 基准值。

```csv
case_id,wave_id,LT,BWR,TH_1,TH_2,TH_3,TPER,DTDIV,CA,PP_NCYC,TSTART,D0
caseBWR_001,WH1,5000,1.1,45,90,60,25,40,1,3,3,15
```

- BWR 为浮力与管体自重之比。WH1 的波高为 1.5 m，周期为 8 s，流速为 0 m/s。角度以度计。当前 `LT` 须为 200 m 的正整数倍，`D0` 为每 100 m 的梁单元数。
- `TPER` 为总周期数，`DTDIV` 为每周期名义步数，`PP_NCYC` 为末段保留周期数，`TSTART` 为论文输出略去的起始周期数。修改 `CA` 同时影响附加质量与惯性系数 `Cm=1+CA`。
- 工况编号用英文字母开头，仅含字母、数字和下划线，最多 32 位，同一批次内唯一。更换清单后特别核对 `--all` 包含哪些行。自定义波况会改变多个环境量时，按各实际参数报告，避免归为单一变量的影响。

### 先预检，再按任务选择一条执行路径

```powershell
$selection = @('--case', 'caseBWR_001')
# 如果明确要求运行整份清单，改用下面这一行
# $selection = @('--all')
$run = @('-B','-X','utf8','-u',$entry,'--cases',$cases,'--root',$work,'--batch',$batch) + $selection
& $python @run --check
if ($LASTEXITCODE -ne 0) { throw '预检失败，请检查上面的错误' }
```

`--check` 显示解释器与包版本、MAPDL 路径、工作目录、输出目录、磁盘空间和所选工况的实际参数。它不会启动 MAPDL 或占用许可。核对打印的 H、T、Uc、BWR、长度、角度、周期数及时间步设置。任务只要求预检时到这里结束。

**A　仅准备输入。** 即使没有 MAPDL，也可执行下列命令。若专门做无求解器的输入准备，在定义好 `$run` 后直接执行本段即可。

```powershell
& $python @run --prepare-only
```

检查 `<工作根目录>/<批次>/<方案编号>/` 中的 `case.json`、`case_input.ans`、`wave.ans`、`SFT_v4.ans`。这一操作已经创建批次。之后正式求解时生成新的 `$batch`，并重新构造 `$run`。

**B　求解并自动后处理。** 预检通过后，用同一组参数执行。

```powershell
& $python @run
if ($LASTEXITCODE -ne 0) { throw '任务未完成，保留现场并检查工作目录' }
```

程序按清单顺序调用 MAPDL，依次完成静力平衡、预应力模态、瑞利阻尼、瞬态计算、保存结果、原生提取、Python 统计、图件和批次汇总。运行期间可在另一个终端读取 `solve_manifest.json`、`solve.out`、`<case_id>.mntr` 和 `post_raw.out`。终端等待超时时先查状态和进程，不重复启动同一任务。保留其他人的 MAPDL 会话。

**C　已有结果重新统计。** 将 `$solved` 换成实际的单工况原始工作目录，里面应能直接看到 `solve_manifest.json`。若该目录在另一台电脑上，优先复制整个单工况工作目录。

```powershell
$solved = Join-Path $work '<已有批次>\caseBWR_001'
$reoutput = Join-Path '.\OUTPUT' ('Repost_8T_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
$repost = @('-B','-X','utf8','-u',$entry,'--repost',$solved,'--cycles','8','--output',$reoutput)
& $python @repost --check
if ($LASTEXITCODE -ne 0) { throw '原始工作目录或依赖不完整' }
& $python @repost
```

- 使用 v4 缓存时保留 `case.json`、`solve_manifest.json`、同名 `.rst` 和 `.parm`、`post_raw_manifest.json` 及完整 `raw/`。预检显示 `cached True` 时可直接统计，无须本机 MAPDL。正式导出还会校验文件摘要。
- 如果没有 `raw/origin.json`，还需同一次求解的 `.db`、可用的 MAPDL 和许可。程序会恢复数据库并重新提取，无须再做瞬态求解。若缓存损坏，保留原件，先找回匹配的文件。
- `--cycles 8` 只修改筛选窗口，不能改变已求解的结构、波况、时长或步长。只有 CSV 时，能做已有列的比较，不能恢复未导出的全部单元和子步。

## 5　检查输出并解释结果

正常求解的结果在 `OUTPUT/<批次>/<case_id>/`，原始工作目录在 `$work/<批次>/<case_id>/`。重新统计则直接写入 `--output` 指定的新目录。所有结果目录都要独立，避免覆盖已有数据。

| 核对项 | Agent 应查看的文件与判断 |
|---|---|
| 求解是否完成 | `solve_manifest.json` 中 `status=finished`、`returncode=0`。检查 `solve.out` 和 `.err` 的收敛、警告及错误，关注末时刻，不能只看生成了 RST |
| 提取与验收 | `run_manifest.json` 中的 `native_post`、`checks` 和 `input`。核对工况、结果集数、反力平衡、结构数量及独立抽查时刻。当前程序要求相对静力不平衡量小于 `1e-5` |
| 成果完整 | 每个完整工况应有 `screen/` 14 张 CSV、`paper/` 8 张 CSV、默认 `figures/` 8 张 PNG。指定 `--no-plots` 时跳过单工况图。检查 `screen/run_status.csv` 的 `extraction_complete=1`，求解检查另看运行记录 |
| 批次对比 | 正常求解完成后看批次根目录的 `case_comparison.csv`，每个工况有两个窗口。其他分组参数相同、包含多个 BWR 时才生成 `bwr_group_XX.png`。单工况重新统计不生成批次表 |

**WH1 输入自查**　默认清单中，管体梁数为 `LT / 100 × D0`，索站数为 `LT / 200`，每站 4 根索。波浪作用时间为 `TPER × Twave`，名义步长为 `Twave / DTDIV`。未额外二分时，含起点的全过程样本数应为 `TPER × DTDIV + 1`，候选窗口为 `PP_NCYC × DTDIV + 1`。自动二分时按实际保存时刻检查覆盖率。

| 要比较的量 | 取数建议 |
|---|---|
| 启动峰值与承载需求 | `screen/scheme_summary.csv` 取 `window=1`。看 DUY、DUZ、AY、AZ、MB 的 ABSMAX，以及两类索 T 的 MAX 和 MIN |
| 末段振动 | 取 `window=2`，比较 DUY、DUZ 的 HALFAMP、加速度及转角。用 `mid_cycle_check.csv` 查覆盖率、逐周期半幅和均值漂移，末段仅为候选稳定区间 |
| 控制索与循环受力 | 在 `worst_cables.csv` 和 `cable_history.csv` 查同一单元的张力范围及位置。左右两索的极值不能相减当作单根索的波动范围 |
| 论文图与时程 | 查 `paper/hist_mid.csv`、`shape_peak.csv` 和 `figures/`。论文 `time` 是总时间，筛选 `t_wave_s` 是相对时间。需要梁两端实际位置时用 `screen/bending_envelope.csv` |

对比前确认单位、时间窗、取值位置和载荷相位一致。静态抬升与波浪增量分开写，跨中结果与全结构极值分开写。v4 采用 FULL02 相位约定和 7937 kg/m³ 索密度，保留 SFT 附加质量。不同版本的历史结果需要单列。没有允许值、网格与时间步敏感性证据时，报告参数筛选结果及局限，避免宣称结构已通过验收。

## 6　常见故障与恢复

| 现象 | 处理办法 |
|---|---|
| 找不到入口、模块或波流文件 | 确认当前目录、完整解压文件和所选 Python。用同一解释器执行 `-m pip check`。新清单需要用 `--cases` 指定 |
| 预检找不到求解器或运行时取不到许可 | 分别检查 `SFT_MAPDL` 文件路径和本机许可。预检不验证许可。没有许可时可准备输入、读现有表或复用完整缓存 |
| `FileExistsError` | 确认旧任务是否仍在运行。若确需新任务，换批次名和输出目录，重建参数数组。不要删除旧目录 |
| 求解中断或批量任务部分失败 | 保留失败日志，逐个核对完成记录。为未完成工况另建清单并用新批次运行。跨批对比时核对参数与窗口并标注原批次 |
| 求解成功，提取或绘图失败 | 核对 `post_raw.out`、`post_raw.err`、Python 报错和文件摘要。先尝试 `--repost` 到新目录，绘图问题可用 `--no-plots` 先取数据 |
| 时间端点缺失、反力失衡、实体或摘要不一致 | 排查求解完整性及文件混用。保留失败状态和证据，不跳过校验、不用插值数据填补极值 |

## 7　Agent 最终回复模板

```text
已完成 / 部分完成 / 受阻。列出本次实际执行的任务、工况、批次、求解器版本和失败项。
交付文件　给出工作目录、导出目录、批次汇总表、图件和运行记录的可点击链接。
主要结果　按相同窗口列出指标、单位、控制对象、位置和发生时刻。区间统计说明起止时间。
检查结果　报告求解返回码、主要警告、末时刻、样本数、反力平衡及尚未验证的项目。
结论范围　说明与参考工况的差异、采用的假设及是否需要进一步验证。
```
