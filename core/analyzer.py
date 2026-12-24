import re
import time
from datetime import datetime

RULES_VERSION = 2

JUNK_TOKENS = {
    "temp", "tmp", "cache", "cached", "log", "logs", "bak", "backup",
    "old", "dump", "crash", "temporary", "dmp",
}
JUNK_CN_HINTS = ("副本", "未命名", "临时")

JUNK_EXTS = {
    ".tmp", ".temp", ".log", ".bak", ".old", ".dmp", ".chk", ".gid",
    ".crdownload", ".part", ".download",
}

INSTALLER_EXTS = {".msi", ".exe", ".zip", ".7z", ".rar", ".iso", ".img"}

CACHE_DIR_RE = re.compile(r"\\(temp|tmp|cache|caches)(\\|$)")


def _name_is_junk(low_name):
    if low_name.startswith("~$") or "thumbs.db" in low_name:
        return True
    tokens = re.split(r"[^0-9a-z\u4e00-\u9fff]+", low_name)
    if any(t in JUNK_TOKENS for t in tokens):
        return True
    return any(t in JUNK_CN_HINTS for t in tokens)


def level_of(score):
    if score >= 85:
        return "强烈建议删除", "lvl_hot"
    if score >= 70:
        return "建议删除", "lvl_rec"
    if score >= 50:
        return "可考虑", "lvl_maybe"
    return "建议保留", "lvl_keep"


def analyze(path, name, ext, size, atime, mtime, ctime, now=None):
    now = now or time.time()
    score = 0
    reasons = []
    low_path = path.lower()
    low_name = name.lower()
    ext = (ext or "").lower()

    activity = max(atime, mtime)
    days = (now - activity) / 86400.0

    if _name_is_junk(low_name) or ext in JUNK_EXTS:
        score += 30
        reasons.append("文件名含临时/缓存/备份类关键词")

    if CACHE_DIR_RE.search(low_path):
        score += 25
        reasons.append("位于临时/缓存目录")

    if size == 0:
        score += 20
        reasons.append("0 字节空文件")

    if days >= 730:
        score += 35
        reasons.append("超过 2 年未使用")
    elif days >= 365:
        score += 30
        reasons.append("超过 1 年未使用")
    elif days >= 180:
        score += 22
        reasons.append("超过半年未使用")
    elif days >= 90:
        score += 12
        reasons.append("超过 3 个月未使用")
    elif days >= 30:
        score += 5
        reasons.append("超过 1 个月未使用")

    gb = 1024 ** 3
    if size >= gb:
        score += 25
        reasons.append("超大文件（≥1GB）")
    elif size >= 100 * 1024 ** 2:
        score += 18
        reasons.append("大文件（≥100MB）")
    elif size >= 10 * 1024 ** 2:
        score += 10
        reasons.append("较大文件（≥10MB）")
    elif size >= 1024 ** 2:
        score += 5
        reasons.append("较大文件（≥1MB）")

    if ext in INSTALLER_EXTS and ("\\downloads\\" in low_path or "\\下载\\" in low_path) and days >= 30:
        score += 15
        reasons.append("下载目录中闲置的安装包/压缩包")

    if "\\downloads\\" in low_path or "\\desktop\\" in low_path or "\\下载\\" in low_path or "\\桌面\\" in low_path:
        score += 8
        reasons.append("位于下载/桌面目录（容易堆积）")

    score = min(100, score)
    label, tag = level_of(score)
    return {
        "score": score,
        "reasons": reasons,
        "activity": activity,
        "days": days,
        "level": label,
        "tag": tag,
    }


def fmt_size(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "0 B"
    if n < 1024:
        return f"{int(n)} B"
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1024.0
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}"


def fmt_time(ts):
    try:
        return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")
    except (OSError, ValueError, TypeError):
        return "未知"


def days_phrase(days):
    if days < 1:
        return "今天"
    if days < 30:
        return f"{int(days)} 天前"
    if days < 365:
        return f"{int(days / 30)} 个月前"
    return f"{days / 365:.1f} 年前"
