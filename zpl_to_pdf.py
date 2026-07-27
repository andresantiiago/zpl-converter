#!/usr/bin/env python3
"""
ZPL to PDF Converter
Reads a .txt file containing ZPL label codes and converts them to PDF files.
Each output PDF will contain a maximum of 16 labels.

Usage:
    python3 zpl_to_pdf.py <input_file.txt> [options]

Options:
    --dpmm      Printer density in dots per mm (default: 8)
    --width     Label width in inches (default: 4)
    --height    Label height in inches (default: 6)
    --output    Output directory (default: current directory)
    --prefix    Output filename prefix (default: labels)
    --print     Printer name (CUPS, macOS/Linux) to auto-print generated PDFs
"""

import sys
import os
import re
import argparse
import subprocess
from pathlib import Path
from datetime import datetime
import requests

# URL with index (for PNG, single label): include {index}
# URL without index (for PDF, all labels): omit {index} — per Labelary API section 6.2
LABELARY_API_URL_PDF = "https://api.labelary.com/v1/printers/{dpmm}dpmm/labels/{width}x{height}/"
MAX_LABELS_PER_PDF = 16
DEFAULT_OUTPUT_DIR = str(Path.home() / "Downloads")


def _fmt(value: float) -> str:
    """Format a float as int string if it has no fractional part (e.g. 4.0 -> '4', 3.5 -> '3.5')."""
    return str(int(value)) if value == int(value) else str(value)


def detect_label_size(labels: list[str], dpmm: int) -> tuple[float, float]:
    """
    Try to detect label width and height from ZPL commands embedded in the labels.
    ^PW sets the print width in dots; ^LL sets the label length in dots.
    Returns (width_inches, height_inches). Falls back to (4, 6) if not found.
    """
    # Search across all label content
    zpl_content = " ".join(labels)

    pw_match = re.search(r"\^PW(\d+)", zpl_content, re.IGNORECASE)
    ll_match = re.search(r"\^LL(\d+)", zpl_content, re.IGNORECASE)

    if pw_match and ll_match:
        width_dots = int(pw_match.group(1))
        height_dots = int(ll_match.group(1))
        width_in = round(width_dots / dpmm / 25.4, 2)
        height_in = round(height_dots / dpmm / 25.4, 2)
        print(
            f"[INFO] Auto-detected label size: {_fmt(width_in)}x{_fmt(height_in)} "
            f"inches ({dpmm} dpmm)"
        )
        return width_in, height_in

    return 4.0, 6.0


