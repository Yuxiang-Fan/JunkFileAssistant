import os
import re
import time
import zipfile

from .analyzer import fmt_size, fmt_time, days_phrase, level_of

try:
    import docx
except Exception:
    docx = None
try:
    import openpyxl
except Exception:
    openpyxl = None
try:
    import pymupdf as fitz
except Exception:
    try:
        import fitz
    except Exception:
        fitz = None
try:
    from PIL import Image
except Exception:
    Image = None


TEXT_EXTS = {
    ".txt", ".md", ".rst", ".csv", ".tsv", ".log", ".json", ".xml", ".html",
    ".htm", ".py", ".js", ".ts", ".c", ".cpp", ".h", ".hpp", ".java", ".cs",
    ".go", ".rs", ".bat", ".cmd", ".ps1", ".sh", ".ini", ".cfg", ".conf",
    ".yaml", ".yml", ".toml", ".sql", ".m", ".vue", ".css", ".php",
}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff", ".ico"}
MEDIA_EXTS = {
    ".mp4": "视频", ".mkv": "视频", ".avi": "视频", ".mov": "视频", ".wmv": "视频",
    ".flv": "视频", ".webm": "视频", ".mp3": "音频", ".wav": "音频", ".flac": "音频",
    ".m4a": "音频", ".aac": "音频", ".ogg": "音频",
}
ARCHIVE_EXTS = {
    ".zip": "压缩包", ".rar": "压缩包", ".7z": "压缩包", ".tar": "压缩包",
    ".gz": "压缩包", ".xz": "压缩包", ".iso": "光盘镜像", ".img": "磁盘镜像",
}
OFFICE_OLD = {".doc": "Word 文档（旧版）", ".xls": "Excel 表格（旧版）", ".ppt": "PowerPoint 演示文稿（旧版）"}
TYPE_NAMES = {
    ".pdf": "PDF 文档", ".docx": "Word 文档", ".xlsx": "Excel 表格",
    ".xlsm": "Excel 表格（含宏）", ".pptx": "PowerPoint 演示文稿",
    ".exe": "可执行程序/安装包", ".msi": "安装包", ".dll": "动态链接库",
    ".ttf": "字体", ".otf": "字体", ".lnk": "快捷方式",
}
TEXT_EXTS |= {".log"}


def _decode(data):
    for enc in ("utf-8-sig", "utf-8", "gbk", "utf-16"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return data.decode("utf-8", errors="replace")


def _clean(text, limit):
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) > limit:
        text = text[:limit] + " …"
    return text


def _kind_of(ext):
    ext = (ext or "").lower()
    if ext in TEXT_EXTS:
        return "text"
    if ext == ".docx":
        return "docx"
    if ext in (".xlsx", ".xlsm"):
        return "xlsx"
    if ext == ".pptx":
        return "pptx"
    if ext == ".pdf":
        return "pdf"
    if ext in IMAGE_EXTS:
        return "image"
    if ext in MEDIA_EXTS:
        return "media"
    if ext in ARCHIVE_EXTS:
        return "archive"
    return "other"


def _text_preview(path, size, brief_limit=180, detail_limit=1200):
    if size > 8 * 1024 * 1024:
        return "（文本文件较大，未提取全文）", "（文件超过 8MB，跳过内容提取）"
    with open(path, "rb") as f:
        data = f.read(64 * 1024)
    text = _decode(data)
    return _clean(text, brief_limit), _clean(text, detail_limit)


def _docx_preview(path, size):
    if docx is None:
        return "（缺少 python-docx，无法提取）", ""
    if size > 30 * 1024 * 1024:
        return "（文档较大，未提取全文）", "（文件超过 30MB，跳过内容提取）"
    d = docx.Document(path)
    paras = [p.text.strip() for p in d.paragraphs if p.text.strip()]
    body = "；".join(paras[:6])
    brief = f"共 {len(paras)} 段、{len(d.tables)} 个表格。开头：{body}" if paras else f"空文档或仅含表格（{len(d.tables)} 个表格）"
    return _clean(brief, 180), _clean(" / ".join(paras[:15]), 1200)


def _xlsx_preview(path, size):
    if openpyxl is None:
        return "（缺少 openpyxl，无法提取）", ""
    if size > 30 * 1024 * 1024:
        return "（表格较大，未提取全文）", "（文件超过 30MB，跳过内容提取）"
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        names = wb.sheetnames
        ws = wb[names[0]]
        rows = []
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i >= 3:
                break
            cells = [str(c) for c in row[:8] if c is not None]
            if cells:
                rows.append(" | ".join(cells))
        head = "；".join(rows)
        brief = f"共 {len(names)} 个工作表（{', '.join(names[:5])}）。首表前几行：{head}" if head else f"共 {len(names)} 个工作表"
        return _clean(brief, 180), _clean(head, 1200)
    finally:
        wb.close()


