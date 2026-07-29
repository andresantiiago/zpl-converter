#!/usr/bin/env python3
"""
ZPL to PDF Converter
Reads a .txt file containing ZPL label codes and converts them to PDF files.
Each output PDF will contain a maximum of 16 labels.

The defaults target a Tomate thermal printer loaded with 100x150 mm labels.

Usage:
    python3 zpl_to_pdf.py <input_file.txt> [options]
    python3 zpl_to_pdf.py --zip <archive.zip> [options]

Options:
    --dpmm      Printer density in dots per mm (default: 8)
    --width     Label width in inches (default: 3.94 = 100 mm)
    --height    Label height in inches (default: 5.91 = 150 mm)
    --output    Output directory (default: ~/Downloads)
    --prefix    Output filename prefix (default: labels)
    --print     Printer name (CUPS, macOS/Linux) to auto-print generated PDFs
    --zip       ZIP archive with the ZPL .txt (and optional ready-made page*.pdf)
    --print-all Also print the page*.pdf inside the ZIP (needs --print and --zip)
"""

import sys
import os
import re
import shutil
import argparse
import subprocess
import tempfile
import zipfile
from pathlib import Path
from datetime import datetime
import requests

# URL with index (for PNG, single label): include {index}
# URL without index (for PDF, all labels): omit {index} — per Labelary API section 6.2
LABELARY_API_URL_PDF = "https://api.labelary.com/v1/printers/{dpmm}dpmm/labels/{width}x{height}/"
MAX_LABELS_PER_PDF = 16
DEFAULT_OUTPUT_DIR = str(Path.home() / "Downloads")

# Physical label stock: 100x150 mm. Labelary works in inches, CUPS in a media name.
LABEL_WIDTH_MM = 100
LABEL_HEIGHT_MM = 150
DEFAULT_WIDTH_IN = round(LABEL_WIDTH_MM / 25.4, 2)  # 3.94 in
DEFAULT_HEIGHT_IN = round(LABEL_HEIGHT_MM / 25.4, 2)  # 5.91 in
CUPS_MEDIA = f"Custom.{LABEL_WIDTH_MM}x{LABEL_HEIGHT_MM}mm"


def _fmt(value: float) -> str:
    """Format a float as int string if it has no fractional part (e.g. 4.0 -> '4', 3.5 -> '3.5')."""
    return str(int(value)) if value == int(value) else str(value)