def parse_zpl_labels(file_path: str) -> list[str]:
    """
    Parse the input file and extract individual label blocks.
    A "block" includes the label itself (^XA...^XZ) plus any preceding
    commands (like ~DGR graphic definitions) found before it.

    This ensures that each label in a chunk brings its own required
    resources (e.g. stored graphics) to the Labelary API.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find all ^XA...^XZ blocks and their positions
    matches = list(re.finditer(r"\^XA.*?\^XZ", content, re.IGNORECASE | re.DOTALL))

    if not matches:
        print(f"[WARNING] No ZPL labels found in '{file_path}'.")
        print("          Make sure each label is delimited by ^XA ... ^XZ")
        return []

    # Filter out "image delete" labels (^ID command) as they produce no output.
    # In files where each label is preceded by its own ~DGR, including these
    # ^ID blocks mid-chunk would delete the graphic needed for the PDF rendering.
    id_only_pattern = re.compile(r"^\^XA\s*(\^ID[^\^]*\^FS\s*)+\^XZ$", re.IGNORECASE)

    label_blocks = []
    last_end = 0

    for m in matches:
        # Each block is everything from end of last match to end of current match
        full_block = content[last_end : m.end()].strip()
        body = m.group(0).strip()

        if not id_only_pattern.match(body):
            label_blocks.append(full_block)

        last_end = m.end()

    skipped = len(matches) - len(label_blocks)
    if skipped:
        print(f"[INFO] Skipped {skipped} image-delete label(s) (^ID commands).")

    return label_blocks


def chunk_labels(labels: list[str], chunk_size: int = MAX_LABELS_PER_PDF) -> list[list[str]]:
    """Split the label list into chunks of `chunk_size`."""
    return [labels[i : i + chunk_size] for i in range(0, len(labels), chunk_size)]


def convert_chunk_to_pdf(
    label_blocks: list[str],
    dpmm: int,
    width: float,
    height: float,
    timeout: int = 60,
) -> bytes:
    """
    Send a chunk of ZPL labels to the Labelary API and get back a PDF.
    Each label_block contains the label body plus its specific resource commands.
    """
    zpl_payload = "\n".join(label_blocks)
    # Omit the index from the URL when requesting PDF.
    # Per Labelary API section 6.2: omitting the index returns ALL labels in the ZPL
    # as a single multi-page PDF. Using "/0/" only returns the first label.
    url = LABELARY_API_URL_PDF.format(
        dpmm=dpmm,
        width=_fmt(width),
        height=_fmt(height),
    )

    headers = {"Accept": "application/pdf"}
    files = {"file": ("labels.zpl", zpl_payload.encode("utf-8"), "application/octet-stream")}

    try:
        response = requests.post(
            url,
            files=files,
            headers=headers,
            timeout=timeout,
        )
        response.raise_for_status()
    except requests.exceptions.Timeout as e:
        raise RuntimeError(
            f"Request timed out after {timeout}s while calling Labelary API."
        ) from e
    except requests.exceptions.HTTPError as e:
        body = response.text[:500] if response.text else "(no body)"
        raise RuntimeError(
            f"Labelary API returned HTTP {response.status_code}: {e}\nBody: {body}"
        ) from e
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Network error while calling Labelary API: {e}") from e

    return response.content


def save_pdf(content: bytes, output_path: str) -> None:
    """Write PDF bytes to a file."""
    with open(output_path, "wb") as f:
        f.write(content)


def print_pdf(path: str, printer: str) -> None:
    """Send a PDF to a printer via CUPS `lp` (macOS/Linux)."""
    try:
        subprocess.run(
            ["lp", "-d", printer, path],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Falha ao imprimir '{path}' em '{printer}': {e.stderr.strip()}") from e
    except FileNotFoundError as e:
        raise RuntimeError(
            "Comando 'lp' não encontrado. É necessário CUPS instalado (padrão em macOS/Linux)."
        ) from e


def main():
    """Main execution entry point for the ZPL to PDF converter."""
    parser = argparse.ArgumentParser(
        description="Convert a TXT file of ZPL labels to PDF files (max 16 labels per PDF)."
    )
    parser.add_argument("input_file", help="Path to the input .txt file with ZPL labels")
    parser.add_argument(
        "--dpmm",
        type=int,
        default=8,
        help="Printer density in dots per mm (default: 8)",
    )
    parser.add_argument(
        "--width",
        type=float,
        default=4.0,
        help="Label width in inches (default: 4.0)",
    )
    parser.add_argument(
        "--height",
        type=float,
        default=6.0,
        help="Label height in inches (default: 6.0)",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for PDF files (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--prefix",
        default="labels",
        help="Prefix for output PDF filenames (default: labels)",
    )
    parser.add_argument(
        "--print",
        dest="printer",
        default=None,
        help="Nome da impressora (CUPS, macOS/Linux) para imprimir os PDFs automaticamente após a conversão",
    )
    args = parser.parse_args()

    # Validate input file
    if not os.path.isfile(args.input_file):
        print(f"[ERROR] Input file not found: '{args.input_file}'")
        sys.exit(1)

    # Ensure output directory exists
    os.makedirs(args.output, exist_ok=True)

    print(f"[INFO] Reading ZPL labels from: {args.input_file}")
    label_blocks = parse_zpl_labels(args.input_file)

    if not label_blocks:
        print("[ERROR] No label blocks found to convert. Exiting.")
        sys.exit(1)

    print(f"[INFO] Found {len(label_blocks)} real label(s).")

    # Use user-supplied dimensions, or auto-detect from ZPL if defaults weren't changed
    width = args.width
    height = args.height
    if width == 4.0 and height == 6.0:
        detected_w, detected_h = detect_label_size(label_blocks, args.dpmm)
        width, height = detected_w, detected_h

    chunks = chunk_labels(label_blocks, MAX_LABELS_PER_PDF)
    print(
        f"[INFO] Splitting into {len(chunks)} PDF file(s) "
        f"(max {MAX_LABELS_PER_PDF} labels each)."
    )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i, chunk in enumerate(chunks, start=1):
        output_filename = f"{args.prefix}_{i}_{timestamp}.pdf"
        output_path = os.path.join(args.output, output_filename)

        print(
            f"[INFO] Converting chunk {i}/{len(chunks)} ({len(chunk)} label(s)) "
            f"-> {output_path} ..."
        )

        try:
            pdf_content = convert_chunk_to_pdf(
                label_blocks=chunk,
                dpmm=args.dpmm,
                width=width,
                height=height,
            )
            save_pdf(pdf_content, output_path)
            print(f"[OK]   Saved: {output_path}")

            if args.printer:
                print(f"[INFO] Enviando para impressora '{args.printer}'...")
                print_pdf(output_path, args.printer)
                print(f"[OK]   Impresso: {output_path}")
        except RuntimeError as e:
            print(f"[ERROR] Failed to convert chunk {i}: {e}")
            sys.exit(1)

    print(f"\n[DONE] {len(chunks)} PDF file(s) generated in '{os.path.abspath(args.output)}'.")


if __name__ == "__main__":
    main()
