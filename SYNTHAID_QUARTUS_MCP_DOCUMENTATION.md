# synthaid-quartus-mcp 技术文档

## 概述

`synthaid-quartus-mcp` 是一个 MCP（Model Context Protocol）服务器，用于让 AI 工具（Claude Code / Cursor / Codex）通过标准化的工具调用接口控制 Intel Quartus Prime FPGA 开发流程。

- **版本**: 0.1.0
- **Python**: >= 3.10
- **依赖**: `mcp >= 1.0.0`

---

## 设计哲学

项目仅有 **22 个工具**（对比 vivado-mcp 的 30 个），遵循极简原则：Quartus 的 Tcl 命令体系已经足够强大，AI 可以直接通过 `run_tcl` 工具自行组合任何 Tcl 操作。保留的工具是那些**在原始 Tcl 之上有增值**的操作：

1. **结构化解析**：时序报告 / IO 报告 / 资源利用率报告 → JSON 结构化输出
2. **诊断智能**：Critical Warning / Error 的分类和提取
3. **跨命令协议**：Sentinel 帧协议、会话管理、超时控制、安全检查
4. **离线分析**：无需启动 Quartus 进程即可解析 `.qpf`、`.qsf`、`.sdc` 文件

其他所有操作（创建工程、添加源文件、运行报告、配置 IP 等）全部通过 `run_tcl("...")` 完成。

---

## 架构总览

```
AI 工具 (Claude/Cursor/Codex)
       |
       |  stdio (json-rpc / MCP 协议)
       v
  FastMCP Server (mcp.server.fastmcp)
       |
       |  lifespan context
       v
  SessionManager (管理多个 Quartus 会话)
       |
       |  每个 session_id 对应一个独立实例
       v
  QuartusSession (quartus_sh -s 子进程)
       |
       |  catch + UUID sentinel 协议
       |  stdin/stdout 通信
       v
  quartus_sh -s (交互式 Tcl shell)
```

### 核心模块结构

| 模块 | 路径 | 职责 |
|------|------|------|
| `server.py` | `src/synthaid_quartus_mcp/server.py` | FastMCP 服务器实例、lifespan 管理、工具注册入口、Resources/Prompts 定义 |
| `config.py` | `src/synthaid_quartus_mcp/config.py` | Quartus 路径自动检测（env var → PATH → 默认安装目录） |
| `__main__.py` | `src/synthaid_quartus_mcp/__main__.py` | CLI 入口（`serve` / `version` 子命令） |
| `quartus/base_session.py` | `src/synthaid_quartus_mcp/quartus/base_session.py` | 会话抽象基类（状态枚举、接口定义） |
| `quartus/session.py` | `src/synthaid_quartus_mcp/quartus/session.py` | QuartusSession 实现（子进程、sentinel 通信、stderr 缓冲） |
| `quartus/session_manager.py` | `src/synthaid_quartus_mcp/quartus/session_manager.py` | SessionManager（多会话管理、启动/关闭/清理） |
| `quartus/tcl_utils.py` | `src/synthaid_quartus_mcp/quartus/tcl_utils.py` | Tcl 命令包装（hex 编码防注入）、输出清理、安全引用、路径转换 |
| `tools/session_tools.py` | `src/synthaid_quartus_mcp/tools/session_tools.py` | 会话管理工具：`start_session`, `stop_session`, `list_sessions` |
| `tools/tcl_tools.py` | `src/synthaid_quartus_mcp/tools/tcl_tools.py` | Tcl 执行工具：`run_tcl`, `safe_tcl` |
| `tools/flow_tools.py` | `src/synthaid_quartus_mcp/tools/flow_tools.py` | 设计流程工具：`run_compilation` 等 6 个 |
| `tools/diagnostic_tools.py` | `src/synthaid_quartus_mcp/tools/diagnostic_tools.py` | 诊断工具：`get_critical_warnings`, `check_bitstream_readiness` |
| `tools/report_tools.py` | `src/synthaid_quartus_mcp/tools/report_tools.py` | 报告工具：`get_timing_report`, `get_utilization_report`, `get_io_report` |
| `tools/introspect_tools.py` | `src/synthaid_quartus_mcp/tools/introspect_tools.py` | 工程内省工具：`get_project_info`, `get_next_suggestion`, `get_pre_commit_summary` |
| `analysis/qpf_parser.py` | `src/synthaid_quartus_mcp/analysis/qpf_parser.py` | QPF 工程文件解析器 |
| `analysis/qsf_parser.py` | `src/synthaid_quartus_mcp/analysis/qsf_parser.py` | QSF 设置文件解析器 |
| `analysis/sdc_parser.py` | `src/synthaid_quartus_mcp/analysis/sdc_parser.py` | SDC 时序约束解析器 |
| `analysis/timing_parser.py` | `src/synthaid_quartus_mcp/analysis/timing_parser.py` | 时序报告解析器 |
| `analysis/utilization_parser.py` | `src/synthaid_quartus_mcp/analysis/utilization_parser.py` | 资源利用率报告解析器 |
| `analysis/warning_parser.py` | `src/synthaid_quartus_mcp/analysis/warning_parser.py` | Warning/Error 分类解析器 |

