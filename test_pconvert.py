"""Run the same small, generated fixtures in source and in the packaged app."""
from pathlib import Path
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
from zlib import crc32

from docx import Document
from imageio_ffmpeg import get_ffmpeg_exe
from PIL import Image
from formats import convert, pdf, archive_pages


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


def passed(group):
    # A windowed PyInstaller process has no console. Send both runs to Actions.
    if sys.stdout:
        print("PASS", group, flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"- Passed {group}\n")


def check_formats(d, image):
    from formats import IMAGES
    for ext in IMAGES:
        src = d / ("original_" + ext + ".png")
        if ext == "png":
            src = src.with_suffix(".jpg")
        Image.new("RGB", (90, 64), "green").save(src)
        convert(src, ext)
        result = src.with_suffix("." + ext)
        with Image.open(result) as decoded:
            decoded.load()
            assert decoded.format == {"jpg": "JPEG", "tif": "TIFF"}.get(ext, ext.upper())
        convert(result, "pdf")
        with pdf.open(src.with_suffix(".pdf")) as doc:
            assert len(doc) == 1
        page = d / ("page_" + ext + ".pdf")
        page.write_bytes(src.with_suffix(".pdf").read_bytes())
        convert(page, ext)
        with Image.open(page.with_suffix("." + ext)) as rendered:
            rendered.load()
    passed("all image extensions, image to PDF and PDF page exports")
    bad = d / "invalid.cbr"
    bad.write_bytes(b"not an archive")
    broken = d / "broken.mp4"
    broken.write_bytes(b"not a video")
    for path, ext, rename in [(bad, "pdf", False), (broken, "mp3", False),
                              (image, "png", False), (image, "jpg", True),
                              (image, "../out", False), (image, "mp3", False)]:
        original = path.read_bytes()
        try:
            convert(path, ext, replace=True, rename=rename)
        except ValueError:
            assert path.read_bytes() == original
        else:
            raise AssertionError("Invalid input accepted")
    passed("invalid inputs, unsupported conversions and source preservation")


