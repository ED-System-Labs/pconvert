"""Windows entry point for the 0.2 series."""
from pathlib import Path
import sys

import rarfile
import pConvert


if __name__ == "__main__":
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        rarfile.BSDTAR_TOOL = str(Path(sys._MEIPASS) / "bsdtar.exe")
        rarfile.tool_setup(unrar=False, unar=False, sevenzip=False, sevenzip2=False)
    if sys.argv[1:] == ["--self-test"]:
        from test_pconvert import smoke
        smoke()
    else:
        root = pConvert.tk.Tk()
        app = pConvert.FileExtensionConverterApp(root)
        root.mainloop()