def detect_label_size(labels: list[str], dpmm: int) -> tuple[float, float]:
    """
    Try to detect label width and height from ZPL commands embedded in the labels.
    ^PW sets the print width in dots; ^LL sets the label length in dots.
    Returns (width_inches, height_inches). Falls back to the 100x150 mm stock
    when the ZPL carries neither command.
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

    return DEFAULT_WIDTH_IN, DEFAULT_HEIGHT_IN


def parse_zpl_labels(file_path: str) -> list[str]:
    """
    Parse the input file and extract individual label blocks.
    A "block" includes the label itself (^XA...^XZ) plus any preceding
    commands (like ~DGR graphic definitions) found before it.

    This ensures that each label in a chunk brings its own required
    resources (e.g. stored graphics) to the Labelary API.
    """
    # errors="replace": ZPL is ASCII, so undecodable bytes (a binary file that
    # happens to be named .txt) become U+FFFD instead of blowing up the run.
    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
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


def print_pdf(path: str, printer: str, landscape: bool = False, fit: bool = False) -> None:
    """
    Send a PDF to a printer via CUPS `lp` (macOS/Linux), always on the 100x150 mm stock.
    `landscape` rotates the page 90° (orientation-requested=4) and `fit` scales it down
    to the label — both used for the ready-made A4 page*.pdf from a ZIP. ZPL labels are
    already label-sized and print portrait, unscaled.
    """
    cmd = ["lp", "-d", printer, "-o", f"media={CUPS_MEDIA}"]
    if landscape:
        cmd += ["-o", "orientation-requested=4"]
    if fit:
        cmd += ["-o", "fit-to-page"]
    cmd.append(path)

    try:
        subprocess.run(
            cmd,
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


def find_page_pdfs(root: str) -> list[Path]:
    """Ready-made page*.pdf files from a ZIP, in natural numeric order (page-2 before page-10)."""
    return sorted(
        Path(root).rglob("page*.pdf"),
        key=lambda p: (int(m.group()) if (m := re.search(r"\d+", p.stem)) else 0, p.name),
    )


def resolve_label_size(
    label_blocks: list[str], args: argparse.Namespace
) -> tuple[float, float]:
    """
    Decide the label size: whatever the user passed wins, per dimension. Each one is
    None unless given, so an explicit value that happens to equal the default is never
    mistaken for "unset" and overridden by ^PW/^LL. What is missing comes from the ZPL,
    falling back to the physical stock.
    """
    if args.width is not None and args.height is not None:
        return args.width, args.height

    detected_w, detected_h = detect_label_size(label_blocks, args.dpmm)
    return (
        detected_w if args.width is None else args.width,
        detected_h if args.height is None else args.height,
    )


def convert_txt(
    txt_path: str, args: argparse.Namespace, timestamp: str, prefix: str
) -> list[str]:
    """
    Convert one ZPL .txt file into PDFs, printing them if a printer was given.
    Returns the paths of the generated PDFs — empty if the file holds no ZPL,
    which lets a ZIP carrying extra .txt files (a product list, macOS metadata)
    be skipped instead of killing the whole run. Raises RuntimeError on failure.
    """
    print(f"[INFO] Reading ZPL labels from: {txt_path}")
    label_blocks = parse_zpl_labels(txt_path)

    if not label_blocks:
        return []

    print(f"[INFO] Found {len(label_blocks)} real label(s).")

    width, height = resolve_label_size(label_blocks, args)

    chunks = chunk_labels(label_blocks, MAX_LABELS_PER_PDF)
    print(
        f"[INFO] Splitting into {len(chunks)} PDF file(s) "
        f"(max {MAX_LABELS_PER_PDF} labels each)."
    )

    generated = []
    for i, chunk in enumerate(chunks, start=1):
        output_filename = f"{prefix}_{i}_{timestamp}.pdf"
        output_path = os.path.join(args.output, output_filename)

        print(
            f"[INFO] Converting chunk {i}/{len(chunks)} ({len(chunk)} label(s)) "
            f"-> {output_path} ..."
        )

        pdf_content = convert_chunk_to_pdf(
            label_blocks=chunk,
            dpmm=args.dpmm,
            width=width,
            height=height,
        )
        save_pdf(pdf_content, output_path)
        generated.append(output_path)
        print(f"[OK]   Saved: {output_path}")

        if args.printer:
            print(f"[INFO] Enviando para impressora '{args.printer}'...")
            print_pdf(output_path, args.printer)
            print(f"[OK]   Impresso: {output_path}")

    return generated


def handle_page_pdfs(tmp: str, args: argparse.Namespace, timestamp: str) -> list[str]:
    """
    Deal with the ready-made page*.pdf extracted from a ZIP: print them when
    --print-all is set, otherwise copy them to --output so they survive the
    temp dir. Returns the paths kept on disk.
    """
    kept = []
    pages = find_page_pdfs(tmp)

    for n, src in enumerate(pages, start=1):
        if args.print_all:
            print(f"[INFO] Enviando '{src.name}' (horizontal) para '{args.printer}'...")
            # A4 sheet on label stock: rotate and scale it down to fit
            print_pdf(str(src), args.printer, landscape=True, fit=True)
            print(f"[OK]   Impresso: {src.name}")
            continue

        # Index the name only when needed: two folders may hold the same page-0.pdf
        suffix = f"_{n}" if len(pages) > 1 else ""
        dst = os.path.join(args.output, f"{args.prefix}_{src.stem}{suffix}_{timestamp}.pdf")
        shutil.copy2(src, dst)
        kept.append(dst)
        print(f"[OK]   Copiado do zip: {dst}")

    return kept


def run_zip(args: argparse.Namespace, timestamp: str) -> list[str]:
    """
    Extract a ZIP, convert every ZPL .txt inside it, and deal with the ready-made
    page*.pdf files: print them when --print-all is set, otherwise copy them out
    to --output. Returns the PDFs left on disk (printed ones are not kept).
    Deletes the ZIP at the end; extracted files vanish with the temp dir.
    """
    kept = []

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(args.zip_path) as archive:
            # extractall sanitizes member paths (no zip-slip)
            archive.extractall(tmp)

        # Skip the AppleDouble metadata macOS puts in zips — it is not ZPL
        txts = sorted(
            p
            for p in Path(tmp).rglob("*.txt")
            if "__MACOSX" not in p.parts and not p.name.startswith("._")
        )
        if not txts:
            print(f"[ERROR] No .txt file with ZPL found inside '{args.zip_path}'.")
            sys.exit(1)

        converted = 0
        for i, txt in enumerate(txts, start=1):
            # Index (not stem) disambiguates: two folders may hold the same filename
            prefix = args.prefix if len(txts) == 1 else f"{args.prefix}_{i}"
            pdfs = convert_txt(str(txt), args, timestamp, prefix)
            if not pdfs:
                print(f"[INFO] Ignorado (sem ZPL): {txt.name}")
                continue
            converted += 1
            if args.printer:
                # Already on the print queue (lp spools a copy), so drop the file
                for pdf in pdfs:
                    os.remove(pdf)
            else:
                kept += pdfs

        if not converted:
            print(f"[ERROR] No ZPL labels found in any .txt inside '{args.zip_path}'.")
            sys.exit(1)

        kept += handle_page_pdfs(tmp, args, timestamp)

    os.remove(args.zip_path)
    print(f"[OK]   Zip apagado: {args.zip_path}")

    return kept


def main():
    """Main execution entry point for the ZPL to PDF converter."""
    parser = argparse.ArgumentParser(
        description="Convert a TXT file of ZPL labels to PDF files (max 16 labels per PDF)."
    )
    parser.add_argument(
        "input_file",
        nargs="?",
        default=None,
        help="Path to the input .txt file with ZPL labels (omit when using --zip)",
    )
    parser.add_argument(
        "--dpmm",
        type=int,
        default=8,
        help="Printer density in dots per mm (default: 8)",
    )
    parser.add_argument(
        "--width",
        type=float,
        default=None,
        help=f"Label width in inches (default: {DEFAULT_WIDTH_IN} = {LABEL_WIDTH_MM} mm)",
    )
    parser.add_argument(
        "--height",
        type=float,
        default=None,
        help=f"Label height in inches (default: {DEFAULT_HEIGHT_IN} = {LABEL_HEIGHT_MM} mm)",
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
    parser.add_argument(
        "--zip",
        dest="zip_path",
        default=None,
        help="Arquivo .zip contendo o .txt com ZPL (e opcionalmente PDFs page*.pdf prontos)",
    )
    parser.add_argument(
        "--print-all",
        dest="print_all",
        action="store_true",
        help="Imprime também os PDFs page*.pdf que já vêm prontos no .zip "
        "(requer --print e --zip)",
    )
    args = parser.parse_args()

    if args.input_file and args.zip_path:
        parser.error("informe o arquivo .txt de entrada OU --zip, não os dois")
    if not args.input_file and not args.zip_path:
        parser.error("informe o arquivo .txt de entrada ou use --zip <arquivo.zip>")
    if args.print_all and not args.printer:
        parser.error("--print-all requer --print com o nome da impressora")
    if args.print_all and not args.zip_path:
        parser.error("--print-all só faz sentido com --zip (os page*.pdf vêm de dentro dele)")

    source = args.input_file or args.zip_path
    if not os.path.isfile(source):
        print(f"[ERROR] Input file not found: '{source}'")
        sys.exit(1)

    # Ensure output directory exists
    os.makedirs(args.output, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # One handler for every failure the pipeline reports: API errors, `lp` failures,
    # a corrupt archive, unwritable output. All carry a descriptive message already.
    try:
        if args.zip_path:
            kept = run_zip(args, timestamp)
        else:
            kept = convert_txt(args.input_file, args, timestamp, args.prefix)
            if not kept:
                print("[ERROR] No label blocks found to convert. Exiting.")
                sys.exit(1)
    except (RuntimeError, OSError, zipfile.BadZipFile) as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    if not kept:
        print("\n[DONE] Tudo impresso; nenhum PDF mantido em disco.")
        return

    print(f"\n[DONE] {len(kept)} PDF file(s) generated in '{os.path.abspath(args.output)}'.")


if __name__ == "__main__":
    main()
