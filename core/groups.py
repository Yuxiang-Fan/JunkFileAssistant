import os
import re
import time

SOFTWARE_RULES = [
    ("Vitis/Xilinx", re.compile(r"\\(xilinx|vivado|vitis)[^\\]*(\\|$)")),
    ("Keil/MDK", re.compile(r"\\(keil[^\\]*|mdk-arm[^\\]*)(\\|$)")),
    ("MATLAB", re.compile(r"\\matlab[^\\]*(\\|$)")),
    ("Anaconda/conda", re.compile(r"\\(anaconda|miniconda)[^\\]*(\\|$)")),
    ("JetBrains", re.compile(r"\\jetbrains[^\\]*(\\|$)")),
    ("Visual Studio", re.compile(r"\\microsoft visual studio[^\\]*(\\|$)")),
    ("Quartus/ModelSim", re.compile(r"\\(quartus|intelfpga|modelsim|questa)[^\\]*(\\|$)")),
    ("STM32Cube", re.compile(r"\\(stm32cube|stm32cubemx|stm32cubeide)[^\\]*(\\|$)")),
    ("IAR", re.compile(r"\\iar[^\\]*(\\|$)")),
    ("TI CCS", re.compile(r"\\(ccstudio|ti\\ccs)[^\\]*(\\|$)")),
    ("SEGGER", re.compile(r"\\segger[^\\]*(\\|$)")),
    ("ESP-IDF", re.compile(r"\\(esp-idf|espressif)[^\\]*(\\|$)")),
    ("PlatformIO", re.compile(r"\\\.platformio[^\\]*(\\|$)")),
    ("Arduino", re.compile(r"\\arduino[^\\]*(\\|$)")),
]

SOFTWARE_HINTS = (
    "\\xilinx", "\\vivado", "\\vitis", "\\keil", "\\mdk-arm",
    "\\matlab", "\\anaconda", "\\miniconda", "\\jetbrains",
    "\\microsoft visual studio", "\\quartus", "\\intelfpga", "\\modelsim",
    "\\questa", "\\stm32cube", "\\iar", "\\ccstudio", "\\segger",
    "\\esp-idf", "\\espressif", "\\.platformio", "\\arduino",
)

PROJECT_EXACT = {
    ".gitignore", "cmakelists.txt", "package.json", "pyproject.toml", "makefile",
    "pom.xml", "build.gradle", "cargo.toml", "go.mod", "platformio.ini",
    "requirements.txt", "setup.py", "composer.json", "gemfile",
}
PROJECT_SUFFIXES = (
    ".uvprojx", ".uvproj", ".xpr", ".xsa", ".sln", ".pro", ".ioc", ".ewp",
    ".cproject", ".csproj", ".vcxproj", ".pbxproj", ".iml",
)

REMOVABLE = {
    "build": "构建产物", "out": "构建产物", "target": "构建产物", "dist": "打包产物",
    "bin": "编译输出", "obj": "编译输出", "debug": "编译输出", "release": "编译输出",
    "node_modules": "依赖目录", "__pycache__": "Python 缓存", ".pytest_cache": "测试缓存",
    ".mypy_cache": "类型检查缓存", ".ruff_cache": "检查缓存", ".venv": "虚拟环境",
    "venv": "虚拟环境", "env": "虚拟环境", ".next": "构建产物", ".nuxt": "构建产物",
    ".gradle": "构建缓存", ".xil": "Vitis 临时目录", ".metadata": "Vitis 工作区元数据",
    ".vs": "VS 缓存", "ipch": "VS 预编译头", ".cache": "缓存", ".parcel-cache": "缓存",
    ".tox": "测试环境", ".eggs": "打包缓存", "htmlcov": "覆盖率报告",
    "caches": "IDE 缓存", "index": "IDE 索引", "pkgs": "conda 包缓存",
}

SOFTWARE_REMOVABLE = {
    ".xil": "Vitis 临时目录", ".metadata": "Vitis 工作区元数据",
    "caches": "IDE 缓存", "index": "IDE 索引", "logs": "日志",
    "pkgs": "conda 包缓存", ".cache": "缓存", ".vs": "VS 缓存",
    "ipch": "VS 预编译头", "temp": "临时目录", "tmp": "临时目录",
}

KEEP = {
    "src": "工程源码", "source": "工程源码", "include": "头文件", "inc": "头文件",
    "doc": "文档", "docs": "文档", "test": "测试", "tests": "测试",
    "scripts": "脚本", "config": "配置", "configs": "配置", "assets": "资源",
    "resources": "资源", "data": "数据", "dataset": "数据集", "datasets": "数据集",
    ".git": "版本库", ".svn": "版本库", ".hg": "版本库", ".github": "版本库",
    "workspace": "工作区（含工程源码）", "envs": "conda 环境",
}

