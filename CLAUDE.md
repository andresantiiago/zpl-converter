# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Python CLI tool that converts ZPL (Zebra Programming Language) label files to PDF using the [Labelary API](https://api.labelary.com/). It reads `.txt` files containing ZPL commands and outputs PDFs with up to 16 labels per file.

## Commands

### Setup
```bash
pip install -r requirements.txt
```

### Running the Converter
```bash
# Basic usage
python3 zpl_to_pdf.py <input_file.txt>

# With custom label dimensions and density
python3 zpl_to_pdf.py zpl.txt --width 4 --height 2 --dpmm 12

# With custom output directory and filename prefix
python3 zpl_to_pdf.py zpl.txt --output ./etiquetas --prefix pedido_123

# From a ZIP (marketplace export), printing the ready-made PDFs too
python3 zpl_to_pdf.py --zip pedido.zip --print Zebra_ZD220 --print-all
```

### Running Tests
```bash
python3 test_zpl_to_pdf.py
```

### CLI Options
- `input_file` - Path to the `.txt` with ZPL (omit when using `--zip`)
- `--dpmm` - Printer density in dots per mm (default: 8)
- `--width` - Label width in inches (default: 4.0)
- `--height` - Label height in inches (default: 6.0)
- `--output` - Output directory (default: `~/Downloads`)
- `--prefix` - Filename prefix for generated PDFs (default: `labels`)
- `--print` - Printer name to auto-print generated PDFs via CUPS `lp` (macOS/Linux; optional)
- `--zip` - ZIP archive holding the ZPL `.txt` (and optional ready-made `page*.pdf`); mutually exclusive with `input_file`
- `--print-all` - Also print the `page*.pdf` files bundled in the ZIP (requires `--print`)

## Architecture

### Core Flow
1. **Parse** - `parse_zpl_labels()` extracts label blocks delimited by `^XA`/`^XZ` from input text files
2. **Detect** - `detect_label_size()` attempts auto-detection of label dimensions from `^PW` (print width) and `^LL` (label length) ZPL commands
3. **Chunk** - Labels are split into groups of 16 (`MAX_LABELS_PER_PDF`) to avoid overwhelming the API
4. **Convert** - Each chunk is sent to Labelary API via POST request; the API returns a multi-page PDF
5. **Save** - PDFs are written to the output directory with timestamped filenames

### Key Implementation Details

**ZPL Block Parsing**: Labels are extracted using regex `\^XA.*?\^XZ` (DOTALL mode). Each block includes preceding commands (like `~DGR` graphic definitions) to ensure resources travel with their associated labels.

**Image Delete Filtering**: Labels containing only `^ID` (image delete) commands are filtered out since they produce no output and would remove graphics needed by subsequent labels.

**Labelary API Integration**: The PDF endpoint is `POST /v1/printers/{dpmm}dpmm/labels/{width}x{height}/` with the ZPL payload sent as `multipart/form-data`. Omitting the index from the URL returns all labels as a single multi-page PDF.

**Size Calculation**: When auto-detecting, dots are converted to inches using `dots / dpmm / 25.4`.

**ZIP Mode**: `run_zip()` extracts the archive into a `tempfile.TemporaryDirectory` (so extracted files are cleaned up automatically, even on failure) and converts every `.txt` found, skipping those with no ZPL (product lists, `__MACOSX` AppleDouble metadata) instead of aborting. `handle_page_pdfs()` deals with the ready-made `page*.pdf`: printed in place when `--print-all` is set, otherwise copied to `--output`. `find_page_pdfs()` orders them numerically so `page-10` doesn't land between `page-0` and `page-2`.

**Paper Size**: the physical stock is 100x150 mm, defined once as `LABEL_WIDTH_MM`/`LABEL_HEIGHT_MM`; `DEFAULT_WIDTH_IN`/`DEFAULT_HEIGHT_IN` (3.94 x 5.91 in) and `CUPS_MEDIA` (`Custom.100x150mm`) derive from it. Those inches are the `--width`/`--height` defaults and the `detect_label_size()` fallback — the real ZPL files carry no `^PW`/`^LL`, so the fallback is what actually runs. Verified against the API: 3.94x5.91 in returns a PDF measuring exactly 100.0 x 150.0 mm.

**Print Options**: every job gets `-o media={CUPS_MEDIA}` so CUPS never falls back to the queue default. `print_pdf(..., landscape=True, fit=True)` adds `-o orientation-requested=4` and `-o fit-to-page`, used **only** for the ready-made `page*.pdf` — those are A4 landscape sheets (measured 296.7 x 209.9 mm) that must be rotated and scaled onto the label. ZPL labels print portrait and unscaled.

**ZIP Deletion Rule**: a PDF is deleted only if it was printed — converted PDFs when `--print` is set, `page*.pdf` only under `--print-all`. Everything else stays in `--output`. The ZIP itself is removed only after the whole run succeeds, so a failure leaves it in place to retry. `main()` funnels `RuntimeError`/`OSError`/`BadZipFile` into a single `[ERROR] ...` + `exit(1)` instead of a traceback.

## Dependencies

- `requests==2.32.5` - HTTP client for Labelary API calls

Python 3.13+ is recommended (tested with 3.13.2).
