import os
import io
import zipfile
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import webbrowser
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


@contextmanager
def staged_output(source, destination, replace):
    """Publish all outputs before removing the input. Never overwrite an existing file."""
    destination = Path(destination).absolute()
    with TemporaryDirectory(dir=destination.parent) as folder:
        yield str(Path(folder) / destination.name)
        staged = list(Path(folder).iterdir())
        if not staged or any(not p.stat().st_size for p in staged):
            raise ValueError("No output produced.")
        published = []
        try:
            for item in staged:
                target = destination.parent / item.name
                if os.name == "nt":
                    os.rename(item, target)  # Windows refuses an existing destination.
                else:
                    os.link(item, target)    # Same no-overwrite behavior on POSIX.
                published.append(target)
        except Exception:
            for target in published:
                target.unlink(missing_ok=True)
            raise
    if replace:
        os.remove(source)


def cbz_to_pdf(src_path, dst_path):
    """CBZ (zip-based comic archive) -> PDF."""
    try:
        from PIL import Image
        import img2pdf
    except ImportError:
        raise ImportError("pip install pillow img2pdf")

    with zipfile.ZipFile(src_path, 'r') as z:
        names = sorted(n for n in z.namelist()
                       if n.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.bmp')))
        if not names:
            raise ValueError("No images found inside archive.")
        pages = []
        for name in names:
            data = z.read(name)
            img = Image.open(io.BytesIO(data)).convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format="JPEG")
            pages.append(buf.getvalue())

    with open(dst_path, "wb") as f:
        f.write(img2pdf.convert(pages))


def cbr_to_pdf(src_path, dst_path):
    """CBR (RAR-based comic archive) -> PDF. Needs rarfile + unrar binary."""
    try:
        from PIL import Image
        import img2pdf
    except ImportError:
        raise ImportError("pip install pillow img2pdf")
    try:
        import rarfile
    except ImportError:
        raise ImportError("pip install rarfile  (also needs: conda install -c conda-forge unrar)")

    try:
        with rarfile.RarFile(src_path) as rf:
            names = sorted(n for n in rf.namelist()
                           if n.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.bmp')))
            if not names:
                raise ValueError("No images found inside archive.")
            pages = []
            for name in names:
                data = rf.read(name)
                img = Image.open(io.BytesIO(data)).convert("RGB")
                buf = io.BytesIO()
                img.save(buf, format="JPEG")
                pages.append(buf.getvalue())
    except rarfile.RarCannotExec:
        raise RuntimeError("unrar tool not found — run: conda install -c conda-forge unrar")

    with open(dst_path, "wb") as f:
        f.write(img2pdf.convert(pages))


def pdf_to_images(src_path, dst_root, fmt, ext):
    """Render each page of a PDF to a real image file.
    Single-page PDF -> one file named exactly dst_root.ext
    Multi-page PDF  -> dst_root_p1.ext, dst_root_p2.ext, ...
    Returns the list of file paths written.
    """
    try:
        import fitz  # PyMuPDF
    except ImportError:
        raise ImportError("pip install pymupdf")

    written = []
    doc = fitz.open(src_path)
    try:
        page_count = len(doc)
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=200)
            if page_count == 1:
                out_path = f"{dst_root}.{ext}"
            else:
                out_path = f"{dst_root}_p{i + 1}.{ext}"
            pix.save(out_path)
            written.append(out_path)
    finally:
        doc.close()
    return written


CONVERTERS = {
    ("cbz", "pdf"): cbz_to_pdf,
    ("cbr", "pdf"): cbr_to_pdf,
}

MODE_RENAME  = "Rename extension only"
MODE_CHANGE  = "Change file format"
MODE_CONVERT = "Convert (CBZ/CBR → PDF)"

PRESET_EXTS = ["jpg", "png", "pdf", "Custom..."]

# --- Right Hand Side Github, Updates, and About Content --- 
APP_VERSION = "v0.2.7"
GITHUB_REPO = "https://github.com/ED-System-Labs/pconvert"
GITHUB_RELEASES = GITHUB_REPO + "/releases"

FMT_MAP = {
    "jpg": "JPEG", "jpeg": "JPEG", "png": "PNG",
    "bmp": "BMP", "gif": "GIF", "webp": "WEBP", "tiff": "TIFF"
}


