# Changelog

## Unreleased

- Docs: English-first `README.md`, full Chinese translation in `README.zh-CN.md`, and an animated demo GIF.
- Add `scripts/build_exe.ps1` to build the portable exe in an isolated virtual environment.

## v1.0.0 — 2026-12-24

First public release.

- Read-only scan of selected drives into a local SQLite index (system directories and junctions are skipped).
- Recognizes 14 developer toolchains (Vitis/Xilinx, Keil/MDK, MATLAB, Anaconda/conda, JetBrains, Visual Studio, Quartus/ModelSim, STM32Cube, IAR, TI CCS, SEGGER, ESP-IDF, PlatformIO, Arduino) and common project markers.
- Groups files by software install / project and splits each group into removable (build outputs, caches, dependencies) and keep (source, docs, VCS) subfolders.
- "重新分组" rebuilds groups from an existing index without rescanning.
- Filter box, CSV export, open folder / copy path.
- Portable Windows exe built with PyInstaller; zero runtime dependencies.
- Unit tests for scanner, analyzer, grouping and database layers; CI on Windows.
