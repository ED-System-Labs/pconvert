# pConvert

**pConvert** is a lightweight, offline Windows desktop utility for renaming extensionless files, converting supported file formats, and reading comics and PDF documents. Files are processed locally rather than uploaded to an online converter.

**Current experimental version:** v0.3.1 (`0.3` branch). The latest published release may be older until this version is released and merged into `main`.

## Download and run

1. Open [Releases](https://github.com/ED-System-Labs/pconvert/releases) for published downloads, or [Actions](https://github.com/ED-System-Labs/pconvert/actions) for experimental builds.
2. Download the Windows build ZIP and extract `pconvert.exe`.
3. Run `pconvert.exe`. No Python, terminal, or separate converter installation is required for the packaged build.

The standalone executable is built with PyInstaller `--onefile`; first launch may take a few seconds while bundled components are unpacked. Windows may show an unrecognized-app / unknown-publisher warning for unsigned builds. Only run files you trust. No code-signing certificate is currently claimed.

## Features

- **Rename extension only:** Add an extension to files that do not already have one. This does **not** convert their contents.
- **Change file format:** Convert supported files, with the choice to keep the original or delete it **after** a successful conversion.
- **Comic conversion:** Convert CBZ and CBR archives to PDF.
- **Reader:** Open CBZ, CBR and PDF documents inside pConvert; navigate pages and adjust zoom.
- **Batch queue:** Add multiple files through the file picker or drag-and-drop; remove selected entries, clear the list, and see per-batch completion progress.
- **Preferences:** Original (OG), Light and Dark themes; Blue, Purple, Teal and Rose accents; preferred output format; optional retention of successful source files in the queue.
- **Settings window:** Opens centered initially, remembers its position, and provides **Save**, **Save & Close**, and **Close**.
- **About and updates:** Links to the project and release page.

### Supported conversions

| Input | Output | Notes |
| --- | --- | --- |
| Common images (JPG/JPEG, PNG, BMP, GIF, WebP, TIFF/TIF, ICO) | Other supported image formats | Some formats do not preserve animation, transparency, or metadata. |
| Images | PDF | Single-image PDF output. |
| PDF | Image formats | Multipage PDFs produce numbered page images. |
| CBZ, CBR | PDF | Comic archive pages become PDF pages. |
| Images | DOCX | Images embedded in a Word document. |
| PDF | DOCX | Pages embedded as images; not an editable text reconstruction. |
| TXT | DOCX | Text document creation. |
| DOCX | TXT | Formatting is not retained. |
| DOCX | PDF | Layout may differ from Microsoft Word's rendering. |
| MP4 | MP3 | Extracts audio; requires a valid audio stream. |

Not every input/output combination is supported. Changing an extension alone does not make a valid converted file.

## Basic usage

1. Select **Rename extension only**, **Change file format**, or **Convert (CBZ/CBR → PDF)**.
2. Add files using **Add Files** or drag-and-drop.
3. Choose the target format where applicable.
4. For conversion modes, choose **Create copy** (recommended) or **Replace original**.
5. Select **Convert / Rename** (or **Convert**) and wait for the results.

**File safety:** Conversion outputs are staged before publication. Existing destination files are not intentionally overwritten, and replacement deletes the original only after successful output publication. Keep backups of important files, especially when using **Replace original**. Some conversions are inherently lossy.

## Reader

Choose **Reader** from the main window, then use **Open books** inside the reader to choose CBZ, CBR or PDF files. Use the left sidebar to select a loaded file, click the page or use the navigation buttons to move between pages, and use Zoom In/Out to change magnification.

**Known limitations:** The reader currently uses its own dark appearance rather than following the main theme, replacing the loaded list when opening another set of files. Initial page fit and centering may require manual zoom. Improvements are tracked in [GitHub Issues](https://github.com/ED-System-Labs/pconvert/issues).

## Development and testing

The Windows build workflow is in `.github/workflows/build.yml`. It installs pinned Python dependencies and bundled native engines, runs the source test suite, builds a single-file Windows EXE, tests the packaged EXE, and verifies the artifact structure and hash. The build can be started from GitHub Actions. The experimental workflow currently triggers on pushes to `0.3`; update that trigger to `main` as part of retiring the experimental branch.

For local development, use Python 3.12 and install the dependencies from `requirements.txt`. Native archive support for CBR requires the bundled libarchive library in the packaged build. Run `python test_pconvert.py` for the generated-fixture regression suite. The packaged EXE also supports `--self-test` for CI.

A passing automated build does not replace manual testing on real files and different Windows display configurations.

## Project status and roadmap

v0.3.1 includes deferred imports for startup, improved duplicate detection, determinate batch progress, and revised Settings behavior. Further reader usability, theme integration, page fitting, high-DPI sharpness, performance profiling, and Windows signing research are tracked as separate [issues](https://github.com/ED-System-Labs/pconvert/issues).

## License

See [LICENSE](LICENSE).
