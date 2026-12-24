import os
import stat

SYSTEM_SKIP = {
    "windows", "winsxs", "program files", "program files (x86)", "programdata",
    "recovery", "$recycle.bin", "system volume information", "msocache",
    "perflogs", "windows.old", "$windows.~bt", "$windows.~ws",
}

DEV_SKIP = {
    "node_modules", ".git", ".svn", ".hg", "__pycache__", ".venv", "venv",
    ".conda", ".cache", ".gradle", ".m2", ".nuget", "target", "build",
}

REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


class ScanOptions:
    def __init__(self, skip_system=True, skip_packages=True, deep=False, skip_prefixes=None):
        self.skip_system = skip_system
        self.skip_packages = skip_packages
        self.deep = deep
        self.skip_prefixes = [p.lower() for p in (skip_prefixes or [])]

    def skip_dir(self, name, parent_path):
        low = name.lower()
        if self.skip_system and low in SYSTEM_SKIP:
            return True
        if low.startswith("$") and low not in ("$data",):
            return True
        if not self.deep and low in DEV_SKIP:
            return True
        if self.skip_packages and low == "packages":
            parent = parent_path.lower().rstrip("\\")
            if parent.endswith("appdata\\local"):
                return True
        return False

    def skip_path(self, path):
        low = path.lower()
        return any(low.startswith(p) for p in self.skip_prefixes)


def iter_files(root, options, cancel_event=None, on_progress=None):
    """Yield (path, name, ext, size, atime, mtime, ctime) tuples."""
    root = os.path.abspath(root)
    if options.skip_path(root):
        return
    stack = [root]
    count = 0
    while stack:
        if cancel_event is not None and cancel_event.is_set():
            return
        cur = stack.pop()
        if options.skip_path(cur):
            continue
        try:
            it = os.scandir(cur)
        except OSError:
            continue
        try:
            for entry in it:
                if cancel_event is not None and cancel_event.is_set():
                    return
                try:
                    if entry.is_dir(follow_symlinks=False):
                        st = entry.stat(follow_symlinks=False)
                        if getattr(st, "st_file_attributes", 0) & REPARSE:
                            continue
                        if options.skip_dir(entry.name, cur):
                            continue
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        st = entry.stat(follow_symlinks=False)
                        name = entry.name
                        ext = os.path.splitext(name)[1]
                        count += 1
                        if on_progress is not None and count % 500 == 0:
                            on_progress(count, entry.path)
                        yield (
                            entry.path, name, ext, st.st_size,
                            st.st_atime, st.st_mtime, st.st_ctime,
                        )
                except OSError:
                    continue
        finally:
            try:
                it.close()
            except Exception:
                pass
