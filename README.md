<div align="center">

# JunkFileAssistant

**项目清理助手 — a read-only disk detective for developers.**

Find out which old projects and dev toolchains are quietly eating your C: drive, and exactly which `build/`, `node_modules/`, `.venv/` or `.Xil/` folders can be reclaimed. **It never deletes a single file.**

[English](#english) · [简体中文](#简体中文)

[![Release](https://img.shields.io/github/v/release/Yuxiang-Fan/JunkFileAssistant?color=2e7d32&label=release)](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078d4.svg)](#)
[![Python](https://img.shields.io/badge/python-3.9%2B%20%7C%20zero%20deps-3776ab.svg)](#)
[![CI](https://github.com/Yuxiang-Fan/JunkFileAssistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuxiang-Fan/JunkFileAssistant/actions/workflows/ci.yml)
[![Read-only](https://img.shields.io/badge/safety-read--only-2e7d32.svg)](#features)

<img src="docs/screenshots/overview.png" alt="JunkFileAssistant overview" width="860">

</div>

---

## English

### Why another disk tool?

WizTree and WinDirStat show you *big folders*. They don't tell you that `D:\Xilinx\.Xil` is a Vitis temporary directory, that `D:\anaconda\pkgs` is a package cache, or that an old STM32 project is sitting on 1.4 GB of `build/` output you will never open again.

JunkFileAssistant scans your drives, groups files into **software installations** and **code projects**, and labels each subfolder as **removable** or **keep** using built-in rules for developer toolchains. It is built for people whose disk is full of IDEs, SDKs, conda envs and half-finished projects.

### Features

- **Read-only by design** — there is no delete button and no delete code path. It only writes its own local index/settings and a CSV file you explicitly export.
- **Recognizes 14 toolchains** — Vitis/Xilinx, Keil/MDK, MATLAB, Anaconda/conda, JetBrains, Visual Studio, Quartus/ModelSim, STM32Cube, IAR, TI CCS, SEGGER, ESP-IDF, PlatformIO, Arduino.
- **Recognizes projects** — `.git`, `.idea`, `CMakeLists.txt`, `package.json`, `pyproject.toml`, `*.uvprojx`, `*.xpr`, `*.sln`, `*.pro`, `pom.xml`, `build.gradle`, `Cargo.toml`, `go.mod`, `platformio.ini` and more.
- **Explains every folder** — `build/`, `out/`, `target/`, `dist/`, `obj/`, `node_modules/`, `__pycache__/`, `.venv/`, `.Xil/`, `pkgs/`, `caches/` are marked *removable* with a reason; `src/`, `include/`, `docs/`, `tests/`, `.git/` are marked *keep*.
- **Zero dependencies** — pure Python standard library + tkinter. A portable Windows `.exe` is available on the Releases page.
- **Private by default** — everything stays local; nothing is uploaded.
- **CSV export** — hand the result to a script, a spreadsheet, or your favourite AI assistant for the actual cleanup.
- **Rebuild groups without rescanning** — if you change your mind, grouping an existing index takes seconds.

### Screenshots

| Group overview | Drill-down into a group |
|---|---|
| ![Overview](docs/screenshots/overview.png) | ![Detail](docs/screenshots/detail.png) |

### Download & run

**Option A — portable exe (recommended for most users)**

1. Go to [Releases](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest).
2. Download `JunkFileAssistant-v1.0.0-win64.exe`.
3. Double-click it. No installation, no Python needed. The index is stored in a `data/` folder next to the exe.

**Option B — from source**

```powershell
git clone https://github.com/Yuxiang-Fan/JunkFileAssistant.git
cd JunkFileAssistant
python main.py
```

Requires Python 3.9+ with tkinter (included in the official Windows installer). No `pip install` needed. You can also double-click `run.bat`.

> Windows 10/11 is the supported platform. The app skips `Windows`, `Program Files`, `Program Files (x86)`, `ProgramData`, `$Recycle.Bin`, `System Volume Information` and reparse points (junctions/symlinks).

### How it works

1. **Index** — walks the selected drives and stores `(path, size, timestamps)` in a local SQLite database (`data/index.db`).
2. **Recognize** — matches paths against toolchain fingerprints and project marker files to find software roots and project roots.
3. **Group** — assigns every indexed file to a software or project group, then classifies each subfolder as *removable*, *keep*, *install/program* or *uncategorized*.
4. **Decide** — you inspect the breakdown, export a CSV, and delete things yourself — or ask an AI assistant to do it carefully with the CSV as evidence.

### Built-in rules

| Category | Examples |
|---|---|
| Removable (project) | `build`, `out`, `target`, `dist`, `bin`, `obj`, `Debug`, `Release`, `cmake-build-*`, `node_modules`, `__pycache__`, `.venv`, `venv`, `env`, `.next`, `.nuxt`, `.gradle`, `.vs`, `ipch`, `.cache`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.eggs`, `htmlcov` |
| Removable (software) | `.Xil`, `.metadata`, `caches`, `index`, `logs`, `pkgs`, `.cache`, `.vs`, `ipch`, `temp`, `tmp` |
| Keep | `src`, `source`, `include`, `inc`, `doc`, `docs`, `test`, `tests`, `scripts`, `config`, `configs`, `assets`, `resources`, `data`, `dataset`, `datasets`, `.git`, `.svn`, `.hg`, `.github`, `workspace`, `envs` |

### FAQ

**Does it delete anything?**
No. v1.0.0 is strictly read-only. It cannot delete, move, or edit your files; the only writes are to its own index database and to a CSV file you explicitly export.

**Why doesn't it clean browser caches, Windows Update, or WeChat files?**
By design. Those are handled better by Windows Storage Sense or the app itself, and deleting them without context is risky. JunkFileAssistant focuses on the part generic cleaners are bad at: developer projects and SDK leftovers.

**A folder was marked "removable" but I still need it.**
The label is a hint, not a command. Nothing happens until you decide. For example, `build/` can be rebuilt, but it may take time — keep it if you are unsure.

**How long does a scan take?**
It depends on file count and disk speed. A drive with ~1–2 million files typically takes a few minutes on an SSD. You can stop a scan at any time; the partial index is still usable.

**Where is my data stored?**
`data/index.db` and `data/settings.json`, next to `main.py` (or next to the exe). You can change the folder with the `JFA_DATA_DIR` environment variable. Delete the `data/` folder to reset the app.

**Is there a CLI?**
Not yet. The CSV export (`导出 CSV`) is designed as the machine-readable hand-off.

### Limitations & roadmap

- Windows only (tkinter UI, NTFS-oriented path handling).
- Grouping is heuristic; unusual layouts may land in *uncategorized*.
- No duplicate-file finder yet (the prototype had one; it is not part of the read-only v1 release).
- Ideas welcome: more toolchain fingerprints, JSON export, CLI mode, duplicate detection.

### Contributing

Issues and pull requests are welcome — especially **new toolchain fingerprints** and **folder rules** with an anonymized example layout. Please keep the read-only guarantee: no feature that deletes, moves, or modifies user files.

```powershell
python -m unittest discover -s tests -v
```

### License

[MIT](LICENSE) © 2026 Yuxiang Fan

If this saves your C: drive (or just looks useful), a ⭐ helps other developers find it.

---

## 简体中文

### 为什么又做了一个磁盘工具？

WizTree、WinDirStat 能告诉你哪个文件夹大，但它们不会告诉你：`D:\Xilinx\.Xil` 是 Vitis 的临时目录，`D:\anaconda\pkgs` 是 conda 包缓存，某个旧 STM32 项目里躺着 1.4 GB 再也不会打开的 `build/`。

JunkFileAssistant 会扫描磁盘、建立本地索引，把文件归到**软件安装目录**和**代码项目**下面，再用内置规则把每个子目录标成**可删**或**保留**。它面向的是 C 盘被 IDE、SDK、conda 环境和半成品项目塞满的开发者/工科学生。

### 功能

- **只读设计** — 没有删除按钮，也没有删除代码路径；只会写入自己的本地索引/设置文件，以及你主动导出的 CSV。
- **识别 14 种开发工具链** — Vitis/Xilinx、Keil/MDK、MATLAB、Anaconda/conda、JetBrains、Visual Studio、Quartus/ModelSim、STM32Cube、IAR、TI CCS、SEGGER、ESP-IDF、PlatformIO、Arduino。
- **识别项目目录** — `.git`、`.idea`、`CMakeLists.txt`、`package.json`、`pyproject.toml`、`*.uvprojx`、`*.xpr`、`*.sln`、`*.pro`、`pom.xml`、`build.gradle`、`Cargo.toml`、`go.mod`、`platformio.ini` 等。
- **每个子目录都有判定理由** — `build/`、`out/`、`target/`、`dist/`、`obj/`、`node_modules/`、`__pycache__/`、`.venv/`、`.Xil/`、`pkgs/`、`caches/` 标为可删；`src/`、`include/`、`docs/`、`tests/`、`.git/` 标为保留。
- **零第三方依赖** — 纯 Python 标准库 + tkinter；Releases 提供免安装 Windows exe。
- **纯本地运行** — 结果只存在本机，不上传任何数据。
- **导出 CSV** — 把清单交给脚本、表格或 AI 助手继续处理。
- **重新分组** — 不重新扫盘，几秒钟就能基于已有索引重建分组。

### 截图

| 分组总览 | 展开查看子目录 |
|---|---|
| ![总览](docs/screenshots/overview.png) | ![详情](docs/screenshots/detail.png) |

### 下载与运行

**方式一：免安装 exe（推荐）**

1. 打开 [Releases](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest)；
2. 下载 `JunkFileAssistant-v1.0.0-win64.exe`；
3. 双击运行。不需要安装 Python，索引保存在 exe 同目录的 `data/` 下。

**方式二：源码运行**

```powershell
git clone https://github.com/Yuxiang-Fan/JunkFileAssistant.git
cd JunkFileAssistant
python main.py
```

需要 Python 3.9+（官方 Windows 安装包自带 tkinter），无需 `pip install`；也可以直接双击 `run.bat`。

> 仅支持 Windows 10/11。扫描会自动跳过 `Windows`、`Program Files`、`Program Files (x86)`、`ProgramData`、`$Recycle.Bin`、`System Volume Information` 以及 junction/符号链接。

### 工作流程

1. **建索引** — 遍历勾选的盘符，把 `(路径, 大小, 时间)` 存进本地 SQLite（`data/index.db`）。
2. **识别** — 用工具链指纹和项目特征文件找出软件根目录与项目根目录。
3. **分组** — 把每个文件归到对应软件/项目，再把子目录判定为可删、保留、安装/程序或未分类。
4. **做决定** — 你查看明细、导出 CSV，然后自己决定怎么清理，或者让 AI 助手根据 CSV 逐项核对。

### 内置规则

| 类别 | 示例 |
|---|---|
| 项目可删 | `build`、`out`、`target`、`dist`、`bin`、`obj`、`Debug`、`Release`、`cmake-build-*`、`node_modules`、`__pycache__`、`.venv`、`venv`、`env`、`.next`、`.nuxt`、`.gradle`、`.vs`、`ipch`、`.cache`、`.pytest_cache`、`.mypy_cache`、`.ruff_cache`、`.tox`、`.eggs`、`htmlcov` |
| 软件可删 | `.Xil`、`.metadata`、`caches`、`index`、`logs`、`pkgs`、`.cache`、`.vs`、`ipch`、`temp`、`tmp` |
| 保留 | `src`、`source`、`include`、`inc`、`doc`、`docs`、`test`、`tests`、`scripts`、`config`、`configs`、`assets`、`resources`、`data`、`dataset`、`datasets`、`.git`、`.svn`、`.hg`、`.github`、`workspace`、`envs` |

### 常见问题

**它会删除文件吗？**
不会。v1.0.0 是严格只读的：不能删除、移动或修改你的文件，只会写入自己的索引库和你主动导出的 CSV。

**为什么不清理浏览器缓存、Windows 更新或微信文件？**
这是有意为之。这些内容交给 Windows 存储感知或应用自带清理更合适，盲目删除风险也更高。JunkFileAssistant 专注通用清理工具做不好的部分：开发项目和 SDK 残留。

**某个目录被标成“可删”，但我还要用怎么办？**
标签只是提示，不会自动执行。比如 `build/` 可以重新生成，但可能要花时间——拿不准就留着。

**扫描要多久？**
取决于文件数量和磁盘速度。SSD 上 100–200 万个文件通常几分钟。扫描可以随时停止，已索引的部分仍可用于分组。

**数据存在哪里？**
`data/index.db` 和 `data/settings.json`，在 `main.py`（或 exe）旁边。可以用环境变量 `JFA_DATA_DIR` 改位置；删掉 `data/` 即可重置。

**有命令行模式吗？**
暂时没有。界面上的“导出 CSV”就是给脚本/自动化预留的接口。

### 已知限制与路线图

- 仅支持 Windows（tkinter 界面，路径处理按 NTFS 习惯）。
- 分组是启发式的，特殊目录结构可能落在“未分类”。
- 暂时没有重复文件查找（旧原型有，但没放进只读的 v1 发布）。
- 欢迎提想法：更多工具链指纹、JSON 导出、命令行模式、重复文件检测。

### 参与贡献

欢迎提 Issue 和 PR，尤其是**新的工具链指纹**和**目录规则**（附一份脱敏的目录结构最好）。请守住只读承诺：不要加入删除、移动或修改用户文件的功能。

```powershell
python -m unittest discover -s tests -v
```

### 许可证

[MIT](LICENSE) © 2026 Yuxiang Fan

如果它帮你救回了 C 盘（或者只是觉得有点用），点个 ⭐ 能让更多开发者看到它。