BUILD_DIR_NAMES = {"build", "out", "target", "dist", "obj", "bin", "debug", "release"}

MAX_GROUPS = 1000


def _software_for(low):
    if not any(h in low for h in SOFTWARE_HINTS):
        return None
    for name, rx in SOFTWARE_RULES:
        m = rx.search(low)
        if m:
            comp = m.group(1)
            root = low[:m.start()] if comp.startswith(".") else low[:m.end() - 1]
            root = root.rstrip("\\")
            if len(root) < 2:
                continue
            depth = root.count("\\")
            if depth > 2:
                if not (depth == 3 and comp.lower().startswith(("anaconda", "miniconda"))):
                    continue
            return name, root
    return None


def _protected_roots():
    home = os.path.expanduser("~").lower().rstrip("\\")
    out = {home}
    for sub in ("desktop", "documents", "downloads", "pictures", "videos", "music", "onedrive"):
        out.add(os.path.join(home, sub).lower())
    return out


def _valid_project_root(root_orig, protected, app_dir):
    low = root_orig.lower().rstrip("\\")
    if len(low) <= 2:
        return False
    if low in protected:
        return False
    if low.startswith(app_dir):
        return False
    if "\\node_modules\\" in low or low.endswith("\\node_modules"):
        return False
    if "\\site-packages\\" in low or "\\appdata\\" in low:
        return False
    if "\\$recycle.bin" in low:
        return False
    base = os.path.basename(low)
    if base in BUILD_DIR_NAMES or base.startswith("cmake-build-"):
        return False
    if base in {"mdk-arm", "mdk", "keil", "rte", "debugconfig"}:
        return False
    return True


def _classify(dir_orig, dir_low, root_low, mode, cache):
    key = (root_low, dir_low)
    hit = cache.get(key)
    if hit is not None:
        return hit
    if dir_low == root_low or not dir_low.startswith(root_low + "\\"):
        res = (dir_orig, "neutral", "未分类")
        cache[key] = res
        return res
    if "\\.git\\" in dir_low + "\\" or dir_low.endswith("\\.git"):
        res = (dir_orig, "keep", "版本库")
        cache[key] = res
        return res
    parent_orig = os.path.dirname(dir_orig)
    parent_low = dir_low.rsplit("\\", 1)[0]
    p_item, p_role, p_reason = _classify(parent_orig, parent_low, root_low, mode, cache)
    name = os.path.basename(dir_orig)
    low_name = name.lower()
    if mode == "software":
        reason = SOFTWARE_REMOVABLE.get(low_name)
    else:
        reason = REMOVABLE.get(low_name)
        if not reason and low_name.startswith("cmake-build-"):
            reason = "CMake 构建"
    if reason:
        res = (dir_orig, "removable", reason)
    elif p_role == "removable":
        res = (p_item, "removable", p_reason)
    elif p_role == "keep":
        res = (p_item, "keep", p_reason)
    elif low_name in KEEP:
        res = (dir_orig, "keep", KEEP[low_name])
    else:
        res = (dir_orig, "neutral", "未分类")
    cache[key] = res
    return res


