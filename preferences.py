"""Local preferences and secondary windows for pConvert."""
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
import webbrowser

THEMES = ("Original (OG)", "Light", "Dark")
ACCENTS = {"Blue": "#2563eb", "Purple": "#7845cb", "Teal": "#08786c", "Rose": "#be315d"}
DEFAULTS = {"theme": THEMES[0], "accent": "Blue", "format": "jpg", "keep": False}


def window_position(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        pos = data.get("settings_position")
        if isinstance(pos, list) and len(pos) == 2 and all(type(v) is int for v in pos):
            return pos
    except (OSError, ValueError, AttributeError):
        pass
    return None
SETTINGS = Path(os.getenv("APPDATA") or Path.home() / ".config") / "pConvert" / "settings.json"


def load(path, formats):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return DEFAULTS.copy()
    choices = (THEMES, tuple(ACCENTS), formats, (True, False))
    return {key: data[key] if isinstance(data, dict) and type(data.get(key)) is type(default)
            and data[key] in valid else default
            for (key, default), valid in zip(DEFAULTS.items(), choices)}


def apply_theme(app, values):
    style = ttk.Style(app.root)
    theme = values["theme"]
    accent = ACCENTS[values["accent"]]
    dark = theme == "Dark"
    bg, field, fg, edge, hover = (
        ("#18202c", "#101722", "#edf2fa", "#435168", "#303d52") if dark else
        ("#f3f6fa", "#ffffff", "#172238", "#ced7e4", "#e3eaf5"))
    if theme == THEMES[0]:
        style.theme_use(app.native_theme)
        app.file_listbox.configure(**app.native_list)
        bg = app.native_bg
    else:
        style.theme_use("clam")
        style.configure(".", background=bg, foreground=fg, fieldbackground=field,
                        bordercolor=edge, darkcolor=edge, lightcolor=edge,
                        troughcolor=field, arrowcolor=fg, insertcolor=fg,
                        selectbackground=accent, selectforeground="white")
        style.map(".", background=[("active", hover)], foreground=[("disabled", "#8593a7")])
        style.map("TCombobox", fieldbackground=[("readonly", field)],
                  foreground=[("readonly", fg)], background=[("active", hover)])
        style.map("TButton", background=[("pressed", edge), ("active", hover)])
        style.map("TNotebook.Tab", background=[("selected", field), ("active", hover)],
                  foreground=[("selected", fg)])
        for name in ("TCheckbutton", "TRadiobutton"):
            style.map(name, indicatorbackground=[("selected", accent), ("!selected", field)],
                      indicatorforeground=[("selected", "white")])
        style.configure("Horizontal.TProgressbar", background=accent)
        app.file_listbox.configure(background=field, foreground=fg, selectbackground=accent,
                                   selectforeground="white", highlightbackground=edge)
    app.root.configure(background=bg)
    style.configure("Hint.TLabel", foreground="#b2c0d4" if dark else "#536071")
    style.configure("Section.TLabel", font=("Segoe UI", 10, "bold"))
    style.configure("Title.TLabel", font=("Segoe UI", 17, "bold"))
    # The combobox popup is a classic Tk listbox, separate from its ttk field.
    for key in ("background", "foreground", "selectbackground", "selectforeground"):
        app.root.option_add("*TCombobox*Listbox." + key, app.file_listbox.cget(key))
    pop = app.root.tk.call("ttk::combobox::PopdownWindow", app.dropdown)
    for key in ("background", "foreground", "selectbackground", "selectforeground"):
        app.root.tk.call(str(pop) + ".f.l", "configure", "-" + key, app.file_listbox.cget(key))


def dialog(app, title, heading, subtitle):
    win = tk.Toplevel(app.root)
    win.title(title)
    win.transient(app.root)
    win.resizable(False, False)
    tk.Frame(win, height=4, background=ACCENTS[app.prefs["accent"]]).pack(fill="x")
    body = ttk.Frame(win, padding=(22, 15, 22, 18))
    body.pack(fill="both", expand=True)
    ttk.Label(body, text=heading, style="Title.TLabel").pack(anchor="w")
    ttk.Label(body, text=subtitle, style="Hint.TLabel").pack(anchor="w", pady=(2, 14))
    win.bind("<Escape>", lambda _: win.destroy())
    win.grab_set()
    return win, body


def about(app, version, repo, releases):
    win, body = dialog(app, "About pConvert", "pConvert   " + version,
                       "Convert files and read comics locally. Your files stay on your device.")
    rows = (
        ("Rename", "Add an extension to a file that has none. The contents stay the same."),
        ("Images", "JPG, PNG, BMP, GIF, WebP, TIFF and ICO. Export to PDF or DOCX. "
                   "Animated images use the first frame."),
        ("Documents", "PDF pages become separate images or pictures in a DOCX. "
                      "DOCX exports to TXT or PDF with possible layout changes. UTF-8 TXT imports to DOCX."),
        ("Comics", "Convert unencrypted CBZ and CBR files to PDF. Open all three formats in Reader."),
        ("Audio", "Extract the audio track from an MP4 into an MP3."))
    for label, detail in rows:
        row = ttk.Frame(body)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, width=13, style="Section.TLabel").pack(side="left", anchor="n")
        ttk.Label(row, text=detail, wraplength="285p", justify="left").pack(side="left")
    ttk.Separator(body).pack(fill="x", pady=14)
    ttk.Label(body, text="Updates are checked manually on GitHub.", style="Hint.TLabel").pack(
        anchor="w", pady=(0, 8))

    def visit(url):
        if messagebox.askyesno("Open browser?", f"Open this page in your default browser?\n\n{url}",
                               parent=win, default="no"):
            try:
                if webbrowser.open(url):
                    return
            except (OSError, webbrowser.Error):
                pass
            messagebox.showerror("Browser unavailable", f"Could not open {url}", parent=win)

    ttk.Button(body, text="GitHub", command=lambda: visit(repo)).pack(side="left")
    ttk.Button(body, text="Check Updates", command=lambda: visit(releases)).pack(side="left", padx=8)
    ttk.Button(body, text="Close", command=win.destroy).pack(side="right")
    return win


