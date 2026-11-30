#!/usr/bin/env python3
"""Print a built instruction to A4 PDF and render every page for review.

    python export_pdf.py <doc.html> [--dpi 110]

Uses headless Microsoft Edge or Google Chrome. Checks:
  * the page reports no overflowing sheet or squeezed figure (template self-check)
  * the PDF has exactly one page per sheet
Writes <doc>.pdf next to the HTML, and check/page-NN.png + check/contact-N.png.
Exit code 1 if a check fails.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CANDIDATES = [
    r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
    r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
    r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
    r"%LocalAppData%\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def find_browser() -> str:
    for c in CANDIDATES:
        p = os.path.expandvars(c)
        if os.path.isfile(p):
            return p
    for name in ("msedge", "google-chrome", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(name)
        if p:
            return p
    sys.exit("No Edge/Chrome found. Install one, or print the HTML to PDF manually (A4, no margins, no headers).")


def run(browser: str, args: list[str]) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as prof:
        cmd = [browser, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}",
               "--virtual-time-budget=8000", *args]
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", type=Path)
    ap.add_argument("--dpi", type=int, default=110)
    a = ap.parse_args()
    html_path = a.html.resolve()
    url = html_path.as_uri()
    browser = find_browser()
    problems: list[str] = []

    sheets = len(re.findall(r'<section class="sheet\b', html_path.read_text(encoding="utf-8")))

    dom = run(browser, ["--dump-dom", url]).stdout
    m = re.search(r'data-overflow="([^"]*)"', dom)
    if not m or 'data-checked="yes"' not in dom:
        problems.append("layout self-check did not run (could not read data-overflow from the page)")
    elif m.group(1).strip():
        problems.extend(f"layout: {x.strip()}" for x in m.group(1).split("|"))

    pdf = html_path.with_suffix(".pdf")
    if pdf.exists():
        pdf.unlink()
    run(browser, ["--no-pdf-header-footer", f"--print-to-pdf={pdf}", url])
    if not pdf.exists():
        sys.exit("PDF was not written")

    import pypdfium2 as pdfium  # lazy import

    doc = pdfium.PdfDocument(str(pdf))
    pages = len(doc)
    if pages != sheets:
        problems.append(f"PDF has {pages} pages but the document has {sheets} sheets (a sheet spilled over)")
    w_pt, h_pt = doc[0].get_size()
    if abs(w_pt - 595.3) > 3 or abs(h_pt - 841.9) > 3:
        problems.append(f"page size is {w_pt:.0f}x{h_pt:.0f} pt, expected A4 595x842")

    check = html_path.parent / "check"
    check.mkdir(exist_ok=True)
    for old in check.glob("*.png"):
        old.unlink()
    files = []
    for i in range(pages):
        img = doc[i].render(scale=a.dpi / 72).to_pil()
        f = check / f"page-{i + 1:02d}.png"
        img.save(f)
        files.append(f)
    doc.close()

    # contact sheets, 6 pages each, for a quick overview
    from PIL import Image, ImageDraw

    if files:
        tw = 360
        first = Image.open(files[0])
        th = int(first.height * tw / first.width)
        for s in range(0, len(files), 6):
            sheet = Image.new("RGB", (tw * 3 + 40, (th + 30) * 2 + 10), (160, 160, 160))
            draw = ImageDraw.Draw(sheet)
            for k, f in enumerate(files[s:s + 6]):
                x, y = 10 + (k % 3) * (tw + 10), 30 + (k // 3) * (th + 30)
                sheet.paste(Image.open(f).resize((tw, th)), (x, y))
                draw.text((x, y - 20), f"p{s + k + 1}", fill=(255, 255, 0))
            sheet.save(check / f"contact-{s // 6 + 1}.png")

    print(f"PDF {pdf}  pages: {pages}  sheets: {sheets}")
    print(f"PAGES {check}")
    if problems:
        print("PROBLEMS")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("OK: one page per sheet, no overflow")


if __name__ == "__main__":
    main()
