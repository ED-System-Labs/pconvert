"""Offline conversions shared by the desktop app and its reader."""
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

from PIL import Image, ImageOps
import pymupdf as pdf

IMAGES = ("jpg", "jpeg", "png", "bmp", "gif", "webp", "tiff", "tif", "ico")
BOOKS = (".cbz", ".cbr", ".pdf")


def archive_pages(path):
    """Read only image entries. Never extract archive paths to the filesystem."""
    def wanted(name):
        return Path(name).suffix.lower()[1:] in IMAGES and not name.startswith("__MACOSX/")
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            pages = [(n, archive.read(n)) for n in archive.namelist() if wanted(n)]
    else:
        with open(path, "rb") as src:
            if src.read(6) != b"Rar!\x1a\x07":
                raise ValueError("Expected a ZIP or RAR comic.")
        if getattr(sys, "frozen", False) and sys.platform == "win32":
            os.environ["LIBARCHIVE"] = str(Path(sys._MEIPASS) / "archive.dll")
        import libarchive
        with libarchive.file_reader(str(path)) as archive:
            pages = [(e.pathname, b"".join(e.get_blocks())) for e in archive
                     if e.isfile and wanted(e.pathname)]
    if not pages:
        raise ValueError("No readable images found in archive.")
    pages.sort(key=lambda pair: [int(s) if s.isdigit() else s.casefold()
                                 for s in re.split(r"(\d+)", pair[0])])
    return [data for _, data in pages]


def page_image(page):
    pix = page.get_pixmap(dpi=200)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def save_image(image, out):
    if out.suffix == ".ico":
        image = ImageOps.pad(image.convert("RGBA"), (256, 256), color=(0, 0, 0, 0))
    elif out.suffix in (".jpg", ".jpeg", ".pdf"):
        image = image.convert("RGB")
    image.save(out)


def document(src, out):
    from docx import Document
    from docx.shared import Inches
    if out.suffix == ".docx":
        doc = Document()
        if src.suffix.lower() == ".txt":
            doc.add_paragraph(src.read_text(encoding="utf-8-sig"))
        elif src.suffix.lower() == ".pdf":
            with pdf.open(src) as source:
                for i, page in enumerate(source):
                    if i:
                        doc.add_page_break()
                    doc.add_picture(io.BytesIO(page.get_pixmap(dpi=150).tobytes()), width=Inches(
                        min(6, 8 * page.rect.width / page.rect.height)))
        else:
            with Image.open(src) as image:
                buf = io.BytesIO()
                image.convert("RGBA").save(buf, "PNG")
                buf.seek(0)
                doc.add_picture(buf, width=Inches(min(6, 8 * image.width / image.height)))
        doc.save(out)
    elif out.suffix == ".txt":
        doc = Document(src)
        lines = [p.text for p in doc.paragraphs]
        lines.extend("\t".join(c.text for c in row.cells) for t in doc.tables for row in t.rows)
        out.write_text("\n".join(lines), encoding="utf-8")
    elif out.suffix == ".pdf":
        import mammoth
        with src.open("rb") as f:
            html = mammoth.convert_to_html(f, external_file_access=False).value
        story = pdf.Story(html=html)
        paper = pdf.paper_rect("letter")
        writer = pdf.DocumentWriter(str(out))
        try:
            story.write(writer, lambda *_: (paper, paper + (48, 48, -48, -48), None))
        finally:
            writer.close()
    else:
        raise ValueError("Choose PDF or TXT for a DOCX source.")


def render(src, out):
    kind, target = src.suffix.lower(), out.suffix
    if kind in (".cbz", ".cbr") and target == ".pdf":
        with pdf.open() as doc:
            for data in archive_pages(src):
                with Image.open(io.BytesIO(data)) as image:
                    if image.format not in ("JPEG", "PNG"):
                        buf = io.BytesIO()
                        image.convert("RGB").save(buf, "PNG")
                        data = buf.getvalue()
                    doc.new_page(width=image.width, height=image.height).insert_image(
                        pdf.Rect(0, 0, image.width, image.height), stream=data)
            doc.save(out, deflate=True)
    elif target == ".mp3" and kind == ".mp4":
        from imageio_ffmpeg import get_ffmpeg_exe
        result = subprocess.run([get_ffmpeg_exe(), "-nostdin", "-v", "error", "-protocol_whitelist",
                                 "file", "-f", "mov", "-i", str(src), "-map", "0:a:0",
                                 "-c:a", "libmp3lame", "-q:a", "2", "-map_metadata", "-1", str(out)],
                                capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode:
            raise ValueError("Cannot extract audio. Check that the MP4 has a readable audio track.")
    elif ".docx" in (kind, target):
        document(src, out)
    elif kind == ".pdf" and target[1:] in IMAGES:
        with pdf.open(src) as doc:
            for i, page in enumerate(doc, 1):
                dst = out if len(doc) == 1 else out.with_stem(f"{out.stem}_p{i}")
                save_image(page_image(page), dst)
    elif target[1:] in IMAGES or target == ".pdf":
        with Image.open(src) as image:
            save_image(image, out)
    else:
        raise ValueError("Unsupported conversion. See About for supported formats.")


def convert(path, ext, replace=False, rename=False):
    src = Path(path).absolute()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", ext):
        raise ValueError("Enter a simple extension without spaces or path separators.")
    if rename and src.suffix:
        raise ValueError("Rename only accepts extensionless files.")
    if src.suffix.lower() == "." + ext.lower():
        raise ValueError("Already in that format.")
    dst = src.with_suffix("." + (ext if rename else ext.lower()))
    if rename:
        if os.name == "nt":
            src.rename(dst)  # Windows refuses to overwrite a destination.
        else:
            os.link(src, dst)
            src.unlink()
        return
    # Stage the entire conversion before publishing any pages or deleting the input.
    with tempfile.TemporaryDirectory(dir=src.parent) as folder:
        stage = Path(folder)
        render(src, stage / dst.name)
        files = list(stage.iterdir())
        if not files or any(not f.stat().st_size for f in files):
            raise ValueError("No output produced.")
        created = []
        try:
            for file in files:
                target = src.parent / file.name
                with file.open("rb") as data, target.open("xb") as output:
                    created.append(target)
                    shutil.copyfileobj(data, output)
        except Exception:
            for file in created:
                file.unlink(missing_ok=True)
            raise
    if replace:
        src.unlink()
