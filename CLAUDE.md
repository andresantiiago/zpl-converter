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
```

### CLI Options
- `--dpmm` - Printer density in dots per mm (default: 8)
- `--width` - Label width in inches (default: 4.0)
- `--height` - Label height in inches (default: 6.0)
- `--output` - Output directory (default: `~/Downloads`)
- `--prefix` - Filename prefix for generated PDFs (default: `labels`)
- `--print` - Printer name to auto-print generated PDFs via CUPS `lp` (macOS/Linux; optional)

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

## Dependencies

- `requests==2.32.5` - HTTP client for Labelary API calls

Python 3.13+ is recommended (tested with 3.13.2).
