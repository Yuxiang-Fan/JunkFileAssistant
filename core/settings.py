import json
import os
import sys


def _base_dir():
    """Directory that holds mutable data (next to the exe when frozen)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resource_dir():
    """Directory that holds bundled read-only resources (e.g. app.ico)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


APP_DIR = _base_dir()
RESOURCE_DIR = _resource_dir()
DATA_DIR = os.environ.get("JFA_DATA_DIR") or os.path.join(APP_DIR, "data")
SETTINGS_PATH = os.path.join(DATA_DIR, "settings.json")


def _existing_drives():
    out = []
    for d in "CDEFGH":
        if os.path.isdir(f"{d}:\\"):
            out.append(d)
    return out


def default_settings():
    return {
        "scan_drives": _existing_drives() or ["C", "D"],
        "exclude_dirs": [],
    }


def load_settings():
    os.makedirs(DATA_DIR, exist_ok=True)
    data = default_settings()
    if os.path.isfile(SETTINGS_PATH):
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved.get("scan_drives"), list) and saved["scan_drives"]:
                data["scan_drives"] = [str(d).upper().rstrip(":") for d in saved["scan_drives"]]
            if isinstance(saved.get("exclude_dirs"), list):
                data["exclude_dirs"] = saved["exclude_dirs"]
        except Exception:
            pass
    return data


def save_settings(settings):
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp = SETTINGS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(settings, f, ensure_ascii=False, indent=2)
    os.replace(tmp, SETTINGS_PATH)
