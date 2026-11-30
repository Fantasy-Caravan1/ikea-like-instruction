#!/usr/bin/env python3
"""Extract an Excel work instruction (.xlsx / .xlsm) into source.json + images/.

Usage:
    python read_wi.py <workbook.xlsm> <workdir>

Writes:
    <workdir>/source.json   title block, parts list, requirements, annotations, images,
                            and every non-empty cell, per sheet, with cell references
    <workdir>/images/       embedded pictures, named by sheet and order

Nothing is interpreted beyond locating labelled blocks; every value keeps its cell
reference so steps and open items can quote their source. Macros are never run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}
RID = "{%s}id" % NS["r"]
EMBED = "{%s}embed" % NS["r"]

TITLE_LABELS = [
    "Assembly Name", "Drawing No.", "Revision", "Scale", "Units", "Size", "Sheet",
    "Models / Series", "Drawn By", "Checked By", "Approved By", "Date", "Name",
]
PART_HEADERS = {
    "item": ("item",),
    "part_no": ("part / drawing", "part no", "drawing no", "part number"),
    "description": ("description", "specification"),
    "qty": ("qty", "quantity"),
    "torque": ("torque",),
    "remarks": ("remark", "note"),
}


# --------------------------------------------------------------------------- zip helpers

def rels(z: zipfile.ZipFile, part: str) -> dict[str, str]:
    """Relationship id -> absolute target path for a package part."""
    d, f = posixpath.split(part)
    rp = posixpath.join(d, "_rels", f + ".rels")
    if rp not in z.namelist():
        return {}
    root = ET.fromstring(z.read(rp))
    out = {}
    for r in root.findall("rel:Relationship", NS):
        tgt = r.get("Target", "")
        out[r.get("Id")] = tgt.lstrip("/") if tgt.startswith("/") else posixpath.normpath(posixpath.join(d, tgt))
    return out


def col_letters(idx: int) -> str:
    s = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        s = chr(65 + rem) + s
    return s


def anchor_cell(node) -> str | None:
    if node is None:
        return None
    c = int(node.find("xdr:col", NS).text)
    r = int(node.find("xdr:row", NS).text)
    return f"{col_letters(c)}{r + 1}"


def shape_text(sp) -> str:
    paras = []
    for p in sp.iter("{%s}p" % NS["a"]):
        t = "".join(x.text or "" for x in p.iter("{%s}t" % NS["a"]))
        if t.strip():
            paras.append(t.strip())
    return " / ".join(paras)


# --------------------------------------------------------------------------- cells

def load_cells(path: Path) -> dict[str, list[dict]]:
    import openpyxl  # lazy import

    wb = openpyxl.load_workbook(path, data_only=True, keep_vba=False)
    out = {}
    for ws in wb.worksheets:
        cells = []
        for row in ws.iter_rows():
            for c in row:
                if c.value is None or (isinstance(c.value, str) and not c.value.strip()):
                    continue
                v = c.value
                if not isinstance(v, (int, float, str)):
                    v = str(v)
                cells.append({"ref": c.coordinate, "row": c.row, "col": c.column, "value": v})
        out[ws.title] = cells
    return out


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s)).strip().lower()


def find_title_block(cells: list[dict]) -> dict:
    by_pos = {(c["row"], c["col"]): c for c in cells}
    label_set = {norm(x) for x in TITLE_LABELS}
    labels = [c for c in cells if isinstance(c["value"], str) and norm(c["value"]) in label_set]
    out = {}
    for c in labels:
        label = c["value"].strip()
        value = None
        # a value to the right must sit before the next label column of the same title-block band
        stop = min([o["col"] for o in labels if abs(o["row"] - c["row"]) <= 2 and o["col"] > c["col"]], default=c["col"] + 14)
        for dc in range(1, stop - c["col"]):  # same row, to the right
            v = by_pos.get((c["row"], c["col"] + dc))
            if v is not None:
                if isinstance(v["value"], str) and norm(v["value"]) in label_set:
                    break
                value = v
                break
        if value is None:
            for dr in range(1, 4):  # same column, below
                v = by_pos.get((c["row"] + dr, c["col"]))
                if v is not None and not (isinstance(v["value"], str) and norm(v["value"]) in label_set):
                    value = v
                    break
        out.setdefault(label, {"value": value["value"] if value else None, "ref": value["ref"] if value else None, "label_ref": c["ref"]})
    return out


def find_parts(cells: list[dict]) -> tuple[list[dict], int | None]:
    by_row: dict[int, list[dict]] = {}
    for c in cells:
        by_row.setdefault(c["row"], []).append(c)
    header_row, cols = None, {}
    for r, row in sorted(by_row.items()):
        # header cells are short labels; long sentences that merely mention "item" are not headers
        names = {norm(c["value"]): c["col"] for c in row if isinstance(c["value"], str) and len(c["value"]) <= 40}
        if "item" in names and any(k.startswith("qty") for k in names):
            header_row = r
            for key, keys in PART_HEADERS.items():
                for n, col in sorted(names.items(), key=lambda kv: kv[1]):
                    if any(n.startswith(k) for k in keys):
                        cols.setdefault(key, col)
            break
    if header_row is None:
        return [], None
    title_row = next((c["row"] for c in cells if isinstance(c["value"], str) and norm(c["value"]) == "parts list"), header_row - 20)
    item_col = cols["item"]
    next_cols = sorted(set(cols.values()))

    def cell_in_span(row: list[dict], col: int) -> dict | None:
        # the value may sit in any merged column up to the next header column
        nxt = min([x for x in next_cols if x > col], default=col + 12)
        hits = [c for c in row if col <= c["col"] < nxt]
        return hits[0] if hits else None

    parts = []
    for r, row in sorted(by_row.items()):
        if r == header_row or not (title_row < r):
            continue
        item = cell_in_span(row, item_col)
        if item is None or not isinstance(item["value"], (int, float)):
            if r > header_row:
                break
            continue
        rec = {"item": int(item["value"]), "row": r}
        for key, col in cols.items():
            if key == "item":
                continue
            c = cell_in_span(row, col)
            rec[key] = c["value"] if c else None
            if c:
                rec[key + "_ref"] = c["ref"]
        parts.append(rec)
    parts.sort(key=lambda p: p["item"])
    return parts, item_col


BLOCK_LABELS = {"parts list", "item", "sign-off", "drawn by", "models / series", "assembly name"}


def find_requirements(cells: list[dict], limit_col: int | None = None) -> list[dict]:
    start = next((c for c in cells if isinstance(c["value"], str) and norm(c["value"]) == "technical requirements"), None)
    if not start:
        return []
    # the requirement area ends at the first labelled block to its right (parts list, title block)
    right = [c["col"] for c in cells if c["row"] >= start["row"] - 20 and c["col"] > start["col"] + 3
             and isinstance(c["value"], str) and norm(c["value"]) in BLOCK_LABELS]
    if right:
        limit_col = min(right + ([limit_col] if limit_col else []))
    by_row: dict[int, list[dict]] = {}
    for c in cells:
        if c["row"] > start["row"] and (limit_col is None or c["col"] < limit_col):
            by_row.setdefault(c["row"], []).append(c)
    reqs: list[dict] = []
    for r, row in sorted(by_row.items()):
        row.sort(key=lambda c: c["col"])
        m = re.fullmatch(r"\s*(\d+)\s*[.)]?\s*", str(row[0]["value"]))
        if m and len(row) > 1:
            text = " ".join(str(c["value"]) for c in row[1:])
            reqs.append({"no": int(m.group(1)), "text": text.strip(), "ref": row[1]["ref"], "notes": []})
        else:
            text = " ".join(str(c["value"]) for c in row)
            note = {"text": text.strip(), "ref": row[0]["ref"]}
            if reqs:
                reqs[-1]["notes"].append(note)
            else:
                reqs.append({"no": None, "text": "", "ref": None, "notes": [note]})
    return reqs


def map_annotations(sheet: dict, img_dir: Path) -> None:
    """Attach each annotation to the picture under its centre, with the centre in image pixels.

    Excel may show a picture cropped (srcRect); the mapping uses the displayed rectangle and the
    full image size, so treat it as a starting point and check it on the image."""
    try:
        from PIL import Image
    except ImportError:
        return
    for img in sheet["images"]:
        with Image.open(img_dir / Path(img["file"]).name) as im:
            img["size_px"] = [im.width, im.height]
    def to_px(x: float, y: float):
        for img in sheet["images"]:
            ir = img.get("rect_mm")
            if ir and ir[0] <= x <= ir[0] + ir[2] and ir[1] <= y <= ir[1] + ir[3] and img.get("size_px"):
                w, h = img["size_px"]
                c = img.get("excel_crop", {})
                l, t = c.get("l", 0), c.get("t", 0)
                vw, vh = 1 - l - c.get("r", 0), 1 - t - c.get("b", 0)   # visible fraction of the image
                fx = l + (x - ir[0]) / ir[2] * vw
                fy = t + (y - ir[1]) / ir[3] * vh
                return img["file"], [round(fx * w), round(fy * h)]
        return None, None

    for ann in sheet["annotations"]:
        r = ann.get("rect_mm")
        if not r:
            continue
        ann["on_image"], ann["at_px"] = to_px(r[0] + r[2] / 2, r[1] + r[3] / 2)

    # A leader runs from an annotation (balloon) to a target. Record which annotation each leader
    # starts at and where its far end lands on a picture: that is what the balloon points at.
    for ld in sheet.get("leaders", []):
        def dist(pt, ann):
            r = ann.get("rect_mm") or [0, 0, 0, 0]
            dx = max(r[0] - pt[0], 0, pt[0] - (r[0] + r[2]))
            dy = max(r[1] - pt[1], 0, pt[1] - (r[1] + r[3]))
            return (dx * dx + dy * dy) ** 0.5
        best = None
        for end, other in (("a_mm", "b_mm"), ("b_mm", "a_mm")):
            for k, ann in enumerate(sheet["annotations"]):
                d = dist(ld[end], ann)
                if best is None or d < best[0]:
                    best = (d, k, other)
        if best and best[0] < 6:
            ann = sheet["annotations"][best[1]]
            ld["from_annotation"] = ann["text"]
            ld["on_image"], ld["target_px"] = to_px(*ld[best[2]])
            if ld["on_image"]:
                ann.setdefault("targets", []).append({"image": ld["on_image"], "px": ld["target_px"]})


# --------------------------------------------------------------------------- main

def read_wi(src: Path, workdir: Path) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    img_dir = workdir / "images"
    img_dir.mkdir(exist_ok=True)
    cells_by_sheet = load_cells(src)
    z = zipfile.ZipFile(src)
    wb_rels = rels(z, "xl/workbook.xml")
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    sheets = []
    for idx, s in enumerate(wb.find("m:sheets", NS).findall("m:sheet", NS), 1):
        name = s.get("name")
        part = wb_rels[s.get(RID)]
        cells = cells_by_sheet.get(name, [])
        parts, item_col = find_parts(cells)
        sheet = {
            "index": idx,
            "name": name,
            "title_block": find_title_block(cells),
            "parts": parts,
            "requirements": find_requirements(cells, item_col),
            "annotations": [],
            "images": [],
            "cells": cells,
        }
        root = ET.fromstring(z.read(part))
        drawing = root.find("m:drawing", NS)
        if drawing is not None:
            dpart = rels(z, part)[drawing.get(RID)]
            drels = rels(z, dpart)
            droot = ET.fromstring(z.read(dpart))
            n_img = 0
            parent = {ch: p for p in droot.iter() for ch in p}
            fallback = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"

            def in_fallback(el) -> bool:
                while el in parent:
                    el = parent[el]
                    if el.tag == fallback:
                        return True
                return False

            anchors = [el for el in droot.iter() if el.tag.split("}")[-1] in ("twoCellAnchor", "oneCellAnchor", "absoluteAnchor")
                       and not in_fallback(el)]
            for anchor in anchors:
                frm, to = anchor.find("xdr:from", NS), anchor.find("xdr:to", NS)
                pos = {"from": anchor_cell(frm), "to": anchor_cell(to)}
                # drawing-space rectangle in mm (EMU / 36000), from the shape's own transform
                xfrm = anchor.find(".//a:xfrm", NS)
                if xfrm is not None and xfrm.find("a:off", NS) is not None:
                    off, ext = xfrm.find("a:off", NS), xfrm.find("a:ext", NS)
                    pos["rect_mm"] = [round(int(off.get("x")) / 36000, 2), round(int(off.get("y")) / 36000, 2),
                                      round(int(ext.get("cx")) / 36000, 2), round(int(ext.get("cy")) / 36000, 2)]
                elif anchor.find("xdr:pos", NS) is not None:
                    p_, e_ = anchor.find("xdr:pos", NS), anchor.find("xdr:ext", NS)
                    pos["rect_mm"] = [round(int(p_.get("x")) / 36000, 2), round(int(p_.get("y")) / 36000, 2),
                                      round(int(e_.get("cx")) / 36000, 2), round(int(e_.get("cy")) / 36000, 2)]
                for pic in anchor.iter("{%s}pic" % NS["xdr"]):
                    blip = pic.find(".//a:blip", NS)
                    if blip is None or blip.get(EMBED) not in drels:
                        continue
                    media = drels[blip.get(EMBED)]
                    n_img += 1
                    ext = posixpath.splitext(media)[1].lower()
                    out_name = f"s{idx:02d}-img{n_img}{ext}"
                    (img_dir / out_name).write_bytes(z.read(media))
                    rec = {"file": f"images/{out_name}", "media": media, "name": pic.find(".//xdr:cNvPr", NS).get("name"), **pos}
                    src_rect = pic.find(".//a:srcRect", NS)
                    if src_rect is not None and src_rect.attrib:
                        # Excel crop, in 1/1000 % of the image from each edge (negative = padding)
                        rec["excel_crop"] = {k: int(src_rect.get(k, 0)) / 100000 for k in ("l", "t", "r", "b")}
                    sheet["images"].append(rec)
                # Leaders: connector shapes, or plain shapes with line geometry and no text.
                for shp in list(anchor.iter("{%s}cxnSp" % NS["xdr"])) + list(anchor.iter("{%s}sp" % NS["xdr"])):
                    geom = shp.find(".//a:prstGeom", NS)
                    prst = geom.get("prst", "") if geom is not None else ""
                    is_line = shp.tag.endswith("cxnSp") or prst == "line" or "Connector" in prst or prst.endswith("Arrow")
                    xf = shp.find(".//a:xfrm", NS)
                    if not is_line or shape_text(shp) or xf is None or xf.find("a:off", NS) is None:
                        continue
                    o, e = xf.find("a:off", NS), xf.find("a:ext", NS)
                    x0, y0 = int(o.get("x")) / 36000, int(o.get("y")) / 36000
                    w, h = int(e.get("cx")) / 36000, int(e.get("cy")) / 36000
                    a_pt, b_pt = [x0, y0], [x0 + w, y0 + h]
                    if xf.get("flipH") == "1":
                        a_pt[0], b_pt[0] = b_pt[0], a_pt[0]
                    if xf.get("flipV") == "1":
                        a_pt[1], b_pt[1] = b_pt[1], a_pt[1]
                    sheet.setdefault("leaders", []).append({
                        "name": shp.find(".//xdr:cNvPr", NS).get("name", ""),
                        "a_mm": [round(v, 2) for v in a_pt], "b_mm": [round(v, 2) for v in b_pt]})
                for sp in anchor.iter("{%s}sp" % NS["xdr"]):
                    text = shape_text(sp)
                    nm = sp.find(".//xdr:cNvPr", NS).get("name", "")
                    if text and not nm.lower().startswith("button"):
                        sheet["annotations"].append({"name": nm, "text": text, **pos})
            map_annotations(sheet, img_dir)
        sheets.append(sheet)
    data = {
        "file": src.name,
        "sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
        "has_macros": "xl/vbaProject.bin" in z.namelist(),
        "sheets": sheets,
    }
    (workdir / "source.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return data


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("workbook", type=Path)
    ap.add_argument("workdir", type=Path)
    a = ap.parse_args()
    data = read_wi(a.workbook.resolve(), a.workdir.resolve())
    for s in data["sheets"]:
        print(f'[{s["index"]}] {s["name"]}: {len(s["parts"])} parts, {len(s["requirements"])} requirements, '
              f'{len(s["annotations"])} annotations, {len(s["images"])} images')
    print(f"OUTPUT {a.workdir / 'source.json'}")


if __name__ == "__main__":
    sys.exit(main())
