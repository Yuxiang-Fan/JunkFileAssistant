import os
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS files(
    path TEXT PRIMARY KEY,
    root TEXT,
    name TEXT,
    ext TEXT,
    size INTEGER,
    atime REAL,
    mtime REAL,
    ctime REAL,
    score INTEGER,
    reasons TEXT,
    brief TEXT,
    detail TEXT,
    kind TEXT,
    brief_ts REAL
);
CREATE INDEX IF NOT EXISTS idx_files_name ON files(name);
CREATE INDEX IF NOT EXISTS idx_files_score ON files(score);
CREATE INDEX IF NOT EXISTS idx_files_size ON files(size);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS hashes(
    path TEXT PRIMARY KEY,
    size INTEGER,
    mtime REAL,
    quick TEXT,
    full TEXT,
    ts REAL
);
CREATE TABLE IF NOT EXISTS deleted(
    path TEXT PRIMARY KEY,
    ts REAL,
    size INTEGER,
    score INTEGER,
    level TEXT,
    reasons TEXT,
    source TEXT,
    restored INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS groups(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT,
    name TEXT,
    root_path TEXT,
    size INTEGER,
    files INTEGER,
    last_activity REAL,
    source TEXT,
    removable INTEGER,
    scan_ts REAL
);
CREATE TABLE IF NOT EXISTS group_items(
    group_id INTEGER,
    item_path TEXT,
    role TEXT,
    reason TEXT,
    size INTEGER,
    files INTEGER,
    PRIMARY KEY(group_id, item_path)
);
CREATE INDEX IF NOT EXISTS idx_group_items ON group_items(group_id);
"""


def _esc(s):
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class DB:
    def __init__(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.path = path
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.RLock()
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    def insert_many(self, rows):
        if not rows:
            return
        with self.lock:
            self.conn.executemany(
                "INSERT OR REPLACE INTO files"
                "(path, root, name, ext, size, atime, mtime, ctime, score, reasons)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                rows,
            )
            self.conn.commit()

    def delete_root(self, root):
        with self.lock:
            self.conn.execute("DELETE FROM files WHERE root=?", (root,))
            self.conn.commit()

    def delete_paths(self, paths):
        if not paths:
            return
        with self.lock:
            self.conn.executemany("DELETE FROM files WHERE path=?", [(p,) for p in paths])
            self.conn.commit()

    def count(self):
        with self.lock:
            cur = self.conn.execute("SELECT COUNT(*) FROM files")
            return cur.fetchone()[0]

    def search(self, keyword, only_recommended=False, limit=2000):
        kw = f"%{_esc(keyword)}%"
        sql = (
            "SELECT path, name, ext, size, atime, mtime, score, reasons, brief, kind, detail"
            " FROM files WHERE (name LIKE ? ESCAPE '\\' OR path LIKE ? ESCAPE '\\')"
        )
        args = [kw, kw]
        if only_recommended:
            sql += " AND score>=50"
        sql += " ORDER BY score DESC, size DESC LIMIT ?"
        args.append(limit)
        with self.lock:
            return self.conn.execute(sql, args).fetchall()

    def recommend(self, min_score=50, limit=800):
        sql = (
            "SELECT path, name, ext, size, atime, mtime, score, reasons, brief, kind, detail"
            " FROM files WHERE score>=? ORDER BY score DESC, size DESC LIMIT ?"
        )
        with self.lock:
            return self.conn.execute(sql, (min_score, limit)).fetchall()

    def recommend_range(self, lo, hi, limit=1000000):
        sql = (
            "SELECT path, name, ext, size, atime, mtime, score, reasons, brief, kind, detail"
            " FROM files WHERE score>=? AND score<=? ORDER BY score DESC, size DESC LIMIT ?"
        )
        with self.lock:
            return self.conn.execute(sql, (lo, hi, limit)).fetchall()

    def count_range(self, lo, hi):
        with self.lock:
            return self.conn.execute(
                "SELECT COUNT(*) FROM files WHERE score>=? AND score<=?", (lo, hi)
            ).fetchone()[0]

    def sizes_with_prefixes(self, prefixes, min_size=0):
        conds = []
        args = [min_size]
        for p in prefixes:
            pref = _esc(os.path.abspath(p).rstrip("\\"))
            conds.append("path LIKE ? ESCAPE '\\'")
            args.append(pref + "\\\\%")
        sql = "SELECT DISTINCT size FROM files WHERE size>=? AND (" + " OR ".join(conds) + ")"
        with self.lock:
            return [r[0] for r in self.conn.execute(sql, args).fetchall()]

    def files_with_size(self, size):
        with self.lock:
            return self.conn.execute(
                "SELECT path, name, ext, size, atime, mtime FROM files WHERE size=?",
                (size,),
            ).fetchall()

    def get_cached(self, path):
        with self.lock:
            return self.conn.execute(
                "SELECT brief, detail, kind FROM files WHERE path=?", (path,)
            ).fetchone()

    def update_brief(self, path, brief, detail, kind):
        with self.lock:
            self.conn.execute(
                "UPDATE files SET brief=?, detail=?, kind=?, brief_ts=? WHERE path=?",
                (brief, detail, kind, time.time(), path),
            )
            self.conn.commit()

    def set_meta(self, key, value):
        with self.lock:
            self.conn.execute(
                "INSERT OR REPLACE INTO meta(key, value) VALUES(?,?)", (key, str(value))
            )
            self.conn.commit()

    def get_meta(self, key, default=None):
        with self.lock:
            row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return row[0] if row else default

    def get_hash(self, path):
        with self.lock:
            return self.conn.execute(
                "SELECT size, mtime, quick, full FROM hashes WHERE path=?", (path,)
            ).fetchone()

    def set_hash(self, path, size, mtime, quick=None, full=None):
        with self.lock:
            row = self.conn.execute(
                "SELECT size, mtime, quick, full FROM hashes WHERE path=?", (path,)
            ).fetchone()
            if row and row[0] == size and abs((row[1] or 0) - mtime) < 1e-6:
                q = quick if quick is not None else row[2]
                f = full if full is not None else row[3]
            else:
                q, f = quick, full
            self.conn.execute(
                "INSERT OR REPLACE INTO hashes(path, size, mtime, quick, full, ts) VALUES(?,?,?,?,?,?)",
                (path, size, mtime, q, f, time.time()),
            )
            self.conn.commit()

    def log_deletions(self, rows, source):
        if not rows:
            return
        now = time.time()
        data = [(p, now, size, score, level, reasons, source, 0) for (p, size, score, level, reasons) in rows]
        with self.lock:
            self.conn.executemany(
                "INSERT OR REPLACE INTO deleted(path, ts, size, score, level, reasons, source, restored)"
                " VALUES(?,?,?,?,?,?,?,?)",
                data,
            )
            self.conn.commit()

    def get_deleted(self):
        with self.lock:
            rows = self.conn.execute(
                "SELECT path, ts, size, score, level, reasons, source, restored FROM deleted"
            ).fetchall()
        out = {}
        for path, ts, size, score, level, reasons, source, restored in rows:
            out[path.lower()] = {
                "path": path, "ts": ts, "size": size, "score": score,
                "level": level, "reasons": reasons, "source": source, "restored": restored,
            }
        return out

    def mark_restored(self, paths):
        if not paths:
            return
        with self.lock:
            self.conn.executemany(
                "UPDATE deleted SET restored=1 WHERE path=?", [(p,) for p in paths]
            )
            self.conn.commit()

    def iter_files_basic(self):
        conn = sqlite3.connect(self.path)
        try:
            cur = conn.execute("SELECT path, name, size, mtime, atime FROM files")
            for row in cur:
                yield row
        finally:
            conn.close()

    def delete_prefix(self, prefix):
        pref = _esc(prefix.rstrip("\\")) + "\\\\%"
        with self.lock:
            self.conn.execute("DELETE FROM files WHERE path LIKE ? ESCAPE '\\'", (pref,))
            self.conn.commit()

    def clear_groups(self):
        with self.lock:
            self.conn.execute("DELETE FROM group_items")
            self.conn.execute("DELETE FROM groups")
            self.conn.commit()

    def add_group(self, kind, name, root_path, size, files, last_activity, source, removable, scan_ts):
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO groups(kind, name, root_path, size, files, last_activity, source, removable, scan_ts)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (kind, name, root_path, size, files, last_activity, source, removable, scan_ts),
            )
            return cur.lastrowid

    def add_group_items(self, group_id, rows):
        if not rows:
            return
        with self.lock:
            self.conn.executemany(
                "INSERT OR REPLACE INTO group_items(group_id, item_path, role, reason, size, files)"
                " VALUES(?,?,?,?,?,?)",
                [(group_id, p, r, why, s, f) for (p, r, why, s, f) in rows],
            )
            self.conn.commit()

    def get_groups(self):
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, kind, name, root_path, size, files, last_activity, source, removable, scan_ts"
                " FROM groups ORDER BY removable DESC, size DESC"
            ).fetchall()
        return [
            {
                "id": r[0], "kind": r[1], "name": r[2], "root_path": r[3], "size": r[4],
                "files": r[5], "last_activity": r[6], "source": r[7], "removable": r[8],
                "scan_ts": r[9],
            }
            for r in rows
        ]

    def get_group_items(self, group_id):
        with self.lock:
            rows = self.conn.execute(
                "SELECT item_path, role, reason, size, files FROM group_items"
                " WHERE group_id=? ORDER BY size DESC",
                (group_id,),
            ).fetchall()
        return [
            {"path": r[0], "role": r[1], "reason": r[2], "size": r[3], "files": r[4]}
            for r in rows
        ]
