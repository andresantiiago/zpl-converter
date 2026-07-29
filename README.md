# ZPL to PDF Converter

🇺🇸 English | [🇧🇷 Português](README.pt.md)

Python tool to convert **ZPL (Zebra Programming Language)** labels into **PDF** documents, using the [Labelary](https://labelary.com/) API.

## Features

- **Automatic Conversion**: Turns `.txt` files containing ZPL code into print-ready PDFs.
- **Smart Splitting**: Generates PDF files with a maximum of 16 labels each (configurable in the code) for better organization.
- **Size Detection**: Attempts to automatically detect label width and height from the `^PW` and `^LL` commands present in the ZPL.
- **Density Support (DPMM)**: Lets you configure the printer density (8 dpmm, 12 dpmm, etc.).
- **File Organization**: Saves PDFs to the Downloads folder by default, with a timestamp in the filename to avoid conflicts.

## Prerequisites

Before you begin, you'll need **Python 3** installed and the `requests` library.
Tested with: Python **3.13.2** and requests **2.32.5**

### Installing dependencies

You can install the required dependencies via pip:

```bash
pip install requests
```

Or, if you're using a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip3 install requests
```

## Usage

To convert a file, just run the script passing the path to the `.txt` file as an argument:

```bash
python3 zpl_to_pdf.py labels.txt
```

### Command Line Options

The script supports several options to customize the output:

| Option | Description | Default |
| :--- | :--- | :--- |
| `input_file` | Path to the `.txt` file with the ZPL codes. | (Required, unless `--zip`) |
| `--dpmm` | Printer density in dots per mm. | `8` |
| `--width` | Label width in inches. | `3.94` (100 mm) |
| `--height` | Label height in inches. | `5.91` (150 mm) |
| `--output` | Output directory for the PDF files. | `~/Downloads` |
| `--prefix` | Prefix for the generated filenames. | `labels` |
| `--print` | Printer name (CUPS, macOS/Linux) to automatically print the PDFs after conversion. | (None) |
| `--zip` | `.zip` archive containing the ZPL `.txt` (and optional ready-made `page*.pdf`). Replaces `input_file`. | (None) |
| `--print-all` | Also print the `page*.pdf` files bundled in the `.zip`. Requires `--print`. | `false` |

### Examples

1. **Simple conversion**:
   ```bash
   python3 zpl_to_pdf.py my_labels.txt
   ```

2. **Setting a specific size and density**:
   ```bash
   python3 zpl_to_pdf.py zpl.txt --width 4 --height 2 --dpmm 12
   ```

3. **Saving to a specific folder**:
   ```bash
   python3 zpl_to_pdf.py zpl.txt --output ./final_labels --prefix order_123
   ```

4. **Straight from a `.zip`** (marketplace export with the ZPL `.txt` inside):
   ```bash
   python3 zpl_to_pdf.py --zip order.zip
   ```

5. **From a `.zip`, printing everything** (the converted labels *and* the ready-made `page*.pdf` in the archive):
   ```bash
   python3 zpl_to_pdf.py --zip order.zip --print Zebra_ZD220 --print-all
   ```

## 📦 ZIP mode

`--zip` extracts the archive, converts every ZPL `.txt` it finds, and pulls out any ready-made `page*.pdf` bundled with it. When everything succeeds, the `.zip` and the extracted files are deleted.

The rule for what survives is simple: **a PDF is only deleted if it was printed.**

- **Without `--print`**: both the converted PDF and the archive's `page*.pdf` stay in `--output`.
- **With `--print`**: the converted PDFs are printed and removed. The archive's `page*.pdf` is only printed (and removed) if you also pass `--print-all`; otherwise it is kept in `--output`.

## 📐 Paper size

Everything targets the same **100 × 150 mm** label stock:

- Labels are generated at `3.94 × 5.91 in` (= 100 × 150 mm), which is what the script asks the Labelary API for. `^PW`/`^LL` in the ZPL still override it when present.
- Every print job carries `-o media=Custom.100x150mm`, so CUPS does not fall back to the queue's default paper.
- The archive's `page*.pdf` is an A4 landscape sheet, so it is printed rotated (`orientation-requested=4`) and scaled down (`fit-to-page`) onto the label. ZPL labels are already label-sized and print portrait, unscaled.

Extra `.txt` files in the archive that contain no ZPL (a product list, macOS `__MACOSX` metadata) are skipped with a notice. If something fails, the `.zip` is kept so you can retry.

## 📲 macOS Shortcut

To make everyday use easier, there's a [Shortcut](https://www.icloud.com/shortcuts/8c12d8d356ee49d68ec75870b2830aa9) that runs the script automatically.

It's recommended to add it to the **Dock/taskbar** — that way you can just drag a `.zpl` file onto the shortcut icon to convert it (and print it, if configured) without opening the terminal.

## ⚙️ How it works

The script reads the input file, extracts label blocks delimited by `^XA` and `^XZ`, and sends them to the public **Labelary** API. It also handles graphic definitions (such as `~DG` commands) that may appear before each label, ensuring the PDF is rendered correctly with all required images and fonts.

---

Built to make it easy to preview and print thermal labels without needing a Zebra printer connected.