def settings(app, formats):
    win, body = dialog(app, "Settings", "Settings", "Preferences are saved on this device.")
    tabs = ttk.Notebook(body)
    tabs.pack(fill="x", pady=(0, 16))
    appearance, behavior = [ttk.Frame(tabs, padding=16) for _ in range(2)]
    tabs.add(appearance, text="  Appearance  ")
    tabs.add(behavior, text="  Conversions  ")
    variables = {key: (tk.BooleanVar if isinstance(value, bool) else tk.StringVar)(win, value)
                 for key, value in app.prefs.items()}
    ttk.Label(appearance, text="Theme", style="Section.TLabel").pack(anchor="w")
    for label, key, choices in (("Theme", "theme", THEMES), ("Accent color", "accent", ACCENTS)):
        if key == "accent":
            ttk.Label(appearance, text=label, style="Section.TLabel").pack(anchor="w", pady=(12, 0))
        row = ttk.Frame(appearance)
        row.pack(anchor="w", pady=6)
        for choice in choices:
            ttk.Radiobutton(row, text=choice, variable=variables[key], value=choice).pack(
                side="left", padx=(0, 12))
    stripe = tk.Frame(appearance, height=5)
    stripe.pack(fill="x", pady=4)
    def preview(*_):
        stripe.configure(background=ACCENTS[variables["accent"].get()])
    variables["accent"].trace_add("write", preview)
    preview()
    ttk.Label(appearance, text="Original keeps the native controls. Light and Dark also tint selections.",
              style="Hint.TLabel", wraplength="270p").pack(anchor="w", pady=4)
    ttk.Label(behavior, text="Starting extension", style="Section.TLabel").pack(anchor="w")
    ttk.Combobox(behavior, values=formats, state="readonly", width=14,
                 textvariable=variables["format"]).pack(anchor="w", pady=8)
    ttk.Checkbutton(behavior, text="Keep successful source files in the list",
                    variable=variables["keep"]).pack(anchor="w", pady=6)
    ttk.Label(behavior, text="Failed files always stay in the list for retry.",
              style="Hint.TLabel").pack(anchor="w")

    def restore():
        for key, value in DEFAULTS.items():
            variables[key].set(value)

    def save(close=False):
        values = {key: var.get() for key, var in variables.items()}
        path = app.settings_path
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp")
            saved = {**values, "settings_position": [win.winfo_x(), win.winfo_y()]}
            temp.write_text(json.dumps(saved, indent=2), encoding="utf-8")
            temp.replace(path)
        except OSError:
            return messagebox.showerror("Settings", "Unable to save preferences.", parent=win)
        if values["format"] != app.prefs["format"] and not app.busy:
            app.dropdown_var.set(values["format"])
            app._on_mode()
        app.prefs = values
        apply_theme(app, values)
        if close:
            win.destroy()

    def close_settings():
        path = app.settings_path
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(saved, dict):
                    saved = app.prefs.copy()
            except (OSError, ValueError):
                saved = app.prefs.copy()
            saved["settings_position"] = [win.winfo_x(), win.winfo_y()]
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(saved, indent=2), encoding="utf-8")
            temp.replace(path)
        except OSError:
            pass
        win.destroy()

    win.protocol("WM_DELETE_WINDOW", close_settings)
    win.bind("<Escape>", lambda _: close_settings())
    ttk.Button(body, text="Restore defaults", command=restore).pack(side="left")
    ttk.Button(body, text="Save & Close", command=lambda: save(True)).pack(side="right")
    ttk.Button(body, text="Save", command=save).pack(side="right", padx=8)
    ttk.Button(body, text="Close", command=close_settings).pack(side="right", padx=8)
    win.update_idletasks()
    pos = window_position(app.settings_path)
    if pos is None:
        x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - win.winfo_width()) // 2)
        y = app.root.winfo_rooty() + max(0, (app.root.winfo_height() - win.winfo_height()) // 2)
    else:
        x, y = pos
    win.geometry(f"+{x}+{y}")
    return win
