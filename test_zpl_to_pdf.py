#!/usr/bin/env python3
"""Self-checks for the ZIP handling and ZPL parsing. Run: python3 test_zpl_to_pdf.py"""

import argparse
import os
import tempfile
import zipfile
from pathlib import Path

import zpl_to_pdf
from zpl_to_pdf import find_page_pdfs, parse_zpl_labels

ZPL = """
~DGR:DEMO.GRF,10,2,FFFF
^XA^FO50,50^FDlabel one^FS^XZ
^XA^ID000.GRF^FS^XZ
^XA^FO50,50^FDlabel two^FS^XZ
"""


def test_zip_extraction_and_page_order():
    """A zip shaped like the real ones: one ZPL .txt plus ready-made page-N.pdf files."""
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = Path(tmp) / "pedido.zip"
        with zipfile.ZipFile(zip_path, "w") as z:
            z.writestr("thermal_zpl_shipping_label.txt", ZPL)
            for name in ("page-0.pdf", "page-2.pdf", "page-10.pdf"):
                z.writestr(name, b"%PDF-1.4\n")

        extracted = Path(tmp) / "out"
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(extracted)

        txts = sorted(extracted.rglob("*.txt"))
        assert [p.name for p in txts] == ["thermal_zpl_shipping_label.txt"], txts

        # Natural order: page-10 must come last, not between page-0 and page-2
        names = [p.name for p in find_page_pdfs(str(extracted))]
        assert names == ["page-0.pdf", "page-2.pdf", "page-10.pdf"], names


def test_parse_skips_image_delete_labels():
    """^ID-only blocks produce no output and must not be sent to the API."""
    with tempfile.TemporaryDirectory() as tmp:
        txt = Path(tmp) / "zpl.txt"
        txt.write_text(ZPL, encoding="utf-8")

        blocks = parse_zpl_labels(str(txt))
        assert len(blocks) == 2, blocks
        # The graphic definition must travel with the first label
        assert "~DGR" in blocks[0]


def run_zip_with_stubs(members: dict, **overrides):
    """Drive run_zip against a throwaway zip, stubbing the API and the printer."""
    real_convert, real_print = zpl_to_pdf.convert_chunk_to_pdf, zpl_to_pdf.print_pdf
    printed = []
    zpl_to_pdf.convert_chunk_to_pdf = lambda **kw: b"%PDF-1.4\n"
    zpl_to_pdf.print_pdf = lambda path, printer, landscape=False, fit=False: printed.append(
        os.path.basename(path) + ("[landscape+fit]" if landscape and fit else "")
    )
    try:
        base = tempfile.mkdtemp()
        zip_path = os.path.join(base, "pedido.zip")
        with zipfile.ZipFile(zip_path, "w") as z:
            for name, data in members.items():
                z.writestr(name, data)

        out = os.path.join(base, "out")
        os.makedirs(out)
        defaults = {
            "zip_path": zip_path, "output": out, "prefix": "labels", "printer": None,
            "print_all": False, "dpmm": 8, "width": 4.0, "height": 6.0,
        }
        args = argparse.Namespace(**{**defaults, **overrides})
        kept = zpl_to_pdf.run_zip(args, "TS")
        return printed, kept, sorted(os.listdir(out))
    finally:
        zpl_to_pdf.convert_chunk_to_pdf, zpl_to_pdf.print_pdf = real_convert, real_print


def test_ready_made_pdf_survives_when_not_printed():
    """--print without --print-all must not destroy the zip's ready-made PDF."""
    members = {"zpl.txt": ZPL, "page-0.pdf": b"%PDF-1.4\n"}

    printed, _, left = run_zip_with_stubs(members, printer="Fake")
    assert printed == ["labels_1_TS.pdf"], printed
    # The converted label was printed and dropped; the un-printed one stays put
    assert left == ["labels_page-0_TS.pdf"], left

    printed, _, left = run_zip_with_stubs(members, printer="Fake", print_all=True)
    # Only the ready-made PDF is rotated; the ZPL label keeps the default orientation
    assert printed == ["labels_1_TS.pdf", "page-0.pdf[landscape+fit]"], printed
    assert left == [], left


