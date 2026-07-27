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
| `input_file` | Path to the `.txt` file with the ZPL codes. | (Required) |
| `--dpmm` | Printer density in dots per mm. | `8` |
| `--width` | Label width in inches (e.g. 4.0). | `4.0` |
| `--height` | Label height in inches (e.g. 6.0). | `6.0` |
| `--output` | Output directory for the PDF files. | `~/Downloads` |
| `--prefix` | Prefix for the generated filenames. | `labels` |
| `--print` | Printer name (CUPS, macOS/Linux) to automatically print the PDFs after conversion. | (None) |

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

## 📲 macOS Shortcut

To make everyday use easier, there's a [Shortcut](https://www.icloud.com/shortcuts/8c12d8d356ee49d68ec75870b2830aa9) that runs the script automatically.

It's recommended to add it to the **Dock/taskbar** — that way you can just drag a `.zpl` file onto the shortcut icon to convert it (and print it, if configured) without opening the terminal.

## ⚙️ How it works

The script reads the input file, extracts label blocks delimited by `^XA` and `^XZ`, and sends them to the public **Labelary** API. It also handles graphic definitions (such as `~DG` commands) that may appear before each label, ensuring the PDF is rendered correctly with all required images and fonts.

---

Built to make it easy to preview and print thermal labels without needing a Zebra printer connected.
