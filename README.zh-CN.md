# JunkFileAssistant

只读的开发者磁盘侦探。它找出是哪个旧项目和 SDK 在偷偷占你的硬盘，并标出哪些目录可以回收。整个程序不会删除任何文件。

[![Latest release](https://img.shields.io/github/v/release/Yuxiang-Fan/JunkFileAssistant?color=2e7d32&label=release)](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest)
[![CI](https://github.com/Yuxiang-Fan/JunkFileAssistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Yuxiang-Fan/JunkFileAssistant/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[English](README.md) | **简体中文**

![JunkFileAssistant 演示](docs/screenshots/demo.gif)

## 为什么写这个

C 盘又红了。打开 WizTree 或 WinDirStat，能看到某个目录占了 18 GB，但看不出它是什么，更不敢删。

对写代码的人来说，占地方的通常不是照片和聊天记录，而是去年就没再碰的项目里的 `build/`、到处复制出来的 `.venv/` 和 `node_modules/`、conda 的包缓存，以及 Vitis 的 `.Xil/`、旧版 Keil 这类工具链残留。

JunkFileAssistant 会遍历硬盘、建立本地索引，把文件归到软件安装目录和项目下面，再给每个子目录标出“可删”还是“保留”，并写明理由。它给你的是一份动手前可以先核对的清单，不是一个让你盯着进度条然后盲信的清理器。

## 能找出什么

- **14 种开发工具链**：Vitis/Xilinx、Keil/MDK、MATLAB、Anaconda/conda、JetBrains、Visual Studio、Quartus/ModelSim、STM32Cube、IAR、TI CCS、SEGGER、ESP-IDF、PlatformIO、Arduino。
- **项目目录**：靠 `.git`、`.idea`、`CMakeLists.txt`、`package.json`、`pyproject.toml`、`*.uvprojx`、`*.xpr`/`.xsa`、`*.sln`、`*.pro`、`pom.xml`、`build.gradle`、`Cargo.toml`、`go.mod`、`platformio.ini` 等特征文件识别。
- **可删子目录**：`build/`、`out/`、`target/`、`dist/`、`obj/`、`cmake-build-*`、`node_modules/`、`__pycache__/`、`.venv/`、`.Xil/`、`pkgs/`、`caches/` 等，每条都带理由。
- **保留子目录**：`src/`、`include/`、`docs/`、`tests/`、`.git/`、`workspace/`、`envs/`，让你看到边界另一边是什么。

展开任意一组，能看到这样的明细：

| 子目录 | 大小 | 判定 | 理由 |
|---|---:|---|---|
| `D:\Xilinx\.Xil` | 18.4 GB | 可删 | Vitis 临时目录 |
| `D:\Xilinx\Vivado` | 19.2 GB | 安装/程序 | 程序目录，建议保留 |
| `D:\Xilinx\Vitis` | 5.0 GB | 安装/程序 | 程序目录，建议保留 |

判定只是提示，不是命令。`build/` 可以重新生成，但可能要花时间，拿不准就留着。

## 下载

到 [最新 Release](https://github.com/Yuxiang-Fan/JunkFileAssistant/releases/latest) 下载 `JunkFileAssistant-v1.0.0-win64.exe`（11.8 MB，Windows 10/11 x64）。免安装，不需要 Python；索引保存在 exe 同目录的 `data/` 下。

Release 页面还提供 `.sha256` 校验文件：

```text
f46f8c7082b31915d22e116ac29bb97064183f1053172837ee01127afed118df  JunkFileAssistant-v1.0.0-win64.exe
```

## 从源码运行

```powershell
git clone https://github.com/Yuxiang-Fan/JunkFileAssistant.git
cd JunkFileAssistant
python main.py
```

需要 Python 3.9+ 和 tkinter，没有第三方运行依赖。也可以双击 `run.bat` 无窗口启动，或双击 `run_debug.bat` 保留控制台看报错。

## 怎么用

1. 在“设置”页勾选要扫描的盘符。
2. 回到“总览”点“开始扫描”。扫描会跳过 `Windows`、`Program Files`、`Program Files (x86)`、`ProgramData`、`$Recycle.Bin`、`System Volume Information`、junction 以及程序自己的目录。
3. 展开分组，查看各子目录被判成可删还是保留，以及原因。
4. 用筛选框按名称或路径搜索，或者把整份分组清单导出成 CSV，交给脚本、表格或 AI 助手继续核对。
5. 点“重新分组”可以不重新扫盘，直接用现有索引重建分组。

## 工作流程

1. **建索引**：遍历勾选的盘符，把路径、大小和时间戳写进本地 SQLite（`data/index.db`）。
2. **识别**：用工具链指纹和项目特征文件找出软件根目录与项目根目录。
3. **分组**：把每个索引到的文件归入对应分组，再把子目录判成可删、保留、安装/程序或未分类。
4. **交给你决定**：你查看明细并导出 CSV。程序里没有删除代码路径，只会写入自己的索引、设置和你主动导出的 CSV。

## 内置规则

| 类别 | 目录名 |
|---|---|
| 项目可删 | `build`、`out`、`target`、`dist`、`bin`、`obj`、`Debug`、`Release`、`cmake-build-*`、`node_modules`、`__pycache__`、`.venv`、`venv`、`env`、`.next`、`.nuxt`、`.gradle`、`.vs`、`ipch`、`.cache`、`.pytest_cache`、`.mypy_cache`、`.ruff_cache`、`.tox`、`.eggs`、`htmlcov` |
| 工具链可删 | `.Xil`、`.metadata`、`caches`、`index`、`logs`、`pkgs`、`.cache`、`.vs`、`ipch`、`temp`、`tmp` |
| 保留 | `src`、`source`、`include`、`inc`、`doc`、`docs`、`test`、`tests`、`scripts`、`config`、`configs`、`assets`、`resources`、`data`、`dataset`、`datasets`、`.git`、`.svn`、`.hg`、`.github`、`workspace`、`envs` |

## 什么情况下别用它

- **想要一键清理**：JunkFileAssistant 不删除、不移动、也不修改任何文件。想找一个带删除按钮的清理工具，这个项目不合适。
- **用 macOS 或 Linux**：程序只支持 Windows，界面基于 tkinter，路径处理也按 Windows 习惯写。
- **想清浏览器缓存、Windows 更新或聊天软件**：这些交给 Windows 存储感知或应用自带功能更合适。这个工具只关注开发项目和 SDK 残留。
- **需要百分之百准确**：分组靠启发式规则，少见的目录结构可能落进“未分类”或被标错。删之前先看一眼理由列。

## 常见问题

**会上传数据吗？**
不会。扫描、分组和索引都在本机完成，唯一对外动作是从“关于”页打开 GitHub 链接。

**数据存在哪里？**
`data/index.db` 和 `data/settings.json`，位于 `main.py`（或 exe）旁边。可以用环境变量 `JFA_DATA_DIR` 换目录；删掉 `data/` 就重置了。

**扫描要多久？**
取决于文件数量和磁盘速度。扫描可以随时停止，已经索引的部分仍然可以分组。

**有命令行模式或重复文件查找吗？**
v1.0.0 没有。目前给脚本和自动化预留的接口是“导出 CSV”。

## 自己构建 exe

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

脚本会创建独立的 `.venv-build`，从 `requirements-dev.txt` 安装 PyInstaller，生成 `dist\JunkFileAssistant.exe` 并打印 SHA256。`python` 不在 PATH 里时用 `-Python C:\Path\To\python.exe` 指定解释器。建议用 python.org 的官方安装包；Anaconda 的 Python 带有 PyInstaller 打包不干净的 Tcl/FFI 版本。

跑单元测试：

```powershell
python -m unittest discover -s tests -v
```

## 参与贡献

欢迎提 Issue 和 PR，尤其是新的工具链指纹和目录规则，最好附一份脱敏的目录结构。请守住只读承诺：不要加入删除、移动或修改用户文件的功能。

## 许可证

[MIT](LICENSE) © 2026 Yuxiang Fan

如果它帮你腾出了空间，点个 Star 能让更多开发者看到它。
