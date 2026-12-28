import os
from queue import Empty, Queue
from threading import Thread
import preferences
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinterdnd2 import DND_FILES, TkinterDnD

BOOKS = (".cbz", ".cbr", ".pdf")
IMAGES = ("jpg", "jpeg", "png", "bmp", "gif", "webp", "tiff", "tif", "ico")

MODE_RENAME  = "Rename extension only"
MODE_CHANGE  = "Change file format"
MODE_CONVERT = "Convert (CBZ/CBR → PDF)"

PRESET_EXTS = ["jpg", "png", "pdf", "docx", "txt", "mp3", *IMAGES[2:], "Custom..."]

# --- Right Hand Side Github, Updates, and About Content --- 
APP_VERSION = "v0.3.1"
GITHUB_REPO = "https://github.com/ED-System-Labs/pConvert"
GITHUB_RELEASES = GITHUB_REPO + "/releases"

class FileExtensionConverterApp:
    
    def show_about(self):
        return preferences.about(self, APP_VERSION, GITHUB_REPO, GITHUB_RELEASES)

    def show_settings(self):
        return preferences.settings(self, PRESET_EXTS[:-1])

    def drop_files(self, event):
        self.add_paths(self.root.tk.splitlist(event.data))
        return "copy"

    def open_reader(self):
        if self.busy:
            return
        from book_reader import ComicReaderApp
        window = tk.Toplevel(self.root)
        reader = ComicReaderApp(window)
        reader.load_files([p for p in self.file_paths if p.lower().endswith(BOOKS)])
        window.grab_set()
        self.root.wait_window(window)

    def __init__(self, root, settings_path=preferences.SETTINGS):
        self.root = root
        self.settings_path = settings_path
        self.prefs = preferences.load(settings_path, PRESET_EXTS[:-1])
        self.native_theme = ttk.Style(root).theme_use()
        self.native_bg = root.cget("background")
        self.root.title("pConvert: File Extension Converter")
        self.root.geometry("820x540")
        self.file_paths = []
        self.busy = False
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.drop_target_register(DND_FILES)
        root.dnd_bind("<<Drop>>", self.drop_files)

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
     
        ttk.Button(control_frame, text="Reader", command=self.open_reader).pack(side=tk.LEFT, padx=5)
        utility_frame = ttk.Frame(control_frame)
        utility_frame.pack(side=tk.RIGHT)

        ttk.Button(utility_frame, text="Settings", command=self.show_settings).pack(side=tk.LEFT, padx=2)
        ttk.Button(utility_frame, text="About", command=self.show_about).pack(side=tk.LEFT, padx=2)

        # ---- File list ----
        list_frame = ttk.Frame(root, padding=(10, 0))
        list_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(list_frame, text="Files to convert (drop files here):").pack(anchor="w")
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
        self.dropdown_var = tk.StringVar(value=self.prefs["format"])
        self.dropdown = ttk.Combobox(bottom_frame, textvariable=self.dropdown_var,
                                     values=PRESET_EXTS, width=10, state="readonly")
        self.dropdown.bind("<<ComboboxSelected>>", self._on_dropdown)

        # Custom entry — MODE_CHANGE + Custom...
        self.custom_var = tk.StringVar(value="")
        self.custom_entry = ttk.Entry(bottom_frame, textvariable=self.custom_var, width=10)

        # Locked pdf label — MODE_CONVERT
        self.pdf_label = ttk.Label(bottom_frame, text="pdf", style="Hint.TLabel")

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
        self.note_label = ttk.Label(bottom_frame, text="", style="Hint.TLabel")
        self.note_label.grid(row=2, column=0, columnspan=5, sticky="w", pady=4)

        # Row 3: progress bar + status (hidden until a run starts)
        self.progress_frame = ttk.Frame(root, padding=(10, 0, 10, 10))
        self.progress_bar = ttk.Progressbar(self.progress_frame, orient="horizontal",
                                            mode="determinate", length=400)
        self.progress_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.progress_status = ttk.Label(self.progress_frame, text="", width=34, anchor="w")
        self.progress_status.pack(side=tk.LEFT, padx=(10, 0))
        # not packed yet — shown only during a run

        self.native_list = {k: self.file_listbox.cget(k) for k in
                            ("background", "foreground", "selectbackground", "selectforeground", "highlightbackground")}
        preferences.apply_theme(self, self.prefs)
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
                text="Deletes the source after successful conversion. Existing destinations are skipped.")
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
        if self.busy:
            return
        ftypes = ([("Comic archives", "*.cbz *.cbr"), ("All files", "*.*")]
                  if self.mode_var.get() == MODE_CONVERT
                  else [("All files", "*.*")])
        paths = filedialog.askopenfilenames(title="Select files", filetypes=ftypes)
        self.add_paths(paths)

    def add_paths(self, paths):
        if self.busy:
            return
        known = set(self.file_paths)
        for p in paths:
            if os.path.isfile(p) and p not in known:
                known.add(p)
                self.file_paths.append(p)
                self.file_listbox.insert(tk.END, os.path.basename(p))

    def remove_selected(self):
        if self.busy:
            return
        for i in reversed(self.file_listbox.curselection()):
            self.file_listbox.delete(i)
            del self.file_paths[i]

    def clear_files(self):
        if self.busy:
            return
        self.file_listbox.delete(0, tk.END)
        self.file_paths.clear()

    # ------------------------------------------------------------------
    def close(self):
        if self.busy:
            messagebox.showinfo("Working", "Please wait for the current batch to finish.")
        else:
            self.root.destroy()

    def run(self):
        if self.busy:
            return
        if not self.file_paths:
            return messagebox.showwarning("No files", "Please add some files first.")
        mode = self.mode_var.get()
        ext = self._get_target_ext()
        if not ext:
            return messagebox.showerror("Invalid extension", "Please enter a target extension.")
        rename = mode == MODE_RENAME
        choice = self.convert_replace_var if mode == MODE_CONVERT else self.replace_var
        replace = not rename and choice.get() == "replace"
        if replace and not messagebox.askyesno("Replace originals?",
                "Successful conversions delete the original files. Some formats lose detail, "
                "formatting or animation. Continue?"):
            return

        paths = tuple(self.file_paths)
        events = Queue()
        self.busy = True
        self.action_btn.config(state="disabled")
        self.progress_frame.pack(fill=tk.X)
        self.progress_bar.config(mode="determinate", maximum=len(paths), value=0)

        def worker():
            from formats import convert
            failures = []
            for i, path in enumerate(paths):
                name = os.path.basename(path)
                events.put((i, len(paths), name))
                try:
                    convert(path, ext, replace, rename)
                except Exception as error:
                    failures.append((path, f"{name}: {error}"))
                events.put((i + 1, len(paths), name))
            events.put(failures)

        def poll():
            try:
                while True:
                    event = events.get_nowait()
                    if isinstance(event, list):
                        break
                    completed, total, name = event
                    self.progress_bar.config(value=completed)
                    self.progress_status.config(text=f"{completed}/{total} done   {name}")
            except Empty:
                self.root.after(50, poll)
                return
            self.progress_frame.pack_forget()
            self.action_btn.config(state="normal")
            self.busy = False
            self.clear_files()
            self.add_paths(paths if self.prefs["keep"] else (path for path, _ in event))
            msg = f"Completed {len(paths) - len(event)} of {len(paths)}."
            if event:
                msg += "\n\n" + "\n".join(error for _, error in event[:10])
            messagebox.showinfo("Results", msg)

        Thread(target=worker, daemon=True).start()
        poll()


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--self-test"]:
        from test_pconvert import smoke
        smoke()
    else:
        root = TkinterDnD.Tk()
        app = FileExtensionConverterApp(root)
        root.mainloop()
