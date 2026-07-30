# ZPL to PDF Converter

🇺🇸 English | [🇧🇷 Português](README.pt.md)

Python tool to convert **ZPL (Zebra Programming Language)** labels into **PDF** documents, using the [Labelary](https://labelary.com/) API.

**The defaults were built for a Tomate thermal printer loaded with 100 × 150 mm labels** — that is the size the script generates and the paper it asks CUPS for. Every option can be overridden, so any other printer or label works just as well.

## Features

- **Automatic Conversion**: Turns `.txt` files containing ZPL code into print-ready PDFs.
- **ZIP Mode**: Point `--zip` at the archive a marketplace hands you — it extracts, converts the ZPL inside, handles the ready-made `page*.pdf`, and cleans up after itself.
- **Direct Printing**: `--print` sends the result straight to a CUPS printer, on the right paper size and orientation.
- **Smart Splitting**: Generates PDF files with a maximum of 16 labels each (configurable in the code) for better organization.
- **Size Detection**: Falls back to reading `^PW`/`^LL` from the ZPL when you don't pass `--width`/`--height`.
- **Density Support (DPMM)**: Lets you configure the printer density (8 dpmm, 12 dpmm, etc.).
- **File Organization**: Saves PDFs to the Downloads folder by default, with a timestamp in the filename to avoid conflicts.

## Prerequisites

Before you begin, you'll need **Python 3** installed and the `requests` library.
Tested with: Python **3.13.2** and **3.14.3**, requests **2.32.5**

### Installing dependencies

Install from `requirements.txt`, which pins the version this project is tested against:

```bash
pip install -r requirements.txt
```

Or, if you're using a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip3 install -r requirements.txt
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
| `--print-all` | Also print the `page*.pdf` files bundled in the `.zip`. Requires `--print` **and** `--zip`. | `false` |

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
   python3 zpl_to_pdf.py --zip order.zip --print Tomate --print-all
   ```

   Use `lpstat -p` to list the printer names CUPS knows about.

### Running the tests

```bash
python3 test_zpl_to_pdf.py
```

No test framework needed — it prints `OK` when everything passes.

## 📦 ZIP mode

`--zip` extracts the archive, converts every ZPL `.txt` it finds, and pulls out any ready-made `page*.pdf` bundled with it. When everything succeeds, the `.zip` and the extracted files are deleted.

The rule for what survives is simple: **a PDF is only deleted if it was printed.**

- **Without `--print`**: both the converted PDF and the archive's `page*.pdf` stay in `--output`.
- **With `--print`**: the converted PDFs are printed and removed. The archive's `page*.pdf` is only printed (and removed) if you also pass `--print-all`; otherwise it is kept in `--output`.

Extra `.txt` files in the archive that contain no ZPL (a product list, macOS `__MACOSX` metadata) are skipped with a notice. If something fails, the `.zip` is kept so you can retry.

## 📐 Paper size

Everything targets the same **100 × 150 mm** label stock — the Tomate's:

- Labels are generated at `3.94 × 5.91 in` (= 100 × 150 mm), which is what the script asks the Labelary API for.
- Every print job carries `-o media=Custom.100x150mm`, so CUPS does not fall back to the queue's default paper.
- The archive's `page*.pdf` is an A4 landscape sheet, so it is printed rotated (`orientation-requested=4`) and scaled down (`fit-to-page`) onto the label. ZPL labels are already label-sized and print portrait, unscaled.

The size is decided per dimension, in this order:

1. `--width` / `--height`, when you pass them — an explicit value always wins.
2. `^PW` / `^LL` in the ZPL, for whichever dimension you left out.
3. The 100 × 150 mm stock, when the ZPL carries neither command.

## 📲 macOS Shortcut

To make everyday use easier, there's a [Shortcut](https://www.icloud.com/shortcuts/8c12d8d356ee49d68ec75870b2830aa9) that runs the script automatically.

It's recommended to add it to the **Dock/taskbar** — that way you can just drag a `.txt` (or the whole `.zip`) onto the shortcut icon to convert it (and print it, if configured) without opening the terminal.

## ⚙️ How it works

The script reads the input file, extracts label blocks delimited by `^XA` and `^XZ`, and sends them to the public **Labelary** API. It also handles graphic definitions (such as `~DG` commands) that may appear before each label, ensuring the PDF is rendered correctly with all required images and fonts.

---

Built to make it easy to preview and print thermal labels without needing a Zebra printer connected.
