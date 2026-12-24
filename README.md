# JunkFileAssistant

A read-only disk detective for developers. It finds the old projects and SDK leftovers eating your drive, then shows which folders can be reclaimed. It never deletes anything.

[![Latest release](https://img.shields.io/github/v/release/Yuxiang-Fan/JunkFileAssistant?color=2e7d32&label=release)](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest)
[![CI](https://github.com/Yuxiang-Fan/JunkFileAssistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuxiang-Fan/JunkFileAssistant/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**English** | [简体中文](README.zh-CN.md)

![JunkFileAssistant demo](docs/screenshots/demo.gif)

## Why this exists

Your C: drive is full again. You open WizTree or WinDirStat, see that some folder takes 18 GB, and still have no idea what it is or whether deleting it breaks something.

For developers, the space usually isn't photos or chat history. It's `build/` folders from projects you stopped touching last year, `.venv/` and `node_modules/` copies, conda package caches, and toolchain leftovers like Vitis's `.Xil/` or an old Keil install.

JunkFileAssistant walks your drives, groups files by software installation and project, and labels each subfolder as removable or keep with a reason. It is a list you can check before touching anything — not another cleaner that asks you to trust a progress bar.

## What it finds

- **14 developer toolchains**: Vitis/Xilinx, Keil/MDK, MATLAB, Anaconda/conda, JetBrains, Visual Studio, Quartus/ModelSim, STM32Cube, IAR, TI CCS, SEGGER, ESP-IDF, PlatformIO, Arduino.
- **Project folders** by markers such as `.git`, `.idea`, `CMakeLists.txt`, `package.json`, `pyproject.toml`, `*.uvprojx`, `*.xpr`/`.xsa`, `*.sln`, `*.pro`, `pom.xml`, `build.gradle`, `Cargo.toml`, `go.mod` and `platformio.ini`.
- **Removable subfolders** with a reason: `build/`, `out/`, `target/`, `dist/`, `obj/`, `cmake-build-*`, `node_modules/`, `__pycache__/`, `.venv/`, `.Xil/`, `pkgs/`, `caches/` and similar.
- **Keep subfolders** so you can see the other side of the line: `src/`, `include/`, `docs/`, `tests/`, `.git/`, `workspace/`, `envs/`.

Every group expands into a breakdown like this:

| Subfolder | Size | Verdict | Why |
|---|---:|---|---|
| `D:\Xilinx\.Xil` | 18.4 GB | removable | Vitis temporary directory |
| `D:\Xilinx\Vivado` | 19.2 GB | install | program files, keep |
| `D:\Xilinx\Vitis` | 5.0 GB | install | program files, keep |

The verdict is a hint, not a command. A `build/` folder can be rebuilt, but it may take time, so keep it if you're unsure.

## Download

Grab `JunkFileAssistant-v1.0.0-win64.exe` (11.8 MB, Windows 10/11 x64) from the [latest release](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest). No installer and no Python needed. The app keeps its index in a `data/` folder next to the exe.

The release page also has a `.sha256` file:

```text
f46f8c7082b31915d22e116ac29bb97064183f1053172837ee01127afed118df  JunkFileAssistant-v1.0.0-win64.exe
```

## Run from source

```powershell
git clone https://github.com/Yuxiang-Fan/JunkFileAssistant.git
cd JunkFileAssistant
python main.py
```

Python 3.9+ with tkinter is all you need; there are no third-party runtime dependencies. You can also double-click `run.bat` (windowless) or `run_debug.bat` (keeps a console for tracebacks).

## How to use it

1. Open the Settings tab and tick the drives you want to scan.
2. Go back to Overview and click Start scan. The scan skips `Windows`, `Program Files`, `Program Files (x86)`, `ProgramData`, `$Recycle.Bin`, `System Volume Information`, junctions and the app's own folders.
3. Expand a group to see its subfolders and why each one is marked removable or keep.
4. Use the filter box to search by name or path, or export the whole grouped list to CSV for a script, spreadsheet or AI assistant.
5. Click Regroup to rebuild groups from the existing index without rescanning the disk.

## How it works

1. **Index** — walks the selected drives and stores path, size and timestamps in a local SQLite database (`data/index.db`).
2. **Recognize** — matches paths against toolchain fingerprints and project markers to find software roots and project roots.
3. **Group** — assigns every indexed file to a group and classifies each subfolder as removable, keep, install/program or uncategorized.
4. **Hand off** — you inspect the breakdown and export CSV. The app has no delete code path; the only files it writes are its own index, its settings and a CSV you explicitly export.

## Built-in rules

| Category | Folder names |
|---|---|
| Removable in projects | `build`, `out`, `target`, `dist`, `bin`, `obj`, `Debug`, `Release`, `cmake-build-*`, `node_modules`, `__pycache__`, `.venv`, `venv`, `env`, `.next`, `.nuxt`, `.gradle`, `.vs`, `ipch`, `.cache`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `.tox`, `.eggs`, `htmlcov` |
| Removable in toolchains | `.Xil`, `.metadata`, `caches`, `index`, `logs`, `pkgs`, `.cache`, `.vs`, `ipch`, `temp`, `tmp` |
| Keep | `src`, `source`, `include`, `inc`, `doc`, `docs`, `test`, `tests`, `scripts`, `config`, `configs`, `assets`, `resources`, `data`, `dataset`, `datasets`, `.git`, `.svn`, `.hg`, `.github`, `workspace`, `envs` |

## Why shouldn't I use it?

- **You want one-click cleanup.** JunkFileAssistant never deletes, moves or modifies your files. If you want a cleaner with a delete button, use something else.
- **You're on macOS or Linux.** The app is Windows-only: tkinter UI and Windows path handling.
- **You need to clean browser caches, Windows Update or chat apps.** Those are better handled by Windows Storage Sense or the apps themselves. This tool is about developer projects and SDK leftovers.
- **You need guaranteed accuracy.** Grouping is heuristic. Unusual layouts may land in "uncategorized" or get the wrong label. Check the reason column before deleting anything.

## FAQ

**Does it upload anything?**
No. Scanning, grouping and the index all stay on your machine. The only outbound action is opening a GitHub link from the About tab.

**Where is my data stored?**
`data/index.db` and `data/settings.json`, next to `main.py` (or next to the exe). Set the `JFA_DATA_DIR` environment variable to use another folder. Delete `data/` to reset the app.

**How long does a scan take?**
It depends on file count and disk speed. You can stop a scan at any time; the partial index can still be grouped.

**Is there a command-line mode or duplicate finder?**
Not in v1.0.0. The CSV export is the machine-readable hand-off for now.

## Build the exe yourself

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

The script creates an isolated `.venv-build`, installs PyInstaller from `requirements-dev.txt`, builds `dist\JunkFileAssistant.exe` and prints its SHA256. Pass `-Python C:\Path\To\python.exe` if `python` isn't on your PATH. Use an official python.org build; Anaconda's Python has bundled Tcl/FFI versions that PyInstaller does not package cleanly.

Run the tests with:

```powershell
python -m unittest discover -s tests -v
```

## Contributing

Issues and pull requests are welcome, especially new toolchain fingerprints and folder rules with an anonymized example layout. Please keep the read-only guarantee: no feature that deletes, moves or modifies user files.

## License

[MIT](LICENSE) © 2026 Yuxiang Fan

If this saves your drive, a star helps other developers find it.
