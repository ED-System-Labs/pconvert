"""Exercise the 0.2.7 converter with temporary, generated files only."""
from pathlib import Path
from contextlib import nullcontext
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
from unittest.mock import patch
from zlib import crc32

from PIL import Image
import fitz
import rarfile
import pConvert as app


def stored_rar(data):
    # A one-page RAR 4 archive with no compression, generated without WinRAR.
    def header(kind, flags, body=b""):
        body = struct.pack("<BHH", kind, flags, 7 + len(body)) + body
        return struct.pack("<H", crc32(body) & 65535) + body
    name = b"1.png"
    info = struct.pack("<IIBIIBBHI", len(data), len(data), 2, crc32(data), 0,
                       20, 0x30, len(name), 32)
    return (b"Rar!\x1a\x07\x00" + header(0x73, 0, bytes(6)) +
            header(0x74, 0x8000, info + name) + data + header(0x7b, 0))


def smoke():
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        image = folder / "test page.png"
        Image.new("RGB", (80, 60), "blue").save(image)
        with zipfile.ZipFile(folder / "book.cbz", "w") as archive:
            archive.write(image, "1.png")
            archive.write(image, "2.png")
        comic = folder / "comic.cbr"
        comic.write_bytes(stored_rar(image.read_bytes()))
        if sys.platform == "win32":
            # Stored RAR entries can bypass rarfile's external backend.
            # Force a real read through bsdtar to catch a missing EXE or DLL.
            data = subprocess.check_output(
                [rarfile.BSDTAR_TOOL, "-x", "--to-stdout", "-f", str(comic), "1.png"],
                creationflags=subprocess.CREATE_NO_WINDOW)
            assert data == image.read_bytes()
        for name, pages in (("book.cbz", 2), ("comic.cbr", 1)):
            source = folder / name
            output = source.with_suffix(".pdf")
            app.CONVERTERS[(source.suffix[1:], "pdf")](str(source), str(output))
            with fitz.open(output) as doc:
                assert len(doc) == pages and doc[0].get_images()
            paths = app.pdf_to_images(str(output), str(output.with_suffix("")), "PNG", "png")
            assert len(paths) == pages
            for path in paths:
                with Image.open(path) as rendered:
                    rendered.verify()
        # Test collisions, rollback and simulated final rename failure.
        original = image.read_bytes()
        blocked = folder / "blocked.jpg"
        blocked.write_bytes(b"keep")
        for mode in ("collision", "failure"):
            target = blocked if mode == "collision" else folder / "failed.jpg"
            try:
                operation = "rename" if os.name == "nt" else "link"
                with patch.object(app.os, operation, side_effect=PermissionError()) if mode == "failure" else nullcontext():
                    with app.staged_output(image, target, True) as staged:
                        Path(staged).write_bytes(b"converted")
            except (FileExistsError, PermissionError):
                pass
            else:
                raise AssertionError("Expected publish failure")
            assert image.read_bytes() == original and blocked.read_bytes() == b"keep"
        assert not (folder / "failed.jpg").exists()
        conflict = folder / "pages_p2.png"
        conflict.write_bytes(b"keep")
        try:
            with app.staged_output(image, folder / "pages.png", True) as staged:
                for n in (1, 2):
                    Path(staged).with_stem(f"pages_p{n}").write_bytes(b"page")
        except FileExistsError:
            pass
        else:
            raise AssertionError("Expected page collision")
        assert not (folder / "pages_p1.png").exists() and conflict.read_bytes() == b"keep"
        assert image.read_bytes() == original
        with patch.object(app.webbrowser, "open") as browser:
            app.FileExtensionConverterApp.open_updates(None)
            browser.assert_called_once_with("https://github.com/ED-System-Labs/pconvert/releases")

        if sys.platform == "win32":
            with patch.object(app.messagebox, "showinfo") as result:
                root = app.tk.Tk()
                root.withdraw()
                try:
                    ui = app.FileExtensionConverterApp(root)
                    raw = folder / "no extension"
                    raw.write_bytes(image.read_bytes())
                    ui.file_paths = [str(raw)]
                    ui.dropdown_var.set("png")
                    ui.run()
                    assert raw.with_suffix(".png").read_bytes() == image.read_bytes()
                    ui.mode_var.set(app.MODE_CHANGE)
                    ui._on_mode()
                    ui.file_paths = [str(image)]
                    ui.dropdown_var.set("jpg")
                    ui.run()
                    assert image.exists() and result.call_count == 2
                    with Image.open(image.with_suffix(".jpg")) as converted:
                        assert converted.format == "JPEG"
                    ui.replace_var.set("replace")
                    ui.file_paths = [str(image)]
                    ui.run()
                    assert image.read_bytes() == original
                    ui.dropdown_var.set("bmp")
                    ui.file_paths = [str(image)]
                    ui.run()
                    assert not image.exists()
                    with Image.open(image.with_suffix(".bmp")) as converted:
                        converted.verify()
                    with patch.object(app.webbrowser, "open") as browser:
                        ui.open_updates()
                        browser.assert_called_once_with("https://github.com/ED-System-Labs/pconvert/releases")
                finally:
                    root.destroy()
            if os.getenv("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as report:
                    report.write("- All Windows checks completed (GUI, rename, JPG, CBZ, CBR, PDF, PNG, safe replacement and update URL)\n")


if __name__ == "__main__":
    smoke()