def check_gui(d, image):
    import time
    from types import SimpleNamespace
    from unittest.mock import patch
    import preferences
    from pConvert import (FileExtensionConverterApp, TkinterDnD, tk, ttk,
                          MODE_CHANGE, MODE_CONVERT, GITHUB_REPO, GITHUB_RELEASES)
    from tkinter import messagebox
    from book_reader import ComicReaderApp
    root = TkinterDnD.Tk()
    errors = []
    root.report_callback_exception = lambda typ, value, tb: errors.append(value)
    config = d / "config" / "settings.json"
    app = FileExtensionConverterApp(root, config)
    root.update()

    def descendants(widget):
        for child in widget.winfo_children():
            yield child
            yield from descendants(child)

    def click(parent, text):
        button = next(w for w in descendants(parent) if isinstance(w, (ttk.Button,
                      ttk.Radiobutton, ttk.Checkbutton)) and str(w.cget("text")) == text)
        button.invoke()
        root.update()
        if errors:
            raise errors[0]

    def dialog(text):
        click(root, text)
        return next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))

    def finish():
        limit = time.monotonic() + 15
        while app.busy and time.monotonic() < limit:
            root.update()
            time.sleep(.01)
        assert not app.busy and not app.action_btn.instate(["disabled"])
        assert not app.progress_frame.winfo_manager()
        if errors:
            raise errors[0]

    try:
        assert app.prefs == preferences.DEFAULTS
        with patch("preferences.webbrowser.open", return_value=True) as browser, \
             patch.object(messagebox, "askyesno", side_effect=[False, True, False, True]) as confirm:
            window = dialog("About")
            for name, url in [("GitHub", GITHUB_REPO), ("Check Updates", GITHUB_RELEASES)]:
                browser.reset_mock()
                click(window, name)
                browser.assert_not_called()
                assert url in confirm.call_args.args[1] and confirm.call_args.kwargs["default"] == "no"
                click(window, name)
                browser.assert_called_once_with(url)
            click(window, "Close")
            assert not window.winfo_exists()
        passed("About, both browser destinations and yes/no confirmation paths")
        window = dialog("Settings")
        click(window, "Dark")
        click(window, "Close")
        assert not config.exists() and app.prefs == preferences.DEFAULTS
        for theme, accent in zip(("Light", "Dark", "Light", "Dark"), preferences.ACCENTS):
            window = dialog("Settings")
            click(window, theme)
            click(window, accent)
            tabs = next(w for w in descendants(window) if isinstance(w, ttk.Notebook))
            tabs.select(1)
            combo = next(w for w in descendants(window) if isinstance(w, ttk.Combobox))
            combo.set("png")
            if not app.prefs["keep"]:
                click(window, "Keep successful source files in the list")
            click(window, "Save")
            assert window.winfo_exists()
            click(window, "Close")
            assert app.prefs == preferences.load(config, ["png"]) == {
                "theme": theme, "accent": accent, "format": "png", "keep": True}
            assert app.dropdown_var.get() == "png"
            assert app.file_listbox.cget("selectbackground") == preferences.ACCENTS[accent]
        passed("theme switching, four accents, saving, reloading and cancelling")
        with patch.object(messagebox, "showinfo") as results, \
             patch.object(messagebox, "showwarning") as warning, \
             patch.object(messagebox, "showerror") as error, \
             patch.object(messagebox, "askyesno", return_value=False) as confirm:
            app.run()
            warning.assert_called_once()
            with patch("pConvert.filedialog.askopenfilenames", return_value=[str(image)]):
                click(root, "Add Files")
            raw = d / "custom name"
            raw.write_bytes(b"unchanged")
            app.drop_files(SimpleNamespace(data=root.tk.call("list", str(image), str(raw), str(d))))
            assert app.file_paths == [str(image), str(raw)]
            app.file_listbox.selection_set(0)
            click(root, "Remove Selected")
            assert app.file_paths == [str(raw)]
            app.dropdown_var.set("Custom...")
            app._on_dropdown()
            app.run()
            error.assert_called_once()
            error.reset_mock()
            app.custom_var.set(".abc")
            app.action_btn.invoke()
            finish()
            assert raw.with_suffix(".abc").read_bytes() == b"unchanged"
            passed("picker, drop handler, deduplication, selection, validation and custom rename")
            click(root, MODE_CHANGE)
            app.dropdown_var.set("bmp")
            app._on_dropdown()
            app.add_paths([str(image)])
            app.action_btn.invoke()
            assert app.busy and app.action_btn.instate(["disabled"])
            app.close()
            click(root, "Clear List")
            assert app.file_paths == [str(image)]
            finish()
            assert image.with_suffix(".bmp").exists() and app.file_paths == [str(image)]
            click(root, "Clear List")
            window = dialog("Settings")
            click(window, "Restore defaults")
            click(window, "Save & Close")
            assert app.prefs == preferences.DEFAULTS and app.dropdown_var.get() == "jpg"
            assert ttk.Style(root).theme_use() == app.native_theme
            config.write_text("{bad json")
            assert preferences.load(config, []) == preferences.DEFAULTS
            click(root, MODE_CONVERT)
            copy = d / "remove.cbz"
            copy.write_bytes((d / "book.cbz").read_bytes())
            app.add_paths([str(copy), str(d / "invalid.cbr")])
            app.convert_replace_var.set("replace")
            app.run()
            confirm.assert_called_once()
            assert not app.busy and copy.exists() and not copy.with_suffix(".pdf").exists()
            confirm.return_value = True
            app.action_btn.invoke()
            finish()
            assert not copy.exists() and copy.with_suffix(".pdf").exists()
            assert app.file_paths == [str(d / "invalid.cbr")]
            assert "1 of 2" in results.call_args.args[1]
            click(root, "Clear List")
            assert not app.file_paths
            passed("background jobs, busy controls, restore defaults, replace confirmation and mixed batches")
            reader = ComicReaderApp(tk.Toplevel(root))
            for file in ("comic.cbr", "book.cbz", "book.pdf"):
                reader.load_files([str(d / file)])
                assert reader.photo is not None
                reader.zoom_in()
                assert reader.zoom > 1
                reader.zoom_out()
                reader.next_page()
                assert reader.current_page_index == (0 if file == "comic.cbr" else 1)
                reader.on_mousewheel(SimpleNamespace(delta=120))
                assert reader.current_page_index == 0
                reader.canvas_click(SimpleNamespace(x=reader.canvas.winfo_width()))
                reader.prev_page()
                assert reader.current_page_index == 0 and reader.zoom == 1
            reader.close()
            error.assert_not_called()
            passed("CBR, CBZ and PDF reader, zoom, click, wheel and page navigation")
    finally:
        root.destroy()