def test_same_stem_pdfs_do_not_overwrite():
    """Two page-0.pdf in different folders must land on different names."""
    _, kept, left = run_zip_with_stubs(
        {"zpl.txt": ZPL, "a/page-0.pdf": b"%PDF-A", "b/page-0.pdf": b"%PDF-B"}
    )
    assert len(set(kept)) == len(kept), kept
    assert len([f for f in left if "page-0" in f]) == 2, left


def test_print_options_per_document_type():
    """Both go on the 100x150 stock; only the A4 page*.pdf is rotated and scaled."""
    calls = []
    real_run = zpl_to_pdf.subprocess.run
    zpl_to_pdf.subprocess.run = lambda cmd, **kw: calls.append(cmd)
    try:
        zpl_to_pdf.print_pdf("/tmp/labels_1.pdf", "Fake")
        zpl_to_pdf.print_pdf("/tmp/page-0.pdf", "Fake", landscape=True, fit=True)
    finally:
        zpl_to_pdf.subprocess.run = real_run

    assert zpl_to_pdf.CUPS_MEDIA == "Custom.100x150mm", zpl_to_pdf.CUPS_MEDIA
    assert calls[0] == [
        "lp", "-d", "Fake", "-o", "media=Custom.100x150mm", "/tmp/labels_1.pdf",
    ], calls[0]
    assert calls[1] == [
        "lp", "-d", "Fake", "-o", "media=Custom.100x150mm",
        "-o", "orientation-requested=4", "-o", "fit-to-page", "/tmp/page-0.pdf",
    ], calls[1]


def test_default_size_matches_the_label_stock():
    """The generated PDF must come out at the physical label size, not 4x6 in."""
    assert (zpl_to_pdf.DEFAULT_WIDTH_IN, zpl_to_pdf.DEFAULT_HEIGHT_IN) == (3.94, 5.91)
    # Round-trip back to mm: within 0.2 mm of the 100x150 stock
    assert abs(zpl_to_pdf.DEFAULT_WIDTH_IN * 25.4 - 100) < 0.2
    assert abs(zpl_to_pdf.DEFAULT_HEIGHT_IN * 25.4 - 150) < 0.2
    # No ^PW/^LL in the ZPL (the real files have none) must fall back to that size
    assert zpl_to_pdf.detect_label_size(["^XA^FDx^FS^XZ"], 8) == (3.94, 5.91)


def test_explicit_size_beats_autodetection():
    """An explicit --width/--height must win even when it equals the default."""
    asked = {}
    real_convert = zpl_to_pdf.convert_chunk_to_pdf
    zpl_to_pdf.convert_chunk_to_pdf = lambda **kw: (asked.update(kw) or b"%PDF-1.4\n")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            txt = Path(tmp) / "z.txt"
            txt.write_text("^XA^PW1219^LL1625^FO1,1^FDoi^FS^XZ", encoding="utf-8")  # 6x8 in
            args = argparse.Namespace(
                output=tmp, prefix="labels", printer=None, dpmm=8,
                width=3.94, height=5.91,  # same as the default, but given on purpose
            )
            zpl_to_pdf.convert_txt(str(txt), args, "TS", "labels")
            assert (asked["width"], asked["height"]) == (3.94, 5.91), asked

            # Nothing given: ^PW/^LL still wins
            args.width = args.height = None
            zpl_to_pdf.convert_txt(str(txt), args, "TS", "labels")
            assert (asked["width"], asked["height"]) == (6.0, 8.0), asked
    finally:
        zpl_to_pdf.convert_chunk_to_pdf = real_convert


def test_non_zpl_txt_is_skipped_not_fatal():
    """A product list or macOS metadata alongside the ZPL must not abort the run."""
    _, kept, _ = run_zip_with_stubs(
        {
            "lista_produtos.txt": "Produto A\nProduto B",
            "__MACOSX/._zpl.txt": bytes([0, 5, 22, 0xFF, 0xFE]),
            "zpl.txt": ZPL,
        }
    )
    assert len(kept) == 1, kept


if __name__ == "__main__":
    test_zip_extraction_and_page_order()
    test_parse_skips_image_delete_labels()
    test_ready_made_pdf_survives_when_not_printed()
    test_same_stem_pdfs_do_not_overwrite()
    test_print_options_per_document_type()
    test_default_size_matches_the_label_stock()
    test_explicit_size_beats_autodetection()
    test_non_zpl_txt_is_skipped_not_fatal()
    print("OK")