def _pptx_preview(path, size):
    try:
        with zipfile.ZipFile(path) as z:
            slides = sorted(
                n for n in z.namelist()
                if n.startswith("ppt/slides/slide") and n.endswith(".xml")
            )
            texts = []
            for name in slides[:3]:
                xml = z.read(name).decode("utf-8", errors="replace")
                parts = re.findall(r"<a:t>([^<]*)</a:t>", xml)
                if parts:
                    texts.append(" ".join(parts))
            body = " / ".join(texts)
            brief = f"共 {len(slides)} 页。开头：{body}" if slides else "空演示文稿"
            return _clean(brief, 180), _clean(body, 1200)
    except Exception as e:
        return f"（无法解析：{e}）", ""


def _pdf_preview(path, size):
    if fitz is None:
        return "（缺少 PyMuPDF，无法提取）", ""
    doc = fitz.open(path)
    try:
        pages = doc.page_count
        texts = []
        for i in range(min(3, pages)):
            t = doc.load_page(i).get_text()
            if t.strip():
                texts.append(t)
        body = re.sub(r"\s+", " ", " ".join(texts)).strip()
        if body:
            brief = f"共 {pages} 页。开头：{body}"
        else:
            brief = f"共 {pages} 页（可能是扫描件，无文字层）"
        return _clean(brief, 180), _clean(body, 1200)
    finally:
        doc.close()


def _image_preview(path, size):
    if Image is None:
        return "（缺少 Pillow，无法读取尺寸）", ""
    with Image.open(path) as img:
        brief = f"{img.format or '图片'}，{img.size[0]}×{img.size[1]} 像素，模式 {img.mode}"
    return brief, brief


def _archive_preview(path, ext, size):
    label = ARCHIVE_EXTS.get(ext, "压缩文件")
    if ext == ".zip":
        try:
            with zipfile.ZipFile(path) as z:
                infos = z.infolist()
                names = [i.filename for i in infos[:8]]
                brief = f"ZIP 压缩包，含 {len(infos)} 个文件。例如：{'；'.join(names)}"
                return _clean(brief, 180), _clean("；".join(i.filename for i in infos[:60]), 1200)
        except Exception:
            return "ZIP 压缩包（无法读取目录）", ""
    return f"{label}，大小 {fmt_size(size)}（可在系统默认程序中打开查看）", ""


def _type_name(ext):
    ext = (ext or "").lower()
    if ext in TYPE_NAMES:
        return TYPE_NAMES[ext]
    if ext in OFFICE_OLD:
        return OFFICE_OLD[ext]
    if ext in IMAGE_EXTS:
        return "图片"
    if ext in MEDIA_EXTS:
        return MEDIA_EXTS[ext]
    if ext in ARCHIVE_EXTS:
        return ARCHIVE_EXTS[ext]
    if ext in TEXT_EXTS:
        return "文本/代码文件"
    return f"{ext[1:].upper()} 文件" if ext else "无扩展名文件"


VIEWABLE_KINDS = {"text", "docx", "xlsx", "pptx", "pdf", "image", "media"}


def make_description(path, name, ext, size, atime, mtime, score=0):
    kind = _kind_of(ext)
    try:
        if kind == "text":
            brief, body = _text_preview(path, size)
        elif kind == "docx":
            brief, body = _docx_preview(path, size)
        elif kind == "xlsx":
            brief, body = _xlsx_preview(path, size)
        elif kind == "pptx":
            brief, body = _pptx_preview(path, size)
        elif kind == "pdf":
            brief, body = _pdf_preview(path, size)
        elif kind == "image":
            brief, body = _image_preview(path, size)
        elif kind == "archive":
            brief, body = _archive_preview(path, ext, size)
        elif kind == "media":
            brief = f"{MEDIA_EXTS.get(ext.lower(), '媒体')}文件，大小 {fmt_size(size)}"
            body = ""
        else:
            brief = _type_name(ext) + "，无文本内容可提取"
            body = ""
    except Exception as e:
        brief = f"（内容提取失败：{e}）"
        body = ""

    activity = max(atime, mtime)
    days = (time.time() - activity) / 86400.0
    label, _ = level_of(score)
    viewable = kind in VIEWABLE_KINDS

    detail_lines = [
        f"文件名称：{name}",
        f"文件类型：{_type_name(ext)}",
        f"文件大小：{fmt_size(size)}",
        f"最近活动：{fmt_time(activity)}（{days_phrase(days)}）",
        f"最近修改：{fmt_time(mtime)}",
        f"所在路径：{path}",
    ]
    if viewable:
        detail_lines.append("可视化：支持在应用内一键跳转到系统默认程序打开")
    else:
        detail_lines.append("可视化：无内置预览，可用系统默认程序打开")
    detail_lines.append("")
    detail_lines.append("内容简介：")
    detail_lines.append(brief)
    if body:
        detail_lines.append("")
        detail_lines.append("内容摘要：")
        detail_lines.append(body)
    if days >= 30:
        detail_lines.append("")
        detail_lines.append(f"使用情况：该文件已闲置约 {days_phrase(days).replace('前', '')}，综合评分 {score} 分（{label}）")

    return {
        "kind": kind,
        "brief": brief,
        "detail": "\n".join(detail_lines),
        "viewable": viewable,
    }
