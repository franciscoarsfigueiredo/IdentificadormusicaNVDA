"""Build the independent NVDA add-on using Python's standard library only."""
from pathlib import Path
import ast
import gettext
import html
import re
import struct
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
ADDON = ROOT / "addon"

def compile_po(source, destination):
    """Compile the simple singular, single-line gettext catalog used here."""
    entries = {}
    current = None
    for line in source.read_text(encoding="utf-8").splitlines():
        if line.startswith("msgid "):
            current = ast.literal_eval(line[6:])
        elif line.startswith("msgstr "):
            translated = ast.literal_eval(line[7:])
            if current is None:
                raise ValueError(f"Unmatched msgstr in {source}")
            if translated or current == "":
                entries[current.encode("utf-8")] = translated.encode("utf-8")
            current = None
        elif line and not line.startswith("#"):
            raise ValueError(f"Unsupported catalog syntax: {line}")
    keys = sorted(entries)
    n = len(keys)
    data_offset = 28 + n * 16
    ids = b"".join(k + b"\0" for k in keys)
    vals = b"".join(entries[k] + b"\0" for k in keys)
    original_table = []
    translation_table = []
    off = data_offset
    for k in keys:
        original_table.extend([len(k), off])
        off += len(k) + 1
    off = data_offset + len(ids)
    for k in keys:
        v = entries[k]
        translation_table.extend([len(v), off])
        off += len(v) + 1
    header = struct.pack("<7I", 0x950412DE, 0, n, 28, 28 + 8*n, 0, 0)
    destination.write_bytes(header + struct.pack(f"<{4*n}I", *(original_table + translation_table)) + ids + vals)
    with destination.open("rb") as f:
        gettext.GNUTranslations(f)

def inline(text):
    text = html.escape(text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+|[.][.]/[^\s)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    return text

def html_help(source):
    lang = source.parent.name
    lines = source.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ")
    output = [f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title><link rel="stylesheet" href="../style.css"></head><body>']
    in_list = False
    for line in lines:
        if line.startswith("- "):
            if not in_list:
                output.append("<ul>")
                in_list = True
            output.append(f"<li>{inline(line[2:])}</li>")
            continue
        if in_list:
            output.append("</ul>")
            in_list = False
        if not line.strip():
            continue
        if line.startswith("#"):
            heading, content = line.split(" ", 1)
            level = len(heading)
            output.append(f"<h{level}>{inline(content)}</h{level}>")
        else:
            output.append(f"<p>{inline(line)}</p>")
    if in_list:
        output.append("</ul>")
    output.append("</body></html>")
    source.with_suffix(".html").write_text("\n".join(output)+"\n", encoding="utf-8")

def build():
    for source in ADDON.glob("locale/*/LC_MESSAGES/nvda.po"):
        compile_po(source, source.with_suffix(".mo"))
    for source in ADDON.glob("doc/*/readme.md"):
        html_help(source)
    manifest = (ADDON / "manifest.ini").read_text(encoding="utf-8")
    name = re.search(r"^name\s*=\s*(\w+)\s*$", manifest, re.M).group(1)
    version = re.search(r"^version\s*=\s*([\d.]+)\s*$", manifest, re.M).group(1)
    target = ROOT / f"{name}.nvda-addon"
    allowed_suffixes = {".py", ".ps1", ".ini", ".txt", ".css", ".md", ".html", ".mo", ".po", ".pot"}
    files = [p for p in ADDON.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(files):
            if path.suffix not in allowed_suffixes:
                raise ValueError(f"Unexpected package file: {path}")
            relative = path.relative_to(ADDON).as_posix()
            info = ZipInfo(relative, date_time=(2026, 12, 30, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(target) as z:
        assert z.testzip() is None
        assert "manifest.ini" in z.namelist()
    print(f"Built {target.name} (version {version})")
    return target

if __name__ == "__main__":
    build()