---

## 核心机制详解

### 1. Quartus 路径自动检测

检测优先级（`config.py`）：
1. 用户传入的 `quartus_path` 参数
2. 环境变量 `QUARTUS_PATH`
3. 系统 PATH 中的 `quartus_sh` / `quartus_sh.exe`
4. 平台默认安装路径（自动选择最新版本）：
   - Windows: `C:/intelFPGA/*/quartus/bin64/`, `C:/intelFPGA_lite/*/...`, `D:/intelFPGA/*/...`
   - Linux: `/opt/intelFPGA/*/quartus/bin/`, `/opt/altera/*/...`, `~/intelFPGA/*/...`

### 2. Sentinel 通信协议

每次向 `quartus_sh -s` 子进程发送 Tcl 命令时，使用 **catch + UUID sentinel** 协议确保可靠通信：

```tcl
# AI 发送端（Python 端编码后写入 stdin）
set __cmd [encoding convertfrom utf-8 [binary format H* <hex_encoded_command>]]
set __rc [catch {uplevel #0 } __out __opts]
if { == 0} { puts  }
if { != 0} { puts "QMCP_ERR: " }
puts "<<<QMCP_XXXXXXXXXXXX_RC=>>>"
flush stdout

# AI 接收端（Python 从 stdout 逐行读取）
# ... 正常输出行 ...
# <<<QMCP_XXXXXXXXXXXX_RC=0>>>   ← sentinel 标记命令结束
```

**设计要点**：
- 命令通过 hex 编码后传入 Tcl（`binary format H*`），完全防止 Tcl 注入
- UUID sentinel 保证输出边界可靠识别
- `catch` 块捕获所有 Tcl 错误，通过 `QMCP_ERR:` 前缀返回
- 每条命令序列化执行（`asyncio.Lock` 保护），避免并发冲突

### 3. 双编码层

Quartus 子进程输出解码（`tcl_utils.py:decode_quartus_output`）支持双编码层回退，专门应对 Windows 中文系统编码问题：
1. UTF-8 严格解码 → 成功且不含 U+FFFD → 返回
2. UTF-8 失败或含 U+FFFD → 回退到系统 ANSI（Windows 中文系统为 CP936）

### 4. 会话状态机

```
STOPPED ──start()──► STARTING ──(成功)──► READY
                        │                    │
                        │ (失败)             │ execute()
                        ▼                    ▼
                      ERROR               BUSY
                                            │
                             (完成) ──► READY
                             (异常) ──► READY/ERROR

READY/BUSY/ERROR ──stop()──► STOPPED
```

### 5. 安全引用 (`safe_tcl`)

`tcl_utils.py:tcl_quote` 提供完整的 Tcl 字符串转义：

| 原始字符 | 转义后 |
|----------|--------|
| `\\` | `\\\\` |
| `"` | `\"` |
| ` | `\ |
| `[` `]` | `\[` `\]` |
| `{` `}` | `\{` `\}` |

`safe_tcl` 工具接收模板字符串 `{0}`, `{1}` ... 占位符，自动对参数进行 `tcl_quote` 再填入，杜绝注入风险。

### 6. 会话管理 (`SessionManager`)

- 每个 `session_id` 映射到一个独立的 `QuartusSession` 实例
- `session_id` 限制：字母、数字、下划线、连字符，长度 1-64
- 自动检测并清理已死亡的会话（`get()` 时检查 `is_alive`）
- 服务器关闭时批量清理所有会话（`close_all()`）
- stderr 环形缓冲区（200 行）持续从子进程采集错误信息，出错时自动追加到输出

---

## 22 个工具完整说明

### 会话管理 (3 个)

**`start_session`**
- 启动 `quartus_sh -s` 交互式 Tcl shell
- 参数：`session_id`（默认 "default"）、`quartus_path`（可选）、`timeout`（默认 60s）
- 返回：会话状态、Quartus 路径、启动信息

