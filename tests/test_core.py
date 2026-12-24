import os
import shutil
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core import analyzer, groups  # noqa: E402
from core.db import DB  # noqa: E402
from core.scanner import ScanOptions, iter_files  # noqa: E402


class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jfa_scan_")
        os.makedirs(os.path.join(self.tmp, "Windows"))
        os.makedirs(os.path.join(self.tmp, "project", "src"))
        os.makedirs(os.path.join(self.tmp, "project", "node_modules", "pkg"))
        for rel in ("Windows/system.dll", "project/src/main.c", "project/node_modules/pkg/index.js"):
            with open(os.path.join(self.tmp, rel), "wb") as f:
                f.write(b"x" * 10)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _names(self, deep):
        opts = ScanOptions(skip_system=True, skip_packages=True, deep=deep)
        return {os.path.basename(p) for p, *_ in iter_files(self.tmp, opts)}

    def test_skips_system_dirs(self):
        self.assertNotIn("system.dll", self._names(deep=True))

    def test_deep_controls_dev_dirs(self):
        self.assertNotIn("index.js", self._names(deep=False))
        self.assertIn("index.js", self._names(deep=True))
        self.assertIn("main.c", self._names(deep=False))

    def test_skip_prefixes(self):
        opts = ScanOptions(skip_prefixes=[os.path.join(self.tmp, "project")])
        names = {os.path.basename(p) for p, *_ in iter_files(self.tmp, opts)}
        self.assertNotIn("main.c", names)


class AnalyzerTests(unittest.TestCase):
    def test_fmt_size(self):
        self.assertEqual(analyzer.fmt_size(0), "0 B")
        self.assertEqual(analyzer.fmt_size(1024), "1.0 KB")
        self.assertEqual(analyzer.fmt_size(1024 ** 3), "1.0 GB")

    def test_junk_score_prefers_old_temp_files(self):
        now = time.time()
        old = now - 800 * 86400
        hot = analyzer.analyze(r"C:\Temp\cache\dump.tmp", "dump.tmp", ".tmp", 2 * 1024 ** 2, old, old, old, now=now)
        fresh = analyzer.analyze(r"D:\work\main.c", "main.c", ".c", 2048, now, now, now, now=now)
        self.assertGreaterEqual(hot["score"], 70)
        self.assertLess(fresh["score"], 50)


class GroupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jfa_db_")
        self.db = DB(os.path.join(self.tmp, "index.db"))
        now = time.time()
        rows = [
            # project: src (keep), build (removable), .git (keep)
            (r"D:\Projects\demo\src\main.c", r"D:\Projects\demo", "main.c", ".c", 300, now, now, now, 0, ""),
            (r"D:\Projects\demo\build\out.obj", r"D:\Projects\demo", "out.obj", ".obj", 700, now, now, now, 0, ""),
            (r"D:\Projects\demo\.git\config", r"D:\Projects\demo", "config", "", 50, now, now, now, 0, ""),
            # software: Vitis/Xilinx, .Xil is removable
            (r"D:\Xilinx\Vivado\2023.2\.Xil\temp.dat", "D:\\", "temp.dat", ".dat", 500, now, now, now, 0, ""),
            (r"D:\Xilinx\Vivado\2023.2\bin\loader.bin", "D:\\", "loader.bin", ".bin", 400, now, now, now, 0, ""),
        ]
        self.db.insert_many(rows)

    def tearDown(self):
        self.db.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_rebuild_groups(self):
        stats = groups.rebuild_groups(self.db)
        self.assertFalse(stats["cancelled"])
        self.assertEqual(stats["projects"], 1)
        self.assertEqual(stats["software"], 1)
        glist = {g["name"]: g for g in self.db.get_groups()}

        demo = glist["demo"]
        self.assertEqual(demo["size"], 1050)
        self.assertEqual(demo["removable"], 700)
        roles = {os.path.basename(i["path"]): i["role"] for i in self.db.get_group_items(demo["id"])}
        self.assertEqual(roles["build"], "removable")
        self.assertEqual(roles["src"], "keep")
        self.assertEqual(roles[".git"], "keep")

        xilinx = glist["Vitis/Xilinx"]
        self.assertEqual(xilinx["removable"], 500)
        roles = {os.path.basename(i["path"]): i["role"] for i in self.db.get_group_items(xilinx["id"])}
        self.assertEqual(roles[".Xil"], "removable")
        self.assertEqual(roles["Vivado"], "install")


class DBTests(unittest.TestCase):
    def test_meta_roundtrip(self):
        tmp = tempfile.mkdtemp(prefix="jfa_db2_")
        try:
            db = DB(os.path.join(tmp, "index.db"))
            db.set_meta("last_scan", 123)
            self.assertEqual(db.get_meta("last_scan"), "123")
            db.conn.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
