<p align="center">
  <img src="app-icon.svg" alt="wovenday" width="88" height="88" />
</p>

<div align="center">

# WovenDay · 织就光阴

**Time, finely woven** — an application and window usage tracking tool.

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4?style=flat-square)](#requirements)[![Version](https://img.shields.io/badge/version-0.1.0-success?style=flat-square)](https://github.com/McQueen979/WovenDay/releases)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#technology-stack)
[![PyQt5](https://img.shields.io/badge/GUI-PyQt5-41CD52?style=flat-square&logo=qt&logoColor=white)](#technology-stack)
[![License](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)

**English** | [简体中文](README.md)

</div>

> **WovenDay** /ˈwoʊvən deɪ/ — woven time. The name joins _woven_, the uniting of threads into fabric, with _day_: daily window dwell, switches, and usage traces are woven into a single time spectrum.

<p align="center">
  <img src="docs/images/day-view.png" alt="WovenDay day view" width="100%">
</p>

## Contents

<table width="100%">
<tr>
<td valign="top">
<a href="#overview">Overview</a><br>
<a href="#features">Features</a><br>
<a href="#interface-preview">Interface Preview</a><br>
<a href="#architecture">Architecture</a><br>
<a href="#technology-stack">Technology Stack</a><br>
<a href="#requirements">Requirements</a>
</td>
<td valign="top">
<a href="#getting-started">Getting Started</a><br>
<a href="#usage">Usage</a><br>
<a href="#data-storage-and-privacy">Data Storage and Privacy</a><br>
<a href="#build-and-packaging">Build and Packaging</a><br>
<a href="#project-structure">Project Structure</a><br>
<a href="#configuration">Configuration</a>
</td>
<td valign="top">
<a href="#faq">FAQ</a><br>
<a href="#known-limitations">Known Limitations</a><br>
<a href="#documentation">Documentation</a><br>
<a href="#contributing">Contributing</a><br>
<a href="#license">License</a><br>
<a href="#acknowledgements">Acknowledgements</a>
</td>
</tr>
</table>

## Overview

WovenDay is a local desktop usage recording and reporting application for Windows 10/11. It runs in the system tray, polls the foreground window at a 1-second interval, records application and window-title activity, aggregates duration by day and week, and provides timeline, tabular, chart, and export views.

All runtime data is stored in a local SQLite database. The application does not depend on network services and contains no telemetry, account system, or data-upload functionality.

## Features

### Background Recording

- Reads the foreground window process and window title at a 1-second polling interval.
- Persists application and document duration incrementally; the active record remains in the “in use” state until the application switches or exits.
- Pauses regular application recording after 2 minutes without keyboard or mouse input, rolling back the idle span to the last input time, and resumes when input activity returns.
- Uses Windows audio sessions to verify that media is actually playing; browsers or desktop players playing audio/video continue to be recorded while idle.
- Provides a configurable minimum-duration threshold. Application switches shorter than the threshold are merged into the previous application.
- Keeps running in the system tray after the main window is closed.

### Day View

- Displays a 0–24 hour application usage timeline with mouse-wheel zoom and drag panning.
- Adapts timeline ticks to the zoom level, with hour, 15-minute, and 5-minute precision.
- Shows a document usage table with application, document title, start time, end time, and duration.
- Shows an application usage table with percentage bars and total duration.
- Supports previous day, next day, today, and calendar navigation; clicking a week number in the calendar opens that week in the week view.
- Supports copying the application usage table as tab-separated text.

### Week View

- Displays a weekly application usage table sortable by weekly duration and all-time duration.
- Provides stacked bar charts and line charts for daily application usage.
- Stacks bar segments in descending order of each day’s usage duration, from top to bottom.
- Sorts hover tooltips by each day’s usage duration in descending order. Application names and durations are rendered as two aligned columns; long names are truncated while the duration column remains aligned.
- Supports previous week, next week, current week, and calendar navigation; clicking a date in the calendar opens that date in the day view.
- Supports copying the weekly usage table as tab-separated text.

### Themes and Interface

- Provides four themes: pink, mint, white (light), and black (dark).
- Applies the active theme to the calendar popup, menus, charts, and dialogs.
- Uses consistent dimensions, corner radii, borders, and spacing for primary controls.
- Renders table headers as rectangular cells without rounded corners.
- Persists column widths, splitter positions, and other layout state in `settings.json`.

### Data Export

- Exports data for a single day or an arbitrary date range from the Data Export section of the unified settings window, using the same custom calendar picker as the main views.
- Supports CSV, Excel (`.xlsx`), JSON, and complete SQLite database copies.
- Includes application usage statistics, daily usage details, and document usage details.
- Writes CSV files as UTF-8 with BOM for direct use in Excel.

### Windows Integration

- Supports per-user startup configuration on Windows.
- Writes the startup entry to `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` and clears stale disabled markers from Task Manager.
- Supports restoring the window by double-clicking the tray icon and exiting from the tray context menu.
- Waits for the monitoring thread to finish before closing the active record and database connection.

## Interface Preview

| Week view (mint theme)                  | Week view (dark theme)                                  | Theme settings                                    |
| --------------------------------------- | ------------------------------------------------------- | ------------------------------------------------- |
| ![Week view](docs/images/week-view.png) | ![Dark theme week view](docs/images/week-view-dark.png) | ![Theme settings](docs/images/theme-settings.png) |

## Architecture

```mermaid
flowchart LR
    WIN[Windows foreground window API] --> MON[WindowMonitor]
    MON --> DB[(SQLite usage_data.db)]
    MON --> IDLE[Idle and media-app evaluation]
    DB --> DAY[DayView]
    DB --> WEEK[WeekView]
    DB --> EXP[DataExporter]
    EXP --> FILES[CSV / XLSX / JSON / SQLite copy]
    SET[Settings settings.json] --> UI[MainWindow]
    THEME[ThemeManager] --> UI
    DAY --> UI
    WEEK --> UI
```

| Module              | Responsibility                                                                                                            |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `main.py`           | Creates the application, database, settings, theme manager, and monitor; starts the Qt event loop                         |
| `monitor.py`        | Polls the foreground window, maintains active records, evaluates idle and media rules, and stops the worker thread safely |
| `database.py`       | Creates the SQLite schema and manages application, usage, window-title, and computer-state records                        |
| `ui_main.py`        | Main window, navigation, theme settings, export, startup configuration, tray integration, and shutdown                    |
| `ui_day_view.py`    | Day view, timeline, document usage table, and application usage table                                                     |
| `ui_week_view.py`   | Week view, usage table, bar/line charts, and hover tooltips                                                               |
| `exporter.py`       | CSV, Excel, JSON, and SQLite database-copy export                                                                         |
| `theme.py`          | Theme color definitions and QSS style generation                                                                          |
| `settings.py`       | Read/write access to `settings.json` and layout persistence                                                               |
| `icon_extractor.py` | Icon and dominant-color extraction from executable files                                                                  |
| `color_manager.py`  | Fallback color assignment when icon extraction fails                                                                      |
| `calendar_popup.py` | Custom calendar popup component                                                                                           |

## Technology Stack

| Technology  | Purpose                              |
| ----------- | ------------------------------------ |
| Python 3.11 | Programming language                 |
| PyQt5       | Desktop graphical interface          |
| SQLite      | Local data storage                   |
| pywin32     | Windows window and process APIs      |
| psutil      | Process information access           |
| pycaw       | Windows audio session detection      |
| matplotlib  | Bar charts and line charts           |
| openpyxl    | Excel export                         |
| PyInstaller | Single-file Windows executable build |

## Requirements

- Operating system: Windows 10 or Windows 11, 64-bit.
- Portable build: no Python installation required.
- Source execution: Python 3.11 or later.
- Executable build: Python 3.11 and PyInstaller 6.x.
- All runtime components are local; no network connection is required.

## Getting Started

### Portable Build

1. Download `WovenDay-Portable.zip` from GitHub Releases.
2. Extract the archive to a writable directory, such as `D:\Tools\WovenDay`.
3. Run `WovenDay.exe`.
4. On first launch, the application creates `usage_data.db` and `settings.json` in the executable directory.

The portable build stores the database and settings beside the executable. To upgrade, replace `WovenDay.exe` and keep the existing `usage_data.db` and `settings.json`.

### Running from Source

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

To build the executable:

```powershell
pip install -r requirements-dev.txt
pyinstaller --noconfirm --clean WovenDay.spec
```

The build output is written to `dist\WovenDay.exe`.

## Usage

### Day View

- Use “Previous day”, “Next day”, “Today”, or the calendar button to change the displayed date.
- Scroll the mouse wheel over the timeline to zoom and drag with the left mouse button to pan.
- Hover the timeline to display the application associated with the selected time segment.
- The left table lists window-title records; the right table lists application usage statistics for the day.
- Click “Copy” to copy the application statistics table to the clipboard.

### Week View

- Use “Previous week”, “Next week”, “Current week”, or the calendar button to change the displayed week.
- Click the “Weekly duration” or “All-time duration” header to change the sort order.
- Use the “Bar chart” and “Line chart” buttons to switch chart types.
- Hover over a bar to display each application’s duration for that day.
- Click “Copy” to copy the weekly statistics table to the clipboard.

### Settings Window

Click “设置” (Settings) at the top of the main window to open a single floating settings window containing theme settings, data export, startup, tracking settings, and software information.

- **Theme settings**: Four themes are arranged in one row. Clicking a card previews the theme across the whole app; the theme is written to `settings.json` and committed only after clicking “确定” (Confirm) at the bottom of the window. Cancelling or closing restores the previous theme.
- **Data export**: Supports single-day, date-range, or database-copy export, with the same custom calendar picker used by the main views.
- **Startup**: Shows a checkmark when enabled, writes the per-user startup entry on confirmation, and clears stale Task Manager disabled markers.
- **Tracking**: Adjusts the minimum duration with rounded clay-style up/down arrow buttons.
- **About**: Shows the author, GitHub repository, issue tracker, and MIT license information.

Clicking “确定” at the bottom saves the theme, startup, and tracking settings together; clicking “取消” (Cancel) discards the changes.

### Data Export

In the “数据导出” (Data Export) section of the settings window, choose one of the following scopes:

| Scope         | Description                                                                                |
| ------------- | ------------------------------------------------------------------------------------------ |
| Single day    | Exports application statistics and document details for one date                           |
| Date range    | Exports application statistics, daily details, and document details for the selected range |
| Database copy | Exports the complete SQLite database for backup or migration                               |

Single-day and date-range exports support CSV, Excel, and JSON. Database copies are saved as `.db` files.

### Startup Configuration

In the “开机启动” (Startup) section of the settings window, enable “开机时自动启动 WovenDay” and click “确定” at the bottom. The application writes the current user startup entry and removes any stale disabled marker left by Windows Task Manager.

If `WovenDay.exe` is moved to another directory, reopen the settings window and confirm the startup section again to update the registered executable path.

### System Tray

- Closing the main window minimizes the application to the system tray without stopping monitoring.
- Double-clicking the tray icon restores the main window.
- The tray context menu provides “Show Main Window” and “Exit”.
- On exit, the application waits for the monitoring thread to finish the current write before closing the database connection.

## Data Storage and Privacy

### Local Files

| File            | Default Location                    | Description                                         |
| --------------- | ----------------------------------- | --------------------------------------------------- |
| `usage_data.db` | Executable directory / project root | SQLite database                                     |
| `settings.json` | Executable directory / project root | Theme, minimum-duration threshold, and layout state |

### Database Schema

| Table            | Contents                                           |
| ---------------- | -------------------------------------------------- |
| `apps`           | Application name, theme color, and executable path |
| `app_usage`      | Application usage intervals and durations          |
| `window_titles`  | Window titles, usage intervals, and durations      |
| `computer_usage` | Active and idle computer-state records             |

### Privacy Notes

- All records remain on the local machine. The application does not transmit usage records, window titles, or statistics.
- Window titles may contain document names, page titles, file paths, or other sensitive information.
- Do not commit `usage_data.db`, `settings.json`, or exported files to a public repository.
- Review or sanitize exported data before sharing sample datasets.
- The database is not encrypted; protection relies on operating-system account and file permissions.

## Build and Packaging

The repository includes `WovenDay.spec` for reproducible builds:

```powershell
pyinstaller --noconfirm --clean WovenDay.spec
```

Equivalent manual command:

```powershell
pyinstaller --noconfirm --onefile --windowed --name "WovenDay" --icon "app_icon.ico" main.py
```

Build output is written to `dist\`. Before publishing, remove any database, settings file, and personal export from the output directory so that only the executable and documentation are distributed.

## Project Structure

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

The following files and directories are local development or runtime artifacts and are excluded from Git:

- `usage_data.db`, `settings.json`, `debug.log`
- `build/`, `dist/`, `release/`
- `.venv/`, `__pycache__/`
- `*.zip`, `*.exe`
- `产品需求文档.md`, `UI/`, `说明/` (internal working notes, external style templates, and legacy screenshots)

## Configuration

`settings.json` is created automatically by the application. Common fields:

```json
{
  "theme": "pink",
  "min_duration": 5,
  "day_doc_table_col_widths": [40, 40, 100, 250, 90, 90, 90],
  "day_stats_table_col_widths": [40, 40, 120, 200, 90],
  "day_splitter_sizes": [400, 400]
}
```

| Field                        | Description                                                                    |
| ---------------------------- | ------------------------------------------------------------------------------ |
| `theme`                      | Active theme: `pink`, `mint`, `white`, or `black`                              |
| `min_duration`               | Minimum duration threshold in seconds; shorter application switches are merged |
| `day_doc_table_col_widths`   | Column widths for the document details table                                   |
| `day_stats_table_col_widths` | Column widths for the daily application statistics table                       |
| `day_splitter_sizes`         | Left/right splitter sizes in the day view                                      |

## FAQ

### Startup configuration does not work

Verify that the application is stored in a stable, accessible directory. Reopen the settings window and confirm the startup section again so the current executable path is written and the Windows Task Manager disabled marker is removed. Reconfirm the setting after moving the executable.

### The application keeps running after the main window is closed

Closing the main window hides it to the system tray and keeps the monitoring thread active. Use “Exit” from the tray context menu to terminate the application completely.

### History is missing after restarting

Verify that `usage_data.db` is in the same directory as `WovenDay.exe`. If the application is stored in a protected directory such as `Program Files`, the database may not be writable; place the application in a user directory or another writable location.

### Excel export fails

When running from source, install `openpyxl`:

```powershell
pip install openpyxl
```

The portable build includes this dependency.

### How do I back up or migrate data

Exit the application and copy `usage_data.db` and `settings.json`. Place both files in the same directory as `WovenDay.exe` on the target machine. Alternatively, use “Database copy” under “Export Data”.

### Recorded durations differ from system-level totals

The application polls the foreground window at a 1-second interval, uses a 2-minute idle threshold, and checks Windows audio sessions to determine whether media is playing. Window-title or application changes shorter than a polling interval may be grouped into an adjacent record.

## Known Limitations

- Windows 10/11 only; the implementation depends on Windows APIs and does not provide Linux or macOS builds.
- The application is a local, single-user tool with no account system, cloud synchronization, or remote management.
- The database is not encrypted and relies on operating-system file permissions.
- Runtime data is stored beside the executable by default, which may cause write-permission issues in protected directories.
- No automatic update mechanism is included.
- The repository does not currently include an automated test suite; changes require targeted verification.
- The weekly chart displays the top 10 applications by weekly duration and aggregates the remainder into “Other”.

## Documentation

- [功能说明文档 (Chinese feature specification)](功能说明文档.md)
- [简体中文 README](README.md)

## Contributing

Report defects through GitHub Issues and submit changes through Pull Requests.

When reporting an issue, include:

- Windows version and Python version, if running from source
- Reproduction steps, expected behavior, and actual behavior
- Relevant error messages or logs
- Sanitized data if the problem involves records; remove personal window titles, application names, and paths

When submitting a pull request:

- Keep each commit focused on one problem and avoid unrelated formatting changes.
- Follow the existing module structure and code style.
- Describe the verification process and test data when modifying monitoring, database, or export logic.
- Do not commit `usage_data.db`, `settings.json`, `debug.log`, build artifacts, or personal exports.
- Contributions are licensed under the MIT License.

## License

This project is licensed under the [MIT License](LICENSE).

## Acknowledgements

This project uses the following open-source components:

- [PyQt5](https://www.riverbankcomputing.com/software/pyqt/)
- [matplotlib](https://matplotlib.org/)
- [psutil](https://github.com/giampaolo/psutil)
- [pycaw](https://github.com/AndreMiras/pycaw)
- [pywin32](https://github.com/mhammond/pywin32)
- [openpyxl](https://openpyxl.readthedocs.io/)
- [PyInstaller](https://pyinstaller.org/)