**`stop_session`**
- 关闭指定会话
- 发送 `exit` 命令，超时后 `kill()`
- 会话关闭失败时保留会话引用，允许重试

**`list_sessions`**
- 列出所有活跃会话的 JSON 状态数组
- 包含 `session_id`, `mode`, `state`, `quartus_path`, `is_alive`, `uptime_seconds`

### Tcl 执行 (2 个)

**`run_tcl`** — 核心工具

AI 可通过此工具执行**任意** Quartus Tcl 命令：

```tcl
project_open C:/project/my_fpga.qpf
create_timing_netlist
report_timing -setup -npaths 50
set_global_assignment -name DEVICE EP4CE22F17C6
```

参数：`tcl_command`（必填）、`session_id`、`timeout`（默认 120s）

**`safe_tcl`**

模板化 Tcl 执行，自动引用参数：

```
template: "set_global_assignment -name VERILOG_FILE {0}"
args: ["C:/src/with spaces/top.v"]
→ 自动生成: set_global_assignment -name VERILOG_FILE "C:/src/with spaces/top.v"
```

参数：`template`（含 `{0}`, `{1}` 占位符）、`args`（JSON 数组字符串）
### 设计流程 (6 个)

**`run_compilation`** — 全流程编译

执行 `execute_flow -compile`，包含 synthesis + fitter + assembler。默认超时 3600s。

**`run_synthesis`** — 分析与综合

执行 `execute_module -tool map`。默认超时 1800s。

**`run_fitter`** — 布局布线

执行 `execute_module -tool fit`。默认超时 3600s。

**`run_assembler`** — 生成 .sof

执行 `execute_module -tool asm`。默认超时 600s。

**`get_flow_progress`** — 编译进度

通过 glob 检查 `*.map.rpt`, `*.fit.rpt`, `*.asm.rpt`, `*.tan.rpt` 是否存在，返回每个阶段的 done/not run 状态。

**`program_device`** — FPGA 下载

通过 `quartus_pgm` 命令行工具执行 JTAG 编程。
- 自动搜索 `output_files/*.sof`
- 参数：`sof_path`（可选，自动检测）、`cable`（默认 "1"）

### 诊断 (2 个)

**`get_critical_warnings`** — 关键警告/错误分类

从编译报告中提取并分类：
- **Critical Warning** 条目
- **Error** 条目

参数：`compare_with_last`（预留，暂未实现）

**`check_bitstream_readiness`** — 下载前安全检查

- `READY`: `output_files/*.sof` 存在
- `WARN`: .sof 不存在，但 `*.fit.rpt` 存在（布局布线完成，需要 assembler）
- `BLOCK`: 什么都还没完成
### 结构化报告 (3 个)

**`get_timing_report`** — 时序分析报告

从 `report_timing` 输出中提取：
- **WNS** (Worst Negative Slack)
- **PASS / FAIL** 判断
- 原始报告内容（前 3000 字符）
- FAIL 时自动提示 CDC 分析和 multicycle/false_path 约束建议

内部调用 Tcl：
```tcl
set clks [get_clocks -quiet]
report_timing -to_clock  -setup -npaths 100 -panel_name {Timing Report}
```

**`get_utilization_report`** — 资源利用率

生成 Resource Usage 和 IO Usage 面板报告。返回原始 Tcl 输出。

**`get_io_report`** — I/O 引脚分配

执行 `report_io -panel_name {IO Report}`，返回引脚分配详情。

### 工程内省 (3 个)

**`get_project_info`** — 工程基本信息

返回：TOP_LEVEL_ENTITY, DEVICE, FAMILY。

**`get_next_suggestion`** — 工作流导航

根据当前工程状态智能建议下一步操作：

| 状态 | 建议 |
|------|------|
| 无工程 | `project_open <path>` |
| 无顶层实体 | `set_global_assignment -name TOP_LEVEL_ENTITY` |
| 未综合 | `run_synthesis()` |
| 未布局布线 | `run_fitter()` |
| 未生成 bitstream | `run_assembler()`, then `get_timing_report()` |
| 全部完成 | `get_timing_report()`, then `program_device()` |

**`get_pre_commit_summary`** — Git 提交摘要

生成 Markdown 格式的构建摘要（Top 模块名、Device 型号），适合放入 git commit body。
### 离线解析 (3 个)

这些工具**不需要运行 Quartus 进程**，直接读取文件。

**`parse_qpf`** — QPF 工程文件解析

解析 `.qpf` 键值对格式，提取：
- `PROJECT_REVISION` → `project_name`
- `PROJECT_VERSION` → `project_version`
- 其他赋值 → `raw_assignments` 列表