def rebuild_groups(db, on_progress=None, cancel=None):
    t0 = time.time()
    protected = _protected_roots()
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).lower()

    software = {}
    raw_projects = {}
    done = 0
    for path, name, size, mtime, atime in db.iter_files_basic():
        if cancel is not None and cancel.is_set():
            return {"cancelled": True, "groups": 0, "other": 0, "other_files": 0, "elapsed": time.time() - t0}
        low = path.lower()
        sw = _software_for(low)
        if sw:
            sw_name, root_low = sw
            if root_low not in software:
                software[root_low] = (sw_name, path[:len(root_low)])
        else:
            nm = name.lower()
            if nm in PROJECT_EXACT or nm.endswith(PROJECT_SUFFIXES):
                root_orig = os.path.dirname(path)
                if _valid_project_root(root_orig, protected, app_dir):
                    raw_projects.setdefault(root_orig.lower(), root_orig)
            if "\\.git\\" in low:
                root_orig = path[:low.find("\\.git\\")]
                if _valid_project_root(root_orig, protected, app_dir):
                    raw_projects.setdefault(root_orig.lower(), root_orig)
            elif "\\.idea\\" in low:
                root_orig = path[:low.find("\\.idea\\")]
                if _valid_project_root(root_orig, protected, app_dir):
                    raw_projects.setdefault(root_orig.lower(), root_orig)
        done += 1
        if on_progress is not None and done % 20000 == 0:
            on_progress("正在识别软件/项目…", done)

    kept_roots = {}
    for r in sorted(software.keys(), key=len):
        if any(r != k and r.startswith(k + "\\") for k in kept_roots):
            continue
        kept_roots[r] = software[r]
    software = kept_roots

    projects = {}
    for rl, ro in raw_projects.items():
        if any(rl == s or rl.startswith(s + "\\") for s in software):
            continue
        projects[rl] = ro

    if on_progress is not None:
        on_progress(f"识别完成：{len(software)} 个软件、{len(projects)} 个项目，正在汇总…", done)

    sw_items = sorted(software.items(), key=lambda kv: -len(kv[0]))
    groups = {}
    cache = {}
    other = 0
    other_files = 0
    done = 0
    for path, name, size, mtime, atime in db.iter_files_basic():
        if cancel is not None and cancel.is_set():
            return {"cancelled": True, "groups": 0, "other": 0, "other_files": 0, "elapsed": time.time() - t0}
        low = path.lower()
        gkey = None
        if any(h in low for h in SOFTWARE_HINTS):
            for root_low, _ in sw_items:
                if low.startswith(root_low + "\\"):
                    gkey = ("software", root_low)
                    break
        if gkey is None:
            d = os.path.dirname(path)
            dlow = d.lower()
            while True:
                if dlow in projects:
                    gkey = ("project", dlow)
                    break
                nd = os.path.dirname(d)
                if nd == d:
                    break
                d, dlow = nd, nd.lower()
        if gkey is None:
            other += size
            other_files += 1
            done += 1
            continue

        kind, root_low = gkey
        if kind == "software":
            gname, groot = software[root_low]
        else:
            groot = projects[root_low]
            gname = os.path.basename(groot)

        g = groups.get(gkey)
        if g is None:
            g = {
                "kind": "软件" if kind == "software" else "项目",
                "name": gname, "root": groot, "size": 0, "files": 0, "last": 0.0,
                "items": {},
            }
            groups[gkey] = g
        g["size"] += size
        g["files"] += 1
        act = mtime if mtime > atime else atime
        if act > g["last"]:
            g["last"] = act

        dir_orig = os.path.dirname(path)
        item_path, role, reason = _classify(dir_orig, dir_orig.lower(), root_low, kind, cache)
        if role == "neutral":
            rel = dir_orig[len(g["root"]):].lstrip("\\")
            if rel:
                item_path = os.path.join(g["root"], rel.split("\\", 1)[0])
            else:
                item_path = g["root"]
        it = g["items"].get(item_path.lower())
        if it is None:
            it = {"path": item_path, "role": role, "reason": reason, "size": 0, "files": 0}
            g["items"][item_path.lower()] = it
        it["size"] += size
        it["files"] += 1
        done += 1
        if on_progress is not None and done % 20000 == 0:
            on_progress("正在汇总分组…", done)

    glist = []
    for g in groups.values():
        if g["kind"] == "软件":
            for it in g["items"].values():
                if it["role"] == "neutral":
                    it["role"] = "install"
                    it["reason"] = "安装/程序目录（建议保留）"
        g["removable"] = sum(it["size"] for it in g["items"].values() if it["role"] == "removable")
        glist.append(g)
    glist.sort(key=lambda x: (-x["removable"], -x["size"]))
    if len(glist) > MAX_GROUPS:
        glist = glist[:MAX_GROUPS]

    db.clear_groups()
    ts = time.time()
    python_env = os.path.dirname(sys_executable()).lower()
    for g in glist:
        note = "软件指纹识别" if g["kind"] == "软件" else "项目目录"
        if g["root"].lower() == python_env:
            note += "（含本工具运行环境，请勿整组删除）"
        gid = db.add_group(
            g["kind"], g["name"], g["root"], g["size"], g["files"],
            g["last"], note, g["removable"], ts,
        )
        items = sorted(g["items"].values(), key=lambda x: -x["size"])
        db.add_group_items(
            gid,
            [(it["path"], it["role"], it["reason"], it["size"], it["files"])
             for it in items if it["size"] > 0],
        )
    db.set_meta("groups_scan_ts", ts)
    db.set_meta("groups_other_size", other)
    db.set_meta("groups_other_files", other_files)
    return {
        "cancelled": False,
        "groups": len(glist),
        "software": len(software),
        "projects": len(projects),
        "other": other,
        "other_files": other_files,
        "elapsed": time.time() - t0,
    }


def sys_executable():
    import sys
    return sys.executable
