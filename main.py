import csv
import ctypes
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from tkinter import filedialog, messagebox, ttk

APP_DIR = os.path.dirname(os.path.abspath(__file__))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from core import groups as groups_mod
from core import settings as settings_mod
from core.analyzer import fmt_size, fmt_time
from core.db import DB
from core.scanner import ScanOptions, iter_files

APP_VERSION = "1.0.0"
GITHUB_URL = "https://github.com/Yuxiang-Fan/JunkFileAssistant"
ICON_PATH = os.path.join(settings_mod.RESOURCE_DIR, "app.ico")
DB_PATH = os.path.join(settings_mod.DATA_DIR, "index.db")

ROLE_LABELS = {
    "removable": "可删",
    "keep": "保留",
    "install": "安装/程序",
    "neutral": "未分类",
}

TAG_COLORS = {
    "removable": "#ffe9cc",
    "keep": "#e8f4e8",
    "install": "#eeeeee",
    "neutral": "",
}


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"项目清理助手 · JunkFileAssistant v{APP_VERSION}")
        w, h = 1360, 860
        x = max(0, (self.winfo_screenwidth() - w) // 2)
        y = max(0, (self.winfo_screenheight() - h) // 2 - 20)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(1000, 640)
        if os.path.isfile(ICON_PATH):
            try:
                self.iconbitmap(ICON_PATH)
            except Exception:
                pass

        base = tkfont.nametofont("TkDefaultFont")
        base.configure(family="Microsoft YaHei UI", size=10)
        tkfont.nametofont("TkTextFont").configure(family="Microsoft YaHei UI", size=10)
        tkfont.nametofont("TkHeadingFont").configure(family="Microsoft YaHei UI", size=10)

        self.settings = settings_mod.load_settings()
        self.db = DB(DB_PATH)
        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.scanning = False
        self.group_rows = {}
        self.item_rows = {}
        self._all_groups = []
        self._filter_var = tk.StringVar()

        style = ttk.Style(self)
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=26)
        style.configure("Treeview.Heading", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Big.TButton", padding=(10, 4))

        self._build_ui()
        self.after(120, self._poll)
        self._update_stats()
        self.refresh_groups()
        if self.db.count() == 0:
            self.status_var.set("索引为空：请点击“开始扫描”建立索引（首次全盘扫描可能几分钟）。")
        elif not self._all_groups:
            self.status_var.set("索引里已有文件但尚未分组：点击“重新分组”即可（无需重新扫描）。")

    # ---------------- UI ----------------

    def _build_ui(self):
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self.tab_overview = ttk.Frame(self.notebook)
        self.tab_settings = ttk.Frame(self.notebook)
        self.tab_about = ttk.Frame(self.notebook)
        self.notebook.add(self.tab_overview, text="  总览  ")
        self.notebook.add(self.tab_settings, text="  设置  ")
        self.notebook.add(self.tab_about, text="  关于  ")
        self._build_overview_tab()
        self._build_settings_tab()
        self._build_about_tab()
        self._build_statusbar()

    def _build_overview_tab(self):
        top = ttk.Frame(self.tab_overview)
        top.pack(fill="x", padx=8, pady=8)
        ttk.Label(
            top, text="只读模式 · 不删除任何文件",
            foreground="#2e7d32",
        ).pack(side="right", padx=4)
        self.scan_btn = ttk.Button(top, text="开始扫描", style="Big.TButton", command=self.start_scan)
        self.scan_btn.pack(side="left", padx=2)
        self.stop_btn = ttk.Button(top, text="停止", state="disabled", command=self.stop_scan)
        self.stop_btn.pack(side="left", padx=2)
        self.regroup_btn = ttk.Button(top, text="重新分组", command=self.regroup)
        self.regroup_btn.pack(side="left", padx=2)
        ttk.Button(top, text="刷新视图", command=self.refresh_groups).pack(side="left", padx=6)
        ttk.Label(top, text="筛选：").pack(side="left", padx=(8, 2))
        entry = ttk.Entry(top, textvariable=self._filter_var, width=12)
        entry.pack(side="left")
        entry.bind("<KeyRelease>", lambda e: self.refresh_groups())
        ttk.Button(top, text="导出 CSV", command=self.export_csv).pack(side="left", padx=8)

        frame = ttk.Frame(self.tab_overview)
        frame.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        self.tree = ttk.Treeview(
            frame,
            columns=("kind", "size", "removable", "activity", "note"),
            show="tree headings", selectmode="browse",
        )
        self.tree.heading("#0", text="软件 / 项目 / 子目录")
        self.tree.column("#0", width=380, stretch=False)
        for col, head, width, anchor in (
            ("kind", "类型", 96, "w"),
            ("size", "总占用", 108, "e"),
            ("removable", "可回收", 108, "e"),
            ("activity", "最近活动", 180, "w"),
            ("note", "说明", 290, "w"),
        ):
            self.tree.heading(col, text=head)
            self.tree.column(col, width=width, anchor=anchor, stretch=(col == "note"))
        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        for tag, color in TAG_COLORS.items():
            self.tree.tag_configure(tag, background=color)
        self.tree.bind("<<TreeviewOpen>>", self._on_tree_open)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda e: self.open_folder())

        detail_box = ttk.LabelFrame(self.tab_overview, text="详情")
        detail_box.pack(fill="x", padx=8, pady=(0, 4))
        self.detail = tk.Text(detail_box, height=7, wrap="word", state="disabled", relief="flat")
        dvsb = ttk.Scrollbar(detail_box, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=dvsb.set)
        self.detail.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        dvsb.pack(side="left", fill="y", pady=6)
        self._set_detail(
            "使用提示：\n"
            "1. 在“设置”页勾选要扫描的盘符，回到本页点击“开始扫描”。\n"
            "2. 展开任意“软件”或“项目”分组，查看子目录的判定（可删 / 保留 / 安装/程序）。\n"
            "3. 双击分组可在资源管理器中打开；“导出分组清单 CSV”可把结果交给脚本或 AI 继续分析。\n"
            "本工具全程只读，不会删除或修改任何文件。"
        )

        bar = ttk.Frame(self.tab_overview)
        bar.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(bar, text="打开所在文件夹", command=self.open_folder).pack(side="left", padx=2)
        ttk.Button(bar, text="复制路径", command=self.copy_path).pack(side="left", padx=2)
        ttk.Label(
            bar,
            text="说明：可回收 = 命中了默认可删规则（build/node_modules/__pycache__ 等）的子目录合计",
            foreground="#666666",
        ).pack(side="left", padx=12)

    def _build_about_tab(self):
        box = ttk.Frame(self.tab_about)
        box.pack(fill="both", expand=True, padx=24, pady=20)
        ttk.Label(
            box,
            text="JunkFileAssistant · 项目清理助手",
            font=("Microsoft YaHei UI", 16, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            box,
            text=f"版本 {APP_VERSION}  ·  MIT License  ·  纯本地运行",
            foreground="#666666",
        ).pack(anchor="w", pady=(2, 14))

        ttk.Label(
            box,
            text="它做什么",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            box,
            justify="left",
            text=(
                "扫描磁盘并建立本地索引，自动识别常见开发工具（Vitis、Keil、MATLAB、Anaconda、JetBrains、Visual Studio、\n"
                "Quartus、STM32Cube、IAR、CCS、SEGGER、ESP-IDF、PlatformIO、Arduino 等）和代码项目目录，\n"
                "再按子目录标出哪些是构建产物、依赖或缓存（可删），哪些是源码、文档、版本库（保留）。"
            ),
        ).pack(anchor="w", pady=(4, 14))

        ttk.Label(
            box,
            text="只读承诺",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            box,
            justify="left",
            text=(
                "本程序不包含删除、移动或修改文件的代码路径。所有结果只保存在本机 SQLite 索引里，\n"
                "不会上传到任何服务器；是否清理、怎么清理，由你导出 CSV 后自行决定。"
            ),
            foreground="#2e7d32",
        ).pack(anchor="w", pady=(4, 14))

        ttk.Label(
            box,
            text="项目主页",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).pack(anchor="w")
        link = ttk.Label(box, text=GITHUB_URL, foreground="#1565c0", cursor="hand2")
        link.pack(anchor="w", pady=(4, 0))
        link.bind("<Button-1>", lambda e: webbrowser.open(GITHUB_URL))

        ttk.Label(
            box,
            text=f"本地数据目录：{settings_mod.DATA_DIR}",
            foreground="#888888",
        ).pack(anchor="w", pady=(24, 0))

    def _build_settings_tab(self):
        wrap = ttk.Frame(self.tab_settings)
        wrap.pack(fill="both", expand=True, padx=8, pady=8)

        drives_box = ttk.LabelFrame(wrap, text="扫描范围（全盘扫描，默认勾选所有存在的盘符）")
        drives_box.pack(fill="x", pady=(0, 6))
        self.drive_vars = {}
        row = ttk.Frame(drives_box)
        row.pack(fill="x", padx=6, pady=6)
        current = set(self.settings.get("scan_drives", []))
        for letter in "CDEFGH":
            if not os.path.isdir(f"{letter}:\\"):
                continue
            var = tk.BooleanVar(value=letter in current)
            self.drive_vars[letter] = var
            ttk.Checkbutton(
                row, text=f"{letter}:", variable=var,
                command=self._save_settings,
            ).pack(side="left", padx=8)
        ttk.Label(
            drives_box,
            text="扫描会跳过 Windows、Program Files、ProgramData、$Recycle.Bin、系统卷信息、本程序目录与数据目录",
            foreground="#666666",
        ).pack(anchor="w", padx=8, pady=(0, 6))

        excl_box = ttk.LabelFrame(wrap, text="额外排除目录（不扫描、不参与分组）")
        excl_box.pack(fill="x", pady=(0, 6))
        self.excl_list = tk.Listbox(excl_box, height=4, selectmode="extended")
        self.excl_list.pack(fill="x", padx=6, pady=(6, 0))
        for d in self.settings.get("exclude_dirs", []):
            self.excl_list.insert("end", d)
        exbtn = ttk.Frame(excl_box)
        exbtn.pack(fill="x", padx=6, pady=6)
        ttk.Button(exbtn, text="添加目录…", command=self.add_exclude_dir).pack(side="left", padx=2)
        ttk.Button(exbtn, text="移除勾选", command=self.remove_exclude_dirs).pack(side="left", padx=2)

        ttk.Label(
            excl_box,
            text="这些目录会被完全跳过（不索引、不分组），适合放你不想被分析的资料盘或工作目录。",
            foreground="#666666",
        ).pack(anchor="w", padx=8, pady=(0, 6))

        data_box = ttk.LabelFrame(wrap, text="本地索引")
        data_box.pack(fill="x", pady=(0, 6))
        drow = ttk.Frame(data_box)
        drow.pack(fill="x", padx=6, pady=6)
        ttk.Label(drow, text=f"数据目录：{settings_mod.DATA_DIR}", foreground="#555555").pack(side="left")
        ttk.Button(drow, text="打开数据目录", command=self.open_data_dir).pack(side="right", padx=2)
        ttk.Button(drow, text="保存设置", command=self._save_settings).pack(side="right", padx=2)

        info_box = ttk.LabelFrame(wrap, text="内置识别规则")
        info_box.pack(fill="both", expand=True)
        info = (
            "内置软件指纹：Vitis/Xilinx、Keil/MDK、MATLAB、Anaconda/conda、JetBrains、"
            "Visual Studio、Quartus/ModelSim、STM32Cube、IAR、TI CCS、SEGGER、ESP-IDF、PlatformIO、Arduino\n\n"
            "项目识别：.git/.idea、CMakeLists.txt、package.json、pyproject.toml、*.uvprojx、*.xpr/.xsa、"
            "*.sln、*.pro、pom.xml、build.gradle、Cargo.toml、go.mod 等特征文件\n\n"
            "默认可删子目录：build/out/target/dist/bin/obj/Debug/Release/cmake-build-*、node_modules、"
            "__pycache__、.venv/venv、.pytest_cache、.mypy_cache、.gradle、.vs、.Xil、.metadata 等\n"
            "默认保留：src/include/doc/tests/scripts/config/assets/data、.git、workspace（含工程源码）"
        )
        ttk.Label(info_box, text=info, justify="left", wraplength=1180).pack(anchor="w", padx=8, pady=8)

    def _build_statusbar(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", side="bottom", padx=8, pady=6)
        self.status_var = tk.StringVar(value="就绪")
        self.stats_var = tk.StringVar(value="")
        self.progress = ttk.Progressbar(bar, mode="indeterminate", length=200)
        ttk.Label(bar, textvariable=self.stats_var, foreground="#555555").pack(side="right", padx=8)
        ttk.Label(bar, textvariable=self.status_var).pack(side="left", fill="x", expand=True)

    def _set_busy(self, busy):
        if busy:
            self.progress.pack(side="right", padx=(0, 8))
            self.progress.start(12)
        else:
            self.progress.stop()
            self.progress.pack_forget()

    # ---------------- helpers ----------------

    def _set_detail(self, content):
        self.detail.configure(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", content)
        self.detail.configure(state="disabled")

    def _update_stats(self):
        n = self.db.count()
        last = self.db.get_meta("last_scan")
        last_txt = fmt_time(float(last)) if last else "从未扫描"
        other = self.db.get_meta("groups_other_size") or 0
        try:
            other = int(float(other))
        except (TypeError, ValueError):
            other = 0
        self.stats_var.set(
            f"索引文件：{n:,} 个    上次扫描：{last_txt}    未分组：{fmt_size(other)}"
        )

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            return None, None
        iid = sel[0]
        if iid in self.group_rows:
            return "group", self.group_rows[iid]
        if iid in self.item_rows:
            return "item", self.item_rows[iid]
        return None, None

    # ---------------- groups view ----------------

    def refresh_groups(self):
        keyword = self._filter_var.get().strip().lower()
        self._all_groups = self.db.get_groups()
        groups = self._all_groups
        if keyword:
            groups = [
                g for g in groups
                if keyword in g["name"].lower() or keyword in g["root_path"].lower()
            ]
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.group_rows = {}
        self.item_rows = {}
        total_removable = 0
        for g in groups:
            total_removable += g["removable"]
            note = g["source"]
            text = g["name"]
            if "请勿整组删除" in note:
                text = "[受保护] " + text
            iid = self.tree.insert(
                "", "end", text=text,
                values=(
                    g["kind"], fmt_size(g["size"]), fmt_size(g["removable"]),
                    fmt_time(g["last_activity"]) if g["last_activity"] else "-", note,
                ),
            )
            self.tree.insert(iid, "end", text="（展开查看子目录）", values=("", "", "", "", ""))
            self.group_rows[iid] = g
        if not groups:
            self.status_var.set("暂无分组结果：请点击“开始扫描”（或先取消筛选）。")
        else:
            self.status_var.set(
                f"共 {len(groups)} 组，可回收合计约 {fmt_size(total_removable)}（只读：不删除任何文件）"
            )

    def _on_tree_open(self, event):
        iid = self.tree.focus()
        if iid not in self.group_rows:
            return
        children = self.tree.get_children(iid)
        if len(children) != 1:
            return
        if self.tree.item(children[0], "text") != "（展开查看子目录）":
            return
        self.tree.delete(children[0])
        g = self.group_rows[iid]
        items = self.db.get_group_items(g["id"])
        root = g["root_path"]
        for it in items:
            try:
                rel = os.path.relpath(it["path"], root)
                if rel == ".":
                    rel = "（根目录）"
            except ValueError:
                rel = it["path"]
            tag = it["role"] if it["role"] in TAG_COLORS else "neutral"
            child = self.tree.insert(
                iid, "end", text=rel,
                values=(ROLE_LABELS.get(it["role"], it["role"]), fmt_size(it["size"]), "", "", it["reason"]),
                tags=(tag,),
            )
            self.item_rows[child] = {"item": it, "group": g}

    def _on_select(self, event):
        kind, rec = self._selected()
        if kind is None:
            return
        if kind == "group":
            g = rec
            lines = [
                f"名称：{g['name']}（{g['kind']}）",
                f"路径：{g['root_path']}",
                f"总占用：{fmt_size(g['size'])}    文件数：{g['files']:,}",
                f"可回收：{fmt_size(g['removable'])}    最近活动：{fmt_time(g['last_activity']) if g['last_activity'] else '-'}",
                f"说明：{g['source']}",
            ]
            if g["removable"] > 0:
                lines.append("提示：展开本组可查看“可删/保留”的子目录明细（本工具只读，不会删除任何文件）")
            self._set_detail("\n".join(lines))
        else:
            it = rec["item"]
            g = rec["group"]
            lines = [
                f"条目：{it['path']}",
                f"所属：{g['name']}（{g['kind']}）    {g['root_path']}",
                f"大小：{fmt_size(it['size'])}    文件数：{it['files']:,}",
                f"判定：{ROLE_LABELS.get(it['role'], it['role'])}    {it['reason']}",
            ]
            if it["role"] == "removable":
                lines.append("说明：命中默认可删规则（构建产物/缓存/依赖目录）；本工具只读，可导出清单后自行清理")
            elif it["role"] == "keep":
                lines.append("说明：默认保留（源码/文档/配置/版本库等）")
            self._set_detail("\n".join(lines))

    def open_folder(self):
        kind, rec = self._selected()
        if kind is None:
            return
        path = rec["root_path"] if kind == "group" else rec["item"]["path"]
        if not os.path.isdir(path):
            messagebox.showwarning("目录不存在", path)
            return
        subprocess.Popen(f'explorer "{path}"')

    def copy_path(self):
        kind, rec = self._selected()
        if kind is None:
            return
        path = rec["root_path"] if kind == "group" else rec["item"]["path"]
        self.clipboard_clear()
        self.clipboard_append(path)
        self.status_var.set("路径已复制到剪贴板")

    def export_csv(self):
        groups = self.db.get_groups()
        if not groups:
            messagebox.showinfo("提示", "没有可导出的分组结果，请先扫描。")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile=f"分组清单_{time.strftime('%Y%m%d_%H%M%S')}.csv",
            initialdir=os.path.join(os.path.expanduser("~"), "Desktop"),
            filetypes=[("CSV 文件", "*.csv")],
        )
        if not path:
            return
        rows = []
        for g in groups:
            items = self.db.get_group_items(g["id"])
            if not items:
                items = [{"path": "", "role": "", "reason": "", "size": 0, "files": 0}]
            for it in items:
                rows.append((
                    g["kind"], g["name"], g["root_path"], g["size"], g["removable"],
                    g["files"], fmt_time(g["last_activity"]) if g["last_activity"] else "",
                    it["path"], ROLE_LABELS.get(it["role"], it["role"]), it["reason"],
                    it["size"], it["files"],
                ))
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow((
                    "组类型", "组名称", "组路径", "组总占用", "组可回收", "组文件数", "组最近活动",
                    "条目路径", "条目判定", "条目说明", "条目大小", "条目文件数",
                ))
                w.writerows(rows)
        except OSError as e:
            messagebox.showerror("导出失败", str(e))
            return
        self.status_var.set(f"已导出 {len(rows)} 行：{path}")

    # ---------------- settings ----------------

    def _save_settings(self):
        self.settings["scan_drives"] = [d for d, v in self.drive_vars.items() if v.get()]
        self.settings["exclude_dirs"] = list(self.excl_list.get(0, "end"))
        settings_mod.save_settings(self.settings)

    def open_data_dir(self):
        os.makedirs(settings_mod.DATA_DIR, exist_ok=True)
        try:
            os.startfile(settings_mod.DATA_DIR)
        except OSError as e:
            messagebox.showerror("打开失败", str(e))

    def add_exclude_dir(self):
        path = filedialog.askdirectory(title="选择要排除的目录")
        if not path:
            return
        path = os.path.abspath(path)
        existing = [d.lower() for d in self.excl_list.get(0, "end")]
        if path.lower() not in existing:
            self.excl_list.insert("end", path)
        self._save_settings()

    def remove_exclude_dirs(self):
        sel = list(self.excl_list.curselection())
        for i in reversed(sel):
            self.excl_list.delete(i)
        self._save_settings()

    # ---------------- scan ----------------

    def start_scan(self):
        if self.scanning:
            return
        drives = [d for d, v in self.drive_vars.items() if v.get()]
        if not drives:
            messagebox.showinfo("提示", "请至少勾选一个要扫描的盘符（设置页）。")
            return
        roots = [f"{d}:\\" for d in drives]
        opts = ScanOptions(
            skip_system=True,
            skip_packages=True,
            deep=True,
            skip_prefixes=[APP_DIR, settings_mod.DATA_DIR]
            + list(self.settings.get("exclude_dirs", [])),
        )
        self.cancel = threading.Event()
        self.scanning = True
        self.scan_btn.configure(state="disabled")
        self.regroup_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._set_busy(True)
        self.status_var.set("正在扫描…（全盘扫描，跳过系统目录）")
        threading.Thread(target=self._scan_worker, args=(roots, opts), daemon=True).start()

    def stop_scan(self):
        if self.scanning:
            self.cancel.set()
            self.status_var.set("正在停止…")

    def regroup(self):
        """Rebuild groups from the existing index without rescanning the disk."""
        if self.scanning:
            return
        if self.db.count() == 0:
            messagebox.showinfo("提示", "索引为空，请先点击“开始扫描”。")
            return
        self.cancel = threading.Event()
        self.scanning = True
        self.scan_btn.configure(state="disabled")
        self.regroup_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._set_busy(True)
        self.status_var.set("正在基于现有索引重新识别软件/项目并分组…")
        threading.Thread(target=self._group_worker, args=(self.cancel,), daemon=True).start()

    def _group_worker(self, cancel):
        t0 = time.time()
        try:
            stats = groups_mod.rebuild_groups(
                self.db,
                on_progress=lambda stage, n: self.q.put(("group_progress", stage, n)),
                cancel=cancel,
            )
            stats["elapsed"] = time.time() - t0
            self.q.put(("scan_done", stats))
        except Exception as e:
            self.q.put(("error", f"重新分组失败：{e}"))
            self.q.put(("scan_done", {"cancelled": True, "groups": 0}))

    def _scan_worker(self, roots, opts):
        total = 0
        t0 = time.time()
        try:
            for root in roots:
                if self.cancel.is_set():
                    break
                self.q.put(("log", f"扫描 {root}"))
                self.db.delete_prefix(root)
                batch = []
                for rec in iter_files(
                    root, opts, self.cancel,
                    on_progress=lambda n, p: self.q.put(("progress", n, p)),
                ):
                    path, name, ext, size, atime, mtime, ctime = rec
                    batch.append((path, root, name, ext, size, atime, mtime, ctime, 0, ""))
                    total += 1
                    if len(batch) >= 2000:
                        self.db.insert_many(batch)
                        batch = []
                        self.q.put(("progress", total, path))
                self.db.insert_many(batch)
                self.db.set_meta("last_scan", time.time())
                if self.cancel.is_set():
                    break
            self.q.put(("phase", "索引完成，正在识别软件/项目并分组…"))
            stats = groups_mod.rebuild_groups(
                self.db,
                on_progress=lambda stage, n: self.q.put(("group_progress", stage, n)),
                cancel=self.cancel,
            )
            stats["elapsed"] = time.time() - t0
            self.q.put(("scan_done", stats))
        except Exception as e:
            self.q.put(("error", f"扫描/分组失败：{e}"))
            self.q.put(("scan_done", {"cancelled": True, "groups": 0}))

    # ---------------- polling ----------------

    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                self._handle(msg)
        except queue.Empty:
            pass
        self.after(120, self._poll)

    def _handle(self, msg):
        kind = msg[0]
        if kind == "progress":
            _, count, path = msg
            self.status_var.set(f"已扫描 {count:,} 个文件：{path}")
        elif kind == "log":
            self.status_var.set(msg[1])
        elif kind == "phase":
            self.status_var.set(msg[1])
        elif kind == "group_progress":
            _, stage, n = msg
            self.status_var.set(f"{stage}（已处理 {n:,} 条）")
        elif kind == "scan_done":
            stats = msg[1]
            self.scanning = False
            self._set_busy(False)
            self.scan_btn.configure(state="normal")
            self.regroup_btn.configure(state="normal")
            self.stop_btn.configure(state="disabled")
            self._update_stats()
            self.refresh_groups()
            if stats.get("cancelled"):
                self.status_var.set("扫描已停止（已索引部分仍可用于分组）。")
                return
            self.status_var.set(
                f"完成：{stats.get('groups', 0)} 组（软件 {stats.get('software', 0)}、项目 {stats.get('projects', 0)}），"
                f"耗时 {stats.get('elapsed', 0):.0f} 秒；未分组文件 {fmt_size(stats.get('other', 0))}"
            )
        elif kind == "error":
            messagebox.showerror("错误", msg[1])


def main():
    ERROR_ALREADY_EXISTS = 183
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, "Global\\JunkFileAssistant_SingleInstance_v2")
    if handle and ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("项目清理助手", "程序已经在运行，请在任务栏切换到已打开的窗口。")
        root.destroy()
        return
    try:
        app = App()
        app.mainloop()
    finally:
        if handle:
            kernel32.CloseHandle(handle)


if __name__ == "__main__":
    main()
