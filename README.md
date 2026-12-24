<p align="center">
  <img src="app-icon.svg" alt="wovenday" width="88" height="88" />
</p>

<div align="center">

# WovenDay · 织就光阴

**被细细织就的一日光阴** ——— 应用程序及窗口使用情况追踪记录工具。

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4?style=flat-square)](#系统要求)[![Version](https://img.shields.io/badge/version-0.1.0-success?style=flat-square)](https://github.com/McQueen979/WovenDay/releases)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#技术栈)
[![PyQt5](https://img.shields.io/badge/GUI-PyQt5-41CD52?style=flat-square&logo=qt&logoColor=white)](#技术栈)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)

**简体中文** | [English](README.en.md)

</div>

> **WovenDay** /ˈwoʊvən deɪ/ —— 交织的光阴。把每天的窗口停留、切换与使用痕迹，织成一张时间谱。

<p align="center">
  <img src="docs/images/day-view.png" alt="WovenDay 织就光阴视图大图" width="100%">
</p>

## 目录

<table width="100%">
<tr>
<td valign="top">
<a href="#项目概述">项目概述</a><br>
<a href="#功能特性">功能特性</a><br>
<a href="#界面预览">界面预览</a><br>
<a href="#系统架构">系统架构</a><br>
<a href="#技术栈">技术栈</a><br>
<a href="#系统要求">系统要求</a>
</td>
<td valign="top">
<a href="#快速开始">快速开始</a><br>
<a href="#使用说明">使用说明</a><br>
<a href="#数据存储与隐私">数据存储与隐私</a><br>
<a href="#构建与打包">构建与打包</a><br>
<a href="#项目结构">项目结构</a><br>
<a href="#配置说明">配置说明</a>
</td>
<td valign="top">
<a href="#常见问题">常见问题</a><br>
<a href="#已知限制">已知限制</a><br>
<a href="#项目文档">项目文档</a><br>
<a href="#贡献指南">贡献指南</a><br>
<a href="#许可证">许可证</a><br>
<a href="#致谢">致谢</a>
</td>
</tr>
</table>

## 项目概述

WovenDay（织就光阴）是一款面向 Windows 10/11 的本地桌面使用记录与统计工具。程序常驻系统托盘，以 1 秒为轮询间隔记录前台应用及窗口标题，按日和按周汇总使用时长，并提供时间轴、统计表、图表和多格式数据导出。

所有运行数据均保存在本机 SQLite 数据库中。程序不依赖网络服务，不包含遥测、账号系统或数据上传功能。

## 功能特性

### 后台记录

- 以 1 秒为轮询间隔读取前台窗口所属进程和窗口标题。
- 应用与文档使用时长按秒增量写入数据库；当前活动记录保持“使用中”状态，切换应用或退出时结束。
- 键鼠无操作超过 2 分钟后暂停普通应用记录，并按最后一次键鼠输入时间回滚该段空闲时长；恢复操作后继续记录。
- 通过 Windows 音频会话判断媒体是否真正在播放；浏览器或桌面播放器在播放音频/视频时，空闲期间继续记录该媒体应用。
- 最小记录阈值可配置，短于该阈值的应用切换会被合并到前一个应用。
- 关闭主窗口后程序保留在系统托盘，后台记录不中断。

### 日视图

- 提供 0–24 小时应用使用时间轴，支持滚轮缩放和拖拽平移。
- 时间轴刻度随缩放级别自适应，支持小时、15 分钟和 5 分钟粒度。
- 左侧为文档使用详情表，包含应用、文档标题、开始时间、结束时间和持续时间。
- 右侧为应用使用统计表，包含使用占比色条和总时长。
- 支持前一天、后一天、今天和日历选择器切换日期；在日历中点击左侧周数可跳转到对应周的周视图。
- 统计表支持复制为制表符分隔文本。

### 周视图

- 本周应用使用统计表支持按本周时长和历史总时长排序。
- 每日应用使用时长图表支持堆叠条形图和折线图。
- 条形图按当天使用时长从长到短自上而下堆叠。
- 悬停提示按当天使用时长从长到短排列，应用名与时长为独立对齐的两列；超长应用名自动截断并保留时长列对齐。
- 支持上一周、下一周、本周和日历选择器切换周范围；在日历中点击具体日期可跳转到该日期的日视图。
- 周统计表支持复制为制表符分隔文本。

### 主题与界面

- 提供粉色、薄荷绿、白色（日间）和黑色（夜间）四套主题。
- 日历弹窗、菜单、图表和对话框随当前主题切换配色。
- 主界面按钮使用统一的尺寸、圆角、边框和间距规范。
- 表格表头使用直角矩形单元格。
- 表格列宽、分割条位置等布局信息写入 `settings.json`，下次启动自动恢复。

### 数据导出

- 统一设置窗口的“数据导出”区域支持按单日或起止日期范围导出数据，日期选择使用与主界面一致的自定义日历。
- 支持 CSV、Excel（`.xlsx`）、JSON 和完整 SQLite 数据库副本。
- 导出内容包含应用使用统计、每日使用详情和文档使用详情。
- CSV 使用 UTF-8 with BOM 编码，可直接用 Excel 打开。

### 系统集成

- 支持 Windows 当前用户开机启动。
- 开机启动配置写入 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`，并清理任务管理器中遗留的禁用标记。
- 支持托盘图标双击恢复窗口、右键菜单退出。
- 退出时等待监控线程结束后再结束当前记录并关闭数据库。

## 界面预览

| 周视图（白色主题） | 周视图（黑色主题） |
| ------- | ---------------------- |
| ![周视图](docs/images/week-view1.png) | ![黑色主题周视图](docs/images/week-view2.png) |

| 设置（粉色主题） |
| ------- |
|![周视图](docs/images/setting-view.png)|
## 系统架构

```mermaid
flowchart LR
    WIN[Windows 前台窗口 API] --> MON[WindowMonitor]
    MON --> DB[(SQLite usage_data.db)]
    MON --> IDLE[空闲与媒体应用判断]
    DB --> DAY[DayView 日视图]
    DB --> WEEK[WeekView 周视图]
    DB --> EXP[DataExporter]
    EXP --> FILES[CSV / XLSX / JSON / SQLite 副本]
    SET[Settings settings.json] --> UI[MainWindow]
    THEME[ThemeManager] --> UI
    DAY --> UI
    WEEK --> UI
```

主要模块职责如下：

| 模块                | 职责                                                             |
| ------------------- | ---------------------------------------------------------------- |
| `main.py`           | 创建应用、数据库、设置、主题和监控器，启动 Qt 事件循环           |
| `monitor.py`        | 轮询前台窗口、维护活动记录、处理空闲和媒体应用规则、线程安全停止 |
| `database.py`       | 创建 SQLite 表结构，维护应用、使用记录、窗口标题和电脑状态数据   |
| `ui_main.py`        | 主窗口、导航、主题设置、导出、开机启动、托盘和安全退出           |
| `ui_day_view.py`    | 日视图、时间轴、文档使用详情、应用使用统计                       |
| `ui_week_view.py`   | 周视图、统计表、条形图/折线图和悬停提示                          |
| `exporter.py`       | CSV、Excel、JSON 和 SQLite 数据库副本导出                        |
| `theme.py`          | 四套主题配色与 QSS 样式生成                                      |
| `settings.py`       | `settings.json` 读写和布局持久化                                 |
| `icon_extractor.py` | 从可执行文件提取图标和主色调                                     |
| `color_manager.py`  | 图标提取失败时的回退颜色分配                                     |
| `calendar_popup.py` | 自定义日历弹窗                                                   |

## 技术栈

| 技术        | 用途                          |
| ----------- | ----------------------------- |
| Python 3.11 | 编程语言                      |
| PyQt5       | 桌面图形界面                  |
| SQLite      | 本地数据存储                  |
| pywin32     | Windows 窗口和进程 API        |
| psutil      | 进程信息读取                  |
| pycaw       | Windows 音频会话检测          |
| matplotlib  | 条形图和折线图                |
| openpyxl    | Excel 导出                    |
| PyInstaller | 单文件 Windows 可执行程序构建 |

## 系统要求

- 操作系统：Windows 10 或 Windows 11，64 位。
- 便携版：无需安装 Python 环境。
- 源码运行：Python 3.11 或更高版本。
- 构建可执行程序：Python 3.11、PyInstaller 6.x。
- 运行时依赖均为本地组件，无需网络连接。

## 快速开始

### 运行便携版

1. 从 GitHub Releases 下载 `WovenDay-Portable.zip`。
2. 将压缩包解压到具有写权限的目录，例如 `D:\Tools\WovenDay`。
3. 运行 `WovenDay.exe`。
4. 首次运行会在程序所在目录创建 `usage_data.db` 和 `settings.json`。

便携版将数据库和设置文件保存在 EXE 所在目录。升级时替换 `WovenDay.exe` 即可，保留同目录下的 `usage_data.db` 和 `settings.json` 以继续使用历史数据。

### 从源码运行

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

如需构建可执行程序：

```powershell
pip install -r requirements-dev.txt
pyinstaller --noconfirm --clean WovenDay.spec
```

构建产物位于 `dist\WovenDay.exe`。

## 使用说明

### 日视图

- 使用“前一天”“后一天”“今天”或日历按钮切换日期。
- 在时间轴上滚动鼠标滚轮可缩放显示范围，按住左键拖拽可平移。
- 时间轴悬停显示当前时间段对应的应用。
- 左侧表格展示窗口标题记录，右侧表格展示当天应用使用统计。
- 点击“复制”可将右侧统计表复制到剪贴板。

### 周视图

- 使用“上一周”“下一周”“本周”或日历按钮切换周范围。
- 点击“本周时长”或“历史总时长”表头可切换排序方式。
- 使用“条形图”“折线图”按钮切换图表类型。
- 将鼠标悬停在条形图上可查看当天各应用的使用时长。
- 点击“复制”可将周统计表复制到剪贴板。

### 设置窗口

点击主界面顶部的“设置”按钮打开统一的浮动设置窗口，窗口内包含主题设置、数据导出、开机启动、跟踪设置和软件说明。

- **主题设置**：四种主题横向排列，点击即可实时预览整个界面；只有点击窗口底部的“确定”后才会保存到 `settings.json` 并正式应用，取消或关闭窗口会恢复原主题。
- **数据导出**：支持单日、起止日期范围或数据库副本，日期选择器与主界面日历弹窗保持一致。
- **开机启动**：勾选后显示对勾，确认后写入当前用户启动项并清除任务管理器中可能遗留的禁用标记。
- **跟踪设置**：使用圆润的粘土风格上下箭头调整“最短持续时间”。
- **软件说明**：展示作者、GitHub 项目主页、问题反馈入口与 MIT 开源许可信息。

点击窗口底部的“确定”会统一保存主题、开机启动和跟踪设置；点击“取消”不会保存本次修改。

### 数据导出

在设置窗口的“数据导出”区域选择以下内容：

| 导出内容   | 说明                                             |
| ---------- | ------------------------------------------------ |
| 单日数据   | 导出指定日期的应用统计和文档使用详情             |
| 日期范围   | 导出起止日期范围内的应用统计、每日详情和文档详情 |
| 数据库副本 | 导出完整 SQLite 数据库文件，可用于备份或迁移     |

单日和日期范围支持 CSV、Excel、JSON 三种格式；数据库副本保存为 `.db` 文件。

### 开机启动

在设置窗口的“开机启动”区域勾选“开机时自动启动 WovenDay”，再点击窗口底部的“确定”。程序写入当前用户启动项，同时清除 Windows 任务管理器中可能遗留的禁用标记。

如移动了 `WovenDay.exe` 所在目录，需要重新打开设置窗口并在“开机启动”区域确认一次，以更新启动路径。

### 系统托盘

- 关闭主窗口时程序最小化到系统托盘，不结束监控。
- 双击托盘图标恢复主窗口。
- 右键托盘图标可选择“显示主窗口”或“退出”。
- 退出时程序等待监控线程完成当前写入，再关闭数据库连接。

## 数据存储与隐私

### 本地文件

| 文件            | 默认位置                  | 说明                         |
| --------------- | ------------------------- | ---------------------------- |
| `usage_data.db` | EXE 所在目录 / 项目根目录 | SQLite 数据库                |
| `settings.json` | EXE 所在目录 / 项目根目录 | 主题、最小记录阈值和界面布局 |

### 数据库表结构

| 表               | 内容                               |
| ---------------- | ---------------------------------- |
| `apps`           | 应用名称、主题颜色、可执行文件路径 |
| `app_usage`      | 应用使用时间段与持续时长           |
| `window_titles`  | 窗口标题、使用时间段与持续时长     |
| `computer_usage` | 电脑活跃/空闲状态记录              |

### 隐私说明

- 全部记录保存在本机，程序不发送使用记录、窗口标题或统计结果。
- 窗口标题可能包含文档名、网页标题、文件路径或其他敏感信息。
- 不要将 `usage_data.db`、`settings.json` 或导出文件提交到公开仓库。
- 分享数据前建议使用导出功能生成脱敏样本，或检查数据库内容。
- 数据库未加密，程序依赖操作系统账户权限保护本地文件。

## 构建与打包

仓库提供 `WovenDay.spec` 作为可复现构建配置：

```powershell
pyinstaller --noconfirm --clean WovenDay.spec
```

等价的手动命令：

```powershell
pyinstaller --noconfirm --onefile --windowed --name "WovenDay" --icon "app_icon.ico" main.py
```

构建产物位于 `dist\`。发布前建议删除同目录中的数据库、设置文件和个人导出文件，仅分发可执行程序和说明文档。

## 项目结构

```text
wovenday/
├─ main.py
├─ monitor.py
├─ database.py
├─ exporter.py
├─ settings.py
├─ theme.py
├─ color_manager.py
├─ icon_extractor.py
├─ calendar_popup.py
├─ ui_main.py
├─ ui_day_view.py
├─ ui_week_view.py
├─ app_icon.ico
├─ app-icon.svg
├─ 图标.png
├─ WovenDay.spec
├─ requirements.txt
├─ requirements-dev.txt
├─ 功能说明文档.md
├─ docs/
│  └─ images/
│     ├─ day-view.png
│     ├─ week-view.png
│     ├─ week-view-dark.png
│     └─ theme-settings.png
├─ README.md
├─ README.en.md
├─ LICENSE
├─ .gitignore
└─ .gitattributes
```

以下内容仅用于本地开发或运行，已配置为不进入 Git 仓库：

- `usage_data.db`、`settings.json`、`debug.log`
- `build/`、`dist/`、`release/`
- `.venv/`、`__pycache__/`
- `*.zip`、`*.exe`
- `产品需求文档.md`、`UI/`、`说明/`（内部草稿、外部样式模板和旧界面截图）

## 配置说明

`settings.json` 由程序自动创建，常用字段如下：

```json
{
  "theme": "pink",
  "min_duration": 5,
  "day_doc_table_col_widths": [40, 40, 100, 250, 90, 90, 90],
  "day_stats_table_col_widths": [40, 40, 120, 200, 90],
  "day_splitter_sizes": [400, 400]
}
```

| 字段                         | 说明                                               |
| ---------------------------- | -------------------------------------------------- |
| `theme`                      | 当前主题：`pink`、`mint`、`white`、`black`         |
| `min_duration`               | 最小记录阈值，单位为秒；短于该阈值的应用切换会合并 |
| `day_doc_table_col_widths`   | 文档详情表列宽                                     |
| `day_stats_table_col_widths` | 当天应用统计表列宽                                 |
| `day_splitter_sizes`         | 日视图左右分栏宽度                                 |

## 常见问题

### 开机启动未生效

确认程序位于固定目录且该目录可访问。重新打开设置窗口，在“开机启动”区域确认一次，以写入当前 EXE 路径并清除 Windows 任务管理器的禁用标记。移动 EXE 后需要更新启动路径。

### 为什么关闭窗口后程序仍在运行

关闭主窗口只会隐藏到系统托盘，监控线程继续工作。需要完全退出时，使用托盘右键菜单中的“退出”。

### 重启后没有历史数据

确认 `usage_data.db` 位于 `WovenDay.exe` 所在目录。若程序放在 `Program Files` 等受保护目录，数据库可能无法写入；建议将程序放在用户目录或具有写权限的工具目录。

### Excel 导出失败

源码运行时需要安装 `openpyxl`：

```powershell
pip install openpyxl
```

便携版已包含该依赖。

### 如何备份或迁移数据

退出程序后复制 `usage_data.db` 和 `settings.json`。在新位置将两个文件与 `WovenDay.exe` 放在同一目录即可继续使用。也可以使用“导出数据”中的“数据库副本”功能生成备份。

### 使用时长与系统记录存在差异

程序以 1 秒为轮询间隔读取前台窗口，采用 2 分钟空闲阈值，并通过系统音频会话判断媒体是否正在播放。窗口标题或应用切换时间极短时，记录可能被合并或按轮询周期归类。

## 已知限制

- 仅支持 Windows 10/11 及 Windows API，不提供 Linux 或 macOS 版本。
- 程序为本地单用户工具，不包含账号系统、云同步或远程管理。
- 数据库未加密，依赖操作系统文件权限保护。
- 数据默认保存在程序所在目录，放入受保护目录时可能存在写入权限问题。
- 不包含自动更新机制。
- 当前仓库未提供自动化测试套件，修改后需执行针对性验证。
- 条形图统计取本周使用时长前 10 的应用，其余应用合并为“其他”。

## 项目文档

- [功能说明文档](功能说明文档.md)
- [English README](README.en.md)

## 贡献指南

欢迎通过 Issue 报告缺陷或提交 Pull Request。

提交 Issue 时请提供：

- Windows 版本和 Python 版本（源码运行时）
- 复现步骤、预期结果和实际结果
- 相关错误信息或日志
- 如涉及数据问题，请先删除或替换个人窗口标题、应用名称和路径

提交 Pull Request 时请遵循以下要求：

- 每个提交聚焦单一问题，避免混入格式化和无关改动。
- 保持现有模块划分和代码风格。
- 修改监控、数据库或导出逻辑时，说明验证过程和测试数据。
- 不要提交 `usage_data.db`、`settings.json`、`debug.log`、构建产物或个人导出文件。
- 贡献代码默认按 MIT License 授权。

## 许可证

[MIT](LICENSE) © 2026 McQueen979

## 致谢

本项目使用以下开源组件：

- [PyQt5](https://www.riverbankcomputing.com/software/pyqt/)
- [matplotlib](https://matplotlib.org/)
- [psutil](https://github.com/giampaolo/psutil)
- [pycaw](https://github.com/AndreMiras/pycaw)
- [pywin32](https://github.com/mhammond/pywin32)
- [openpyxl](https://openpyxl.readthedocs.io/)
- [PyInstaller](https://pyinstaller.org/)
