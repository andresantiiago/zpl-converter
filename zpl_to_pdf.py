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
"""

import sys
import os
import re
import argparse
from pathlib import Path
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
        print(f"[INFO] Auto-detected label size: {_fmt(width_in)}x{_fmt(height_in)} inches ({dpmm} dpmm)")
        return width_in, height_in

    return 4.0, 6.0


def parse_zpl_labels(file_path: str) -> tuple[str, list[str]]:
    """
    Parse the input file and extract:
    - preamble: any ZPL commands before the first ^XA (e.g. ~DGR graphic definitions)
    - labels: list of individual ^XA...^XZ label blocks

    The preamble must be sent with every API request so that resources
    (e.g. stored graphics) are available when rendering each chunk.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Extract preamble: everything before the first ^XA
    first_xa = re.search(r"\^XA", content, re.IGNORECASE)
    preamble = content[: first_xa.start()].strip() if first_xa else ""

    # Find all labels delimited by ^XA ... ^XZ (case-insensitive)
    all_labels = re.findall(r"\^XA.*?\^XZ", content, re.IGNORECASE | re.DOTALL)

    if not all_labels:
        print(f"[WARNING] No ZPL labels found in '{file_path}'.")
        print("          Make sure each label is delimited by ^XA ... ^XZ")

    # Filter out "image delete" labels (^ID command).
    # These labels erase stored graphics (e.g. ~DGR) from printer memory and
    # produce no visual output. Including them mid-chunk causes the shared graphic
    # from the preamble to be deleted after the first label, leaving all subsequent
    # labels blank. They are safe to skip because the graphic is managed by the preamble.
    ID_ONLY_PATTERN = re.compile(r"^\^XA\s*(\^ID[^\^]*\^FS\s*)+\^XZ$", re.IGNORECASE)
    labels = [l.strip() for l in all_labels if not ID_ONLY_PATTERN.match(l.strip())]

    skipped = len(all_labels) - len(labels)
    if skipped:
        print(f"[INFO] Skipped {skipped} image-delete label(s) (^ID commands with no visual output).")

    if preamble:
        print(f"[INFO] Found preamble ({len(preamble)} chars) — will be included with every chunk.")

    return preamble, labels


def chunk_labels(labels: list[str], chunk_size: int = MAX_LABELS_PER_PDF) -> list[list[str]]:
    """Split the label list into chunks of `chunk_size`."""
    return [labels[i : i + chunk_size] for i in range(0, len(labels), chunk_size)]


def convert_chunk_to_pdf(
    labels: list[str],
    dpmm: int,
    width: float,
    height: float,
    preamble: str = "",
    timeout: int = 60,
) -> bytes:
    """
    Send a chunk of ZPL labels to the Labelary API and get back a PDF.
    The labels are concatenated into a single ZPL payload.
    An optional preamble (e.g. ~DGR graphic definitions) is prepended.
    The `index` parameter is 0 to return all pages as a single multi-page PDF.
    Uses multipart/form-data (recommended by Labelary for binary/raw ZPL).
    """
    parts = []
    if preamble:
        parts.append(preamble)
    parts.extend(labels)
    zpl_payload = "\n".join(parts)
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
    except requests.exceptions.Timeout:
        raise RuntimeError(f"Request timed out after {timeout}s while calling Labelary API.")
    except requests.exceptions.HTTPError as e:
        body = response.text[:500] if response.text else "(no body)"
        raise RuntimeError(
            f"Labelary API returned HTTP {response.status_code}: {e}\nBody: {body}"
        )
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Network error while calling Labelary API: {e}")

    return response.content


def save_pdf(content: bytes, output_path: str) -> None:
    """Write PDF bytes to a file."""
    with open(output_path, "wb") as f:
        f.write(content)


def main():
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
    args = parser.parse_args()

    # Validate input file
    if not os.path.isfile(args.input_file):
        print(f"[ERROR] Input file not found: '{args.input_file}'")
        sys.exit(1)

    # Ensure output directory exists
    os.makedirs(args.output, exist_ok=True)

    print(f"[INFO] Reading ZPL labels from: {args.input_file}")
    preamble, labels = parse_zpl_labels(args.input_file)

    if not labels:
        print("[ERROR] No labels to convert. Exiting.")
        sys.exit(1)

    print(f"[INFO] Found {len(labels)} label(s).")

    # Use user-supplied dimensions, or auto-detect from ZPL if defaults weren't changed
    width = args.width
    height = args.height
    auto_detect = (width == 4.0 and height == 6.0)
    if auto_detect:
        detected_w, detected_h = detect_label_size(labels, args.dpmm)
        width, height = detected_w, detected_h

    chunks = chunk_labels(labels, MAX_LABELS_PER_PDF)
    print(f"[INFO] Splitting into {len(chunks)} PDF file(s) (max {MAX_LABELS_PER_PDF} labels each).")

    for i, chunk in enumerate(chunks, start=1):
        output_filename = f"{args.prefix}_{i}.pdf"
        output_path = os.path.join(args.output, output_filename)

        print(f"[INFO] Converting chunk {i}/{len(chunks)} ({len(chunk)} label(s)) -> {output_path} ...")

        try:
            pdf_content = convert_chunk_to_pdf(
                labels=chunk,
                dpmm=args.dpmm,
                width=width,
                height=height,
                preamble=preamble,
            )
            save_pdf(pdf_content, output_path)
            print(f"[OK]   Saved: {output_path}")
        except RuntimeError as e:
            print(f"[ERROR] Failed to convert chunk {i}: {e}")
            sys.exit(1)

    print(f"\n[DONE] {len(chunks)} PDF file(s) generated in '{os.path.abspath(args.output)}'.")


if __name__ == "__main__":
    main()