**`parse_qsf`** — QSF 设置文件解析

解析 `.qsf` 中的 `set_global_assignment` 命令，分类提取：
- `source_files`: SOURCE_FILE / VERILOG_FILE / VHDL_FILE / SYSTEMVERILOG_FILE / BDF_FILE
- `sdc_files`: SDC_FILE
- `assignments`: 其他所有赋值（DEVICE, FAMILY, TOP_LEVEL_ENTITY 等）

使用 `shlex` 解析多行参数，支持引号包裹值。

**`parse_sdc`** — SDC 约束文件解析

解析 `.sdc` 文件中的时序约束命令：

| 识别命令 | 说明 |
|----------|------|
| `create_clock` | 主时钟定义 |
| `create_generated_clock` | 生成时钟 |
| `set_input_delay` | 输入延迟 |
| `set_output_delay` | 输出延迟 |
| `set_false_path` | 伪路径 |
| `set_multicycle_path` | 多周期路径 |
| `set_clock_groups` | 时钟分组 |
| `set_clock_uncertainty` | 时钟不确定性 |
| `set_max_delay` / `set_min_delay` | 最大/最小时延 |

返回 `SdcConstraint` 对象列表，包含 `command`, `args`, `raw`（原始行）。
---

## Resources & Prompts

### MCP Resources

| URI | 说明 |
|-----|------|
| `synthaid-quartus://sessions` | 所有活跃会话的 JSON 列表 |
| `synthaid-quartus://session/{session_id}/status` | 指定会话的详细状态字典 |

### MCP Prompts

| Prompt 名 | 说明 |
|-----------|------|
| `fpga_workflow` | 标准 FPGA 开发工作流（11 步骤） |
| `debug_timing` | 时序违规调试流程（6 步骤 + 修复建议） |

---

## 离线解析器数据结构

### QpfProject (`qpf_parser.py`)

```
QpfProject:
  project_name: str
  project_version: str
  top_level_entity: str
  family: str
  device: str
  raw_assignments: list[(key, value)]
```

### QsfSettings (`qsf_parser.py`)

```
QsfSettings:
  assignments: list[QsfAssignment(name, value, target)]
  source_files: list[str]
  sdc_files: list[str]
  .get_first(name) → str | None
```

### SdcConstraint (`sdc_parser.py`)

```
SdcConstraint:
  command: str      # e.g. "create_clock"
  args: list[str]   # remaining tokens
  raw: str          # original line
```

### TimingReport (`timing_parser.py`)

```
TimingReport:
  clock: str
  wns: float | None        # Worst Negative Slack
  tns: float | None        # Total Negative Slack
  failing_endpoints: int
  total_endpoints: int
  paths: list[TimingPath]
  .passed → bool
```

### UtilizationReport (`utilization_parser.py`)

```
UtilizationReport:
  resources: list[ResourceEntry(name, used, available, percent)]
  device: str
  .critical_resources → list  (percent > 90%)
  .warning_resources → list   (70% < percent <= 90%)
```

### WarningReport (`warning_parser.py`)

```
WarningReport:
  errors: list[WarningEntry]
  critical_warnings: list[WarningEntry]
  warnings: list[WarningEntry]
  .has_errors → bool
```
---

## 安装与配置

### 安装

```bash
cd synthaid_quartus_mcp
pip install -e .
```

### MCP 客户端配置

以 Claude Code（`~/.claude.json`）为例：

```json
{
  "mcpServers": {
    "synthaid_quartus": {
      "command": "python",
      "args": ["-m", "synthaid_quartus_mcp"],
      "env": {
        "QUARTUS_PATH": "C:/intelFPGA/21.1/quartus/bin64/quartus_sh.exe"
      },
      "type": "stdio"
    }
  }
}
```

如果 `quartus_sh` 已在系统 PATH 中，可以省略 `QUARTUS_PATH` 环境变量。

CLI 命令：
```bash
python -m synthaid_quartus_mcp           # 启动 MCP 服务器（stdio 传输）
python -m synthaid_quartus_mcp serve     # 同上，显式指定
python -m synthaid_quartus_mcp version   # 显示版本号
```

### 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `QUARTUS_PATH` | quartus_sh.exe 的完整路径 | 自动检测 |
| `LOG_LEVEL` | 日志级别 (DEBUG/INFO/WARNING/ERROR) | WARNING |


### 进程生命周期

synthaid-quartus-mcp 是一个 stdio 传输的 MCP 服务器。每个 MCP 客户端（Codex、CodeBuddy、Claude Code、Cursor 等）在启动时会各自 spawn 一个独立的服务器进程。