class FileExtensionConverterApp:
    
    def open_github(self):
        webbrowser.open(GITHUB_REPO)
        
    def open_updates(self):
        webbrowser.open(GITHUB_RELEASES)
    def show_about(self):
         messagebox.showinfo(
             "About",
             (
                 f"pConvert\n" 
                 f"Version {APP_VERSION}\n\n"
                 f"The Bulk File Extension Converter\n"
                 "No automatic update checks\n\n"
                 "Use 'Check Updates' to view releases"
            )
        )
         
    def __init__(self, root):
        self.root = root
        self.root.title("pConvert: File Extension Converter")
        self.root.geometry("700x540")
        self.file_paths = []

        # ---- Mode toggle ----
        mode_frame = ttk.LabelFrame(root, text="Mode", padding=8)
        mode_frame.pack(fill=tk.X, padx=10, pady=(10, 0))

        self.mode_var = tk.StringVar(value=MODE_RENAME)
        for mode in (MODE_RENAME, MODE_CHANGE, MODE_CONVERT):
            ttk.Radiobutton(mode_frame, text=mode, variable=self.mode_var,
                            value=mode, command=self._on_mode).pack(side=tk.LEFT, padx=(0, 16))

        # --- File controls ---
        control_frame = ttk.Frame(root, padding=10)
        control_frame.pack(fill=tk.X)

        ttk.Button(control_frame, text="Add Files",       command=self.add_files).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(control_frame, text="Remove Selected", command=self.remove_selected).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="Clear List",      command=self.clear_files).pack(side=tk.LEFT, padx=5)
     
        # --- Right-side utility buttons ---
        utility_frame = ttk.Frame(root)
        utility_frame.place(relx=0.985, y=20, anchor="ne")
         
        ttk.Button(utility_frame, text="Github", width=16, command=self.open_github).pack(pady=2)
        ttk.Button(utility_frame, text="Check Updates", width=16, command=self.open_updates).pack(pady=2)
        ttk.Button(utility_frame, text=f"About ({APP_VERSION})", width=16, command=self.show_about).pack(pady=2)    
     
        
        # ---- File list ----
        list_frame = ttk.Frame(root, padding=(10, 0))
        list_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(list_frame, text="Files to convert:").pack(anchor="w")
        self.file_listbox = tk.Listbox(list_frame, selectmode=tk.EXTENDED)
        self.file_listbox.pack(fill=tk.BOTH, expand=True, pady=5)

        scrollbar = ttk.Scrollbar(self.file_listbox, orient=tk.VERTICAL, command=self.file_listbox.yview)
        self.file_listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # ---- Bottom frame — mirrors original layout ----
        bottom_frame = ttk.Frame(root, padding=10)
        bottom_frame.pack(fill=tk.X)

        # Row 1: extension/format controls  (always visible, content swaps per mode)
        self.ext_label = ttk.Label(bottom_frame, text="New extension (without dot):")
        self.ext_label.grid(row=0, column=0, sticky="w")

        # Dropdown — shared by MODE_RENAME and MODE_CHANGE
        self.dropdown_var = tk.StringVar(value="jpg")
        self.dropdown = ttk.Combobox(bottom_frame, textvariable=self.dropdown_var,
                                     values=PRESET_EXTS, width=10, state="readonly")
        self.dropdown.bind("<<ComboboxSelected>>", self._on_dropdown)

        # Custom entry — MODE_CHANGE + Custom...
        self.custom_var = tk.StringVar(value="")
        self.custom_entry = ttk.Entry(bottom_frame, textvariable=self.custom_var, width=10)

        # Locked pdf label — MODE_CONVERT
        self.pdf_label = ttk.Label(bottom_frame, text="pdf", foreground="gray")

        # Action button always col 3
        self.action_btn = ttk.Button(bottom_frame, text="Convert / Rename", command=self.run)
        self.action_btn.grid(row=0, column=3, padx=(10, 0))

        # Row 2: replace/copy toggle — MODE_CHANGE
        self.replace_var = tk.StringVar(value="copy")
        self.replace_frame = ttk.Frame(bottom_frame)
        ttk.Label(self.replace_frame, text="Output:").pack(side=tk.LEFT)
        ttk.Radiobutton(self.replace_frame, text="Create copy  (keep original)",
                        variable=self.replace_var, value="copy",
                        command=self._on_change_replace_change).pack(side=tk.LEFT, padx=(6, 14))
        ttk.Radiobutton(self.replace_frame, text="Replace original",
                        variable=self.replace_var, value="replace",
                        command=self._on_change_replace_change).pack(side=tk.LEFT)

        # Row 2: replace/copy toggle — MODE_CONVERT (separate variable, own setting)
        self.convert_replace_var = tk.StringVar(value="copy")
        self.convert_replace_frame = ttk.Frame(bottom_frame)
        ttk.Label(self.convert_replace_frame, text="Output:").pack(side=tk.LEFT)
        ttk.Radiobutton(self.convert_replace_frame, text="Create copy  (keep original CBZ/CBR)",
                        variable=self.convert_replace_var, value="copy",
                        command=self._on_convert_replace_change).pack(side=tk.LEFT, padx=(6, 14))
        ttk.Radiobutton(self.convert_replace_frame, text="Replace original (delete CBZ/CBR after conversion)",
                        variable=self.convert_replace_var, value="replace",
                        command=self._on_convert_replace_change).pack(side=tk.LEFT)

        # Note label row 1 col 4
        self.note_label = ttk.Label(bottom_frame, text="", foreground="gray")
        self.note_label.grid(row=0, column=4, padx=(18, 0), sticky="w")

        # Row 3: progress bar + status (hidden until a run starts)
        self.progress_frame = ttk.Frame(root, padding=(10, 0, 10, 10))
        self.progress_bar = ttk.Progressbar(self.progress_frame, orient="horizontal",
                                            mode="determinate", length=400)
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_status = ttk.Label(self.progress_frame, text="", width=28, anchor="w")
        self.progress_status.pack(side=tk.LEFT, padx=(10, 0))
        # not packed yet — shown only during a run

        self._on_mode()

    # ------------------------------------------------------------------
    def _on_mode(self):
        mode = self.mode_var.get()

        # Hide everything variable first
        self.dropdown.grid_forget()
        self.custom_entry.grid_forget()
        self.pdf_label.grid_forget()
        self.replace_frame.grid_forget()
        self.convert_replace_frame.grid_forget()

        if mode == MODE_RENAME:
            self.ext_label.config(text="New extension (without dot):")
            self.dropdown.grid(row=0, column=1, padx=(5, 4))
            if self.dropdown_var.get() == "Custom...":
                self.custom_entry.grid(row=0, column=2, padx=(0, 20))
            self.note_label.config(text="Note: Only files with NO extension will be changed.")
            self.action_btn.config(text="Convert / Rename")

        elif mode == MODE_CHANGE:
            self.ext_label.config(text="New extension (without dot):")
            self.dropdown.grid(row=0, column=1, padx=(5, 4))
            if self.dropdown_var.get() == "Custom...":
                self.custom_entry.grid(row=0, column=2, padx=(0, 20))
            self.replace_frame.grid(row=1, column=0, columnspan=5, sticky="w", pady=(6, 0))
            self._on_change_replace_change()
            self.action_btn.config(text="Convert / Rename")

        else:  # MODE_CONVERT
            self.ext_label.config(text="Output format:")
            self.pdf_label.grid(row=0, column=1, padx=(5, 4), sticky="w")
            self.convert_replace_frame.grid(row=1, column=0, columnspan=5, sticky="w", pady=(6, 0))
            self._on_convert_replace_change()
            self.action_btn.config(text="Convert")

    def _on_convert_replace_change(self):
        if self.convert_replace_var.get() == "replace":
            self.note_label.config(
                text="Original CBZ/CBR is deleted once its PDF is saved successfully.")
        else:
            self.note_label.config(
                text="Saves PDF next to each source file, same name; original CBZ/CBR is kept.")

    def _on_change_replace_change(self):
        if self.replace_var.get() == "replace":
            self.note_label.config(
                text="Original file is overwritten with the new format.")
        else:
            self.note_label.config(
                text="Saves a new file next to the original; original is kept.")

    def _on_dropdown(self, event=None):
        if self.dropdown_var.get() == "Custom...":
            self.custom_entry.grid(row=0, column=2, padx=(0, 20))
            self.custom_var.set("")
            self.custom_entry.focus()
        else:
            self.custom_entry.grid_forget()

    def _get_target_ext(self):
        mode = self.mode_var.get()
        if mode == MODE_CONVERT:
            return "pdf"
        # MODE_RENAME and MODE_CHANGE both now use the dropdown
        val = self.dropdown_var.get()
        if val == "Custom...":
            return self.custom_var.get().strip().lstrip(".")
        return val

    # ------------------------------------------------------------------
    def add_files(self):
        ftypes = ([("Comic archives", "*.cbz *.cbr"), ("All files", "*.*")]
                  if self.mode_var.get() == MODE_CONVERT
                  else [("All files", "*.*")])
        paths = filedialog.askopenfilenames(title="Select files", filetypes=ftypes)
        for p in paths:
            if p not in self.file_paths:
                self.file_paths.append(p)
                self.file_listbox.insert(tk.END, os.path.basename(p))

    def remove_selected(self):
        for i in reversed(self.file_listbox.curselection()):
            self.file_listbox.delete(i)
            del self.file_paths[i]

    def clear_files(self):
        self.file_listbox.delete(0, tk.END)
        self.file_paths.clear()

    # ------------------------------------------------------------------
    def _progress_start(self, total):
        self.progress_frame.pack(fill=tk.X, before=None)
        self.progress_bar.config(maximum=total, value=0)
        self.progress_status.config(text=f"Starting… (0/{total})")
        self.action_btn.config(state="disabled")
        self.root.update_idletasks()

    def _progress_update(self, current, total, filename):
        self.progress_bar.config(value=current)
        self.progress_status.config(text=f"{filename}  ({current}/{total})")
        self.root.update_idletasks()

    def _progress_end(self):
        self.progress_frame.pack_forget()
        self.action_btn.config(state="normal")

    # ------------------------------------------------------------------
    def run(self):
        mode = self.mode_var.get()
        if mode == MODE_CONVERT:
            self._run_conversion()
        elif mode == MODE_CHANGE:
            self._run_change()
        else:
            self._run_rename()

    def _run_conversion(self):
        if not self.file_paths:
            messagebox.showwarning("No files", "Please add some files first.")
            return
        replace = self.convert_replace_var.get() == "replace"
        total = len(self.file_paths)
        self._progress_start(total)

        ok, fail = 0, []
        for i, path in enumerate(self.file_paths, start=1):
            self._progress_update(i, total, os.path.basename(path))
            src_ext = os.path.splitext(path)[1].lstrip(".").lower()
            dst_path = os.path.splitext(path)[0] + ".pdf"
            fn = CONVERTERS.get((src_ext, "pdf"))
            if fn is None:
                fail.append(f"{os.path.basename(path)}: no converter for .{src_ext} → .pdf")
                continue
            if os.path.exists(dst_path):
                fail.append(f"Already exists: {os.path.basename(dst_path)}")
                continue
            try:
                with staged_output(path, dst_path, replace) as staged:
                    fn(path, staged)
                ok += 1
            except Exception as e:
                fail.append(f"{os.path.basename(path)}: {e}")

        self._progress_end()
        msg = f"Done!\nConverted {ok} file(s)."
        if fail:
            msg += "\n\nIssues:\n" + "\n".join(fail[:10])
        messagebox.showinfo("Results", msg)
        self.clear_files()

    def _run_change(self):
        if not self.file_paths:
            messagebox.showwarning("No files", "Please add some files first.")
            return
        ext = self._get_target_ext()
        if not ext.isalnum():
            messagebox.showerror("Invalid extension", "Use letters and numbers only.")
            return
        try:
            from PIL import Image
        except ImportError:
            messagebox.showerror("Missing package", "pip install pillow")
            return

        fmt = FMT_MAP.get(ext.lower(), ext.upper())
        replace = self.replace_var.get() == "replace"
        ok, fail = 0, []
        total = len(self.file_paths)
        self._progress_start(total)

        for i, path in enumerate(self.file_paths, start=1):
            self._progress_update(i, total, os.path.basename(path))
            src_ext = os.path.splitext(path)[1].lstrip(".").lower()
            root_p = os.path.splitext(path)[0]
            dst_path = root_p + "." + ext

            if src_ext == ext.lower():
                fail.append(f"{os.path.basename(path)}: already a .{ext} file, nothing to do")
                continue
            try:
                with staged_output(path, dst_path, replace) as staged:
                    if src_ext == "pdf":
                        pdf_to_images(path, os.path.splitext(staged)[0], fmt, ext)
                    else:
                        with Image.open(path) as img:
                            if fmt == "JPEG" and img.mode in ("RGBA", "P"):
                                img = img.convert("RGB")
                            img.save(staged, format=fmt)
                ok += 1
            except Exception as e:
                fail.append(f"{os.path.basename(path)}: {e}")

        self._progress_end()
        msg = f"Done!\nConverted {ok} file(s)."
        if fail:
            msg += "\n\nIssues:\n" + "\n".join(fail[:10])
        messagebox.showinfo("Results", msg)
        self.clear_files()

    def _run_rename(self):
        if not self.file_paths:
            messagebox.showwarning("No files", "Please add some files first.")
            return
        ext = self._get_target_ext()
        if not ext:
            messagebox.showerror("Invalid extension", "Please enter a valid extension.")
            return
        converted, skipped, errors = 0, 0, []
        for path in self.file_paths:
            root_p, current_ext = os.path.splitext(path)
            if current_ext:
                skipped += 1
                continue
            new_path = f"{root_p}.{ext}"
            if os.path.exists(new_path):
                errors.append(f"Already exists: {os.path.basename(new_path)}")
                continue
            try:
                os.rename(path, new_path)
                converted += 1
            except OSError as e:
                errors.append(f"{os.path.basename(path)}: {e}")
        msg = f"Done!\nRenamed {converted} file(s)."
        if skipped:
            msg += f"\nSkipped {skipped} file(s) that already had an extension."
        if errors:
            msg += "\n\nIssues:\n" + "\n".join(errors[:10])
        messagebox.showinfo("Results", msg)
        self.clear_files()


if __name__ == "__main__":
    root = tk.Tk()
    app = FileExtensionConverterApp(root)
    root.mainloop()