def smoke():
    with tempfile.TemporaryDirectory() as folder:
        d = Path(folder)
        image = d / "test image.png"
        Image.new("RGBA", (64, 32), "blue").save(image)
        convert(image, "ico")
        with Image.open(image.with_suffix(".ico")) as ico:
            assert (256, 256) in ico.ico.sizes()
        convert(image, "jpg")
        try:
            convert(image, "jpg", replace=True)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Existing file overwritten")
        assert image.exists()
        convert(image, "docx")
        assert len(Document(image.with_suffix(".docx")).inline_shapes) == 1
        txt = d / "words.txt"
        txt.write_text("Hello pConvert", encoding="utf-8")
        convert(txt, "docx", replace=True)
        assert not txt.exists()
        convert(d / "words.docx", "txt")
        assert txt.read_text() == "Hello pConvert"
        convert(d / "words.docx", "pdf")
        with pdf.open(d / "words.pdf") as doc:
            assert "Hello" in doc[0].get_text()
        raw = d / "extensionless"
        raw.write_bytes((d / "words.docx").read_bytes())
        convert(raw, "docx", rename=True)
        assert not raw.exists() and raw.with_suffix(".docx").exists()

        with zipfile.ZipFile(d / "book.cbz", "w") as z:
            z.write(image, "10.png")
            z.write(image.with_suffix(".jpg"), "2.jpg")
        assert archive_pages(d / "book.cbz")[0].startswith(b"\xff\xd8")
        (d / "comic.cbr").write_bytes(stored_rar(image.read_bytes()))
        for book, pages in (("book.cbz", 2), ("comic.cbr", 1)):
            convert(d / book, "pdf")
            with pdf.open((d / book).with_suffix(".pdf")) as doc:
                assert len(doc) == pages
        convert(d / "book.pdf", "docx")
        assert len(Document(d / "book.docx").inline_shapes) == 2
        conflict = d / "book_p2.png"
        conflict.write_bytes(b"keep")
        try:
            convert(d / "book.pdf", "png", replace=True)
        except FileExistsError:
            pass
        else:
            raise AssertionError("Page collision missed")
        assert conflict.read_bytes() == b"keep" and not (d / "book_p1.png").exists()
        conflict.unlink()
        convert(d / "book.pdf", "png")
        assert conflict.exists() and (d / "book_p1.png").exists()
        clip = d / "clip.mp4"
        subprocess.run([get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i",
                        "anullsrc", "-t", "0.3", "-c:a", "aac", str(clip)], check=True)
        convert(clip, "mp3")
        assert clip.with_suffix(".mp3").stat().st_size > 100
        passed("ICO, JPG, DOCX, TXT, PDF, CBZ, CBR, MP3, rename and collision rollback")
        check_formats(d, image)
        if sys.platform == "win32" or os.getenv("DISPLAY"):
            check_gui(d, image)
            passed("All Windows checks completed")


if __name__ == "__main__":
    smoke()