**关键行为：**

- **每个客户端一个进程**：如果你同时打开了 Codex 和 CodeBuddy，系统中会运行两个 synthaid-quartus-mcp 进程，互不干扰。
- **进程随客户端启动**：客户端连接到 MCP 服务器时自动启动进程，无需手动运行。
- **进程随客户端退出**：关闭客户端应用时，对应的服务器进程自动终止。
- **进程内多会话**：单个进程内可以通过 start_session(session_id="...") 管理多个 Quartus 会话，不同 session_id 映射到独立的 quartus_sh -s 子进程。

`	ext
Codex  ─启动─> synthaid-quartus-mcp.exe (PID A)
                  ├── quartus_sh -s (session_id="default")
                  └── quartus_sh -s (session_id="project2")

CodeBuddy ─启动─> synthaid-quartus-mcp.exe (PID B)
                  └── quartus_sh -s (session_id="default")
`

可通过任务管理器或 Get-Process *synthaid* 查看当前运行的服务器进程。

---

## 典型工作流

### 新建工程并编译

```python
# 1. 启动会话
start_session(session_id="my_proj")

# 2. 创建工程
run_tcl("project_new my_fpga -overwrite")

# 3. 配置芯片
safe_tcl("set_global_assignment -name DEVICE {0}", args=["EP4CE22F17C6"])

# 4. 添加源文件
safe_tcl("set_global_assignment -name VERILOG_FILE {0}", args=["C:/src/top.v"])
safe_tcl("set_global_assignment -name VERILOG_FILE {0}", args=["C:/src/sub.v"])

# 5. 设置顶层
safe_tcl("set_global_assignment -name TOP_LEVEL_ENTITY {0}", args=["top"])

# 6. 添加约束
safe_tcl("set_global_assignment -name SDC_FILE {0}", args=["C:/src/constraints.sdc"])

# 7. 全流程编译
run_compilation(timeout=3600)

# 8. 检查结果
get_timing_report()     # PASS/FAIL
get_utilization_report()  # 资源使用
get_critical_warnings()   # 警告/错误

# 9. 下载
program_device()
```

### 时序问题调试

```python
# 1. 快速概览
get_timing_report()     # 查看 WNS, FAIL 数量

# 2. 时钟域分析
run_tcl("report_clock_transfers -panel_name {CDC}")

# 3. 详细路径
run_tcl("report_timing -setup -npaths 50 -detail full_path")

# 4. 方法论检查
run_tcl("report_timing -panel_name {Methodology}")

# 5. 通用修复策略：
#   - 插入流水线寄存器
#   - 调整 SDC 时钟约束
#   - 使用 set_multicycle_path / set_false_path
#   - 启用 retiming: set_global_assignment -name PHYSICAL_SYNTHESIS_REGISTER_RETIMING ON
```
---

## 与 vivado-mcp 的对比

| 特性 | vivado-mcp | synthaid-quartus-mcp |
|------|-----------|-------------|
| GUI 模式 | 支持（TCP 服务器注入 + attach） | 不支持（Quartus 无对应机制） |
| 会话模式 | GUI / Tcl / Attach 三种 | 仅 Tcl（quartus_sh -s） |
| 工具数量 | 30 | 22 |
| 分析解析器 | Timing, IO, XDC, XCI, XPR, LTX, BIT, WCFG | Timing, SDC, QPF, QSF, Warnings, Utilization |
| Quirk hints | 6 个动态提示自动追加到错误输出 | 规划中 |
| 子进程管理 | Tcl 栈帧解析 + 堆栈清理 | Sentinel 帧协议 + hex 编码 |

---

## 测试

```bash
# 安装开发依赖
pip install -e ".[dev]"

# 运行全部测试（不需要 Quartus）
pytest

# 代码格式检查
ruff check src/ tests/
```

测试覆盖：
- 配置检测 (`test_config.py`)
- Tcl 工具函数 (`test_tcl_utils.py`)：引用、编码、sentinel 生成、路径转换
- 离线解析器 (`tests/analysis/`)：QPF、QSF、SDC 解析

---

## 版本历史

### 0.1.0 (2026-06-18)

- 初始版本
- 基于 `quartus_sh -s` 子进程的会话管理，使用 catch + UUID sentinel 协议
- 22 个工具：会话管理、Tcl 执行、流程阶段、诊断、结构化报告、工程内省、离线解析
- Hex 编码 Tcl 命令包装防止注入
- Windows 中文系统双编码层回退（UTF-8 → MBCS）
- 离线解析器：.qpf, .qsf, .sdc, 时序报告, warnings, 资源利用率