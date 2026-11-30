#!/usr/bin/env python3
"""Build an A4 visual work instruction (self-contained HTML) from instruction.json.

Usage:
    python build.py <instruction.json> [--out <dir>]

Writes <out>/<doc-number>.html and <out>/build-report.txt.
Exit code 1 if the report has errors (the HTML is still written for inspection).
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import math
import mimetypes
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "template.html"
SYMBOLS = {"drill", "driver", "caulk-gun", "tape", "knife", "wrench", "hand", "screw", "two-person", "person"}
MAX_TITLE = 60
MAX_TEXT = 200
PARTS_PER_SHEET = 9


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def num(v) -> str:
    """Format a coordinate compactly."""
    return f"{v:.1f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.infos: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def info(self, msg: str) -> None:
        self.infos.append(msg)

    def text(self) -> str:
        lines = [f"ERRORS ({len(self.errors)})"] + [f"  - {e}" for e in self.errors]
        lines += [f"WARNINGS ({len(self.warnings)})"] + [f"  - {w}" for w in self.warnings]
        lines += [f"INFO ({len(self.infos)})"] + [f"  - {i}" for i in self.infos]
        return "\n".join(lines)


# --------------------------------------------------------------------------- images

def image_size(path: Path) -> tuple[float, float]:
    if path.suffix.lower() == ".svg":
        text = path.read_text(encoding="utf-8", errors="replace")
        m = re.search(r'viewBox\s*=\s*"([^"]+)"', text)
        if m:
            parts = [float(p) for p in re.split(r"[\s,]+", m.group(1).strip())]
            return parts[2], parts[3]
        w = re.search(r'\bwidth\s*=\s*"([\d.]+)', text)
        h = re.search(r'\bheight\s*=\s*"([\d.]+)', text)
        if w and h:
            return float(w.group(1)), float(h.group(1))
        raise ValueError(f"{path.name}: SVG has no viewBox or width/height")
    from PIL import Image  # imported lazily so SVG-only builds work without Pillow

    with Image.open(path) as im:
        return float(im.width), float(im.height)


_uri_cache: dict[Path, str] = {}


def data_uri(path: Path) -> str:
    if path not in _uri_cache:
        mime = "image/svg+xml" if path.suffix.lower() == ".svg" else (mimetypes.guess_type(path.name)[0] or "image/png")
        _uri_cache[path] = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    return _uri_cache[path]


# --------------------------------------------------------------------------- build context

class Ctx:
    def __init__(self, data: dict, base: Path, rep: Report) -> None:
        self.data = data
        self.base = base
        self.rep = rep
        self.doc = data.get("doc", {})
        self.mode = self.doc.get("mode", "photo")
        self.parts = {p.get("item"): p for p in data.get("parts", [])}
        self.tools = {t.get("id"): t for t in data.get("tools", [])}
        self.auto_open: list[dict] = []
        self.uid = 0
        self.figures: list[str] = []

    def next_id(self, prefix: str) -> str:
        self.uid += 1
        return f"{prefix}{self.uid}"

    def path(self, rel: str) -> Path:
        return (self.base / rel).resolve()


# --------------------------------------------------------------------------- overlays

def pts(points) -> str:
    return " ".join(f"{num(float(x))},{num(float(y))}" for x, y in points)


def render_overlays(ovs: list, u: float, img_id: str, where: str, ctx: Ctx) -> str:
    sw = 2.6 * u
    br = 13 * u
    fs = 15 * u
    out: list[str] = []
    halo = f'stroke="#fff" stroke-width="{num(5 * u)}" stroke-linejoin="round" paint-order="stroke"'
    for i, ov in enumerate(ovs or []):
        t = ov.get("t")
        tag = f"{where} overlay #{i + 1} ({t})"
        try:
            if t == "balloon":
                n = ov["n"]
                if n not in ctx.parts:
                    ctx.rep.error(f"{tag}: item {n} is not in the parts list")
                x, y = ov["at"]
                if ov.get("to"):
                    tx, ty = ov["to"]
                    d = math.hypot(tx - x, ty - y) or 1
                    sx, sy = x + (tx - x) / d * br, y + (ty - y) / d * br
                    out.append(f'<path d="M{num(sx)} {num(sy)} L{num(tx)} {num(ty)}" stroke="#fff" stroke-width="{num(4 * u)}" fill="none"/>')
                    out.append(f'<path d="M{num(sx)} {num(sy)} L{num(tx)} {num(ty)}" stroke="#111" stroke-width="{num(1.5 * u)}" fill="none"/>')
                    out.append(f'<circle cx="{num(tx)}" cy="{num(ty)}" r="{num(2.6 * u)}" fill="#111" stroke="#fff" stroke-width="{num(1 * u)}"/>')
                out.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(br)}" fill="#fff" stroke="#111" stroke-width="{num(sw)}"/>')
                out.append(f'<text x="{num(x)}" y="{num(y + fs * 0.36)}" font-size="{num(fs)}" font-weight="800" text-anchor="middle">{esc(n)}</text>')
            elif t == "arrow":
                (x1, y1), (x2, y2) = ov["from"], ov["to"]
                bend = float(ov.get("bend", 0))
                if bend:
                    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                    dx, dy = x2 - x1, y2 - y1
                    cx, cy = mx - dy * bend / 2, my + dx * bend / 2
                    d = f"M{num(x1)} {num(y1)} Q{num(cx)} {num(cy)} {num(x2)} {num(y2)}"
                else:
                    d = f"M{num(x1)} {num(y1)} L{num(x2)} {num(y2)}"
                dash = f' stroke-dasharray="{num(7 * u)} {num(6 * u)}"' if ov.get("dash") else ""
                out.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{num(sw * 1.3 + 4 * u)}" stroke-linecap="round"/>')
                out.append(f'<path d="{d}" fill="none" stroke="#111" stroke-width="{num(sw * 1.3)}" stroke-linecap="round" marker-end="url(#ah)"{dash}/>')
            elif t == "rotate":
                x, y = ov["at"]
                r = float(ov["r"])
                cw = ov.get("dir", "cw") == "cw"
                a0, a1 = (math.radians(200), math.radians(-60)) if cw else (math.radians(-20), math.radians(240))
                sx, sy = x + r * math.cos(a0), y + r * math.sin(a0)
                ex, ey = x + r * math.cos(a1), y + r * math.sin(a1)
                d = f"M{num(sx)} {num(sy)} A{num(r)} {num(r)} 0 1 {1 if cw else 0} {num(ex)} {num(ey)}"
                out.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{num(sw * 1.3 + 4 * u)}"/>')
                out.append(f'<path d="{d}" fill="none" stroke="#111" stroke-width="{num(sw * 1.3)}" marker-end="url(#ah)"/>')
            elif t == "zoom":
                x, y, r = (float(v) for v in ov["from"])
                X, Y, R = (float(v) for v in ov["at"])
                s = R / r
                d = math.hypot(X - x, Y - y) or 1
                ux, uy = (X - x) / d, (Y - y) / d
                cid = ctx.next_id("clip")
                out.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="none" stroke="#fff" stroke-width="{num(4 * u)}"/>')
                out.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="none" stroke="#111" stroke-width="{num(1.8 * u)}"/>')
                out.append(f'<path d="M{num(x + ux * r)} {num(y + uy * r)} L{num(X - ux * R)} {num(Y - uy * R)}" stroke="#111" stroke-width="{num(1.8 * u)}"/>')
                out.append(f'<clipPath id="{cid}"><circle cx="{num(X)}" cy="{num(Y)}" r="{num(R)}"/></clipPath>')
                out.append(f'<circle cx="{num(X)}" cy="{num(Y)}" r="{num(R)}" fill="#fff"/>')
                out.append(f'<g clip-path="url(#{cid})"><use href="#{img_id}" transform="translate({num(X - x * s)} {num(Y - y * s)}) scale({num(s)})"/></g>')
                out.append(f'<circle cx="{num(X)}" cy="{num(Y)}" r="{num(R)}" fill="none" stroke="#111" stroke-width="{num(sw * 1.2)}"/>')
            elif t == "box":
                x, y, w, h = ov["rect"]
                out.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(4 * u)}" fill="none" stroke="#fff" stroke-width="{num(sw + 3 * u)}"/>')
                out.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" rx="{num(4 * u)}" fill="none" stroke="#111" stroke-width="{num(sw)}" stroke-dasharray="{num(8 * u)} {num(6 * u)}"/>')
            elif t == "circle":
                x, y = ov["at"]
                r = float(ov["r"])
                dash = f' stroke-dasharray="{num(7 * u)} {num(5 * u)}"' if ov.get("dash") else ""
                out.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="none" stroke="#fff" stroke-width="{num(sw + 3 * u)}"/>')
                out.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" fill="none" stroke="#111" stroke-width="{num(sw)}"{dash}/>')
            elif t == "count":
                x, y = ov["at"]
                out.append(f'<text x="{num(x)}" y="{num(y)}" font-size="{num(fs * 1.35)}" font-weight="800" {halo}>{esc(ov["text"])}</text>')
            elif t == "label":
                x, y = ov["at"]
                anchor = ov.get("anchor", "start")
                out.append(f'<text x="{num(x)}" y="{num(y)}" font-size="{num(fs)}" font-weight="700" text-anchor="{anchor}" {halo}>{esc(ov["text"])}</text>')
            elif t == "bead":
                p = ov["points"]
                d = "M" + " L".join(f"{num(float(a))} {num(float(b))}" for a, b in p) + (" Z" if ov.get("closed") else "")
                out.append(f'<path d="{d}" fill="none" stroke="#111" stroke-width="{num(9 * u)}" stroke-linejoin="round" stroke-linecap="round"/>')
                out.append(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{num(4 * u)}" stroke-linejoin="round" stroke-linecap="round"/>')
            elif t == "line":
                dash = f' stroke-dasharray="{num(7 * u)} {num(6 * u)}"' if ov.get("dash") else ""
                out.append(f'<polyline points="{pts(ov["points"])}" fill="none" stroke="#fff" stroke-width="{num(sw + 3 * u)}" stroke-linejoin="round"/>')
                out.append(f'<polyline points="{pts(ov["points"])}" fill="none" stroke="#111" stroke-width="{num(sw)}" stroke-linejoin="round"{dash}/>')
            elif t == "mark":
                x, y = ov["at"]
                sym = "✓" if ov.get("ok", True) else "✕"
                out.append(f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(br * 1.15)}" fill="#fff" stroke="#111" stroke-width="{num(sw)}"/>')
                out.append(f'<text x="{num(x)}" y="{num(y + fs * 0.42)}" font-size="{num(fs * 1.25)}" font-weight="800" text-anchor="middle">{sym}</text>')
            elif t == "cross":
                x, y, w, h = ov["rect"]
                for d in (f"M{num(x)} {num(y)} L{num(x + w)} {num(y + h)}", f"M{num(x + w)} {num(y)} L{num(x)} {num(y + h)}"):
                    out.append(f'<path d="{d}" stroke="#fff" stroke-width="{num(sw * 1.8 + 4 * u)}" stroke-linecap="round"/>')
                    out.append(f'<path d="{d}" stroke="#111" stroke-width="{num(sw * 1.8)}" stroke-linecap="round"/>')
            elif t == "svg":
                out.append(ov["markup"])
            else:
                ctx.rep.error(f"{tag}: unknown overlay type")
        except (KeyError, TypeError, ValueError) as exc:
            ctx.rep.error(f"{tag}: malformed ({exc})")
    return "\n".join(out)


# --------------------------------------------------------------------------- figures

def render_figure(fig: dict | None, where: str, ctx: Ctx, free: bool = False) -> str:
    if not fig:
        ctx.rep.error(f"{where}: missing figure")
        return '<div class="fig"><span class="sub">NO FIGURE</span></div>'
    src = fig.get("src")
    path = ctx.path(src) if src else None
    if not path or not path.exists():
        ctx.rep.error(f"{where}: figure file not found: {src}")
        return f'<div class="fig"><span class="sub">MISSING: {esc(src)}</span></div>'
    kind = fig.get("kind", ctx.mode)
    if kind == "photo":
        log = Path(str(path) + ".edit.json")
        if fig.get("unedited"):
            ctx.rep.info(f"{where}: photo used unedited: {src}")
        elif not log.exists():
            ctx.rep.error(f"{where}: photo {src} has no edit log ({log.name}). Run prep_photo.py or set \"unedited\": true.")
        else:
            ctx.rep.info(f"{where}: photo {src} (edit log present)")
    elif kind == "illustration":
        geo = fig.get("geometry")
        if geo not in ("cad", "measured", "estimated"):
            ctx.rep.error(f"{where}: illustration needs \"geometry\": cad | measured | estimated")
        elif geo == "estimated":
            ctx.auto_open.append({"text": f"Figure geometry is estimated, not measured ({where}). Provide dimensions or CAD and redraw.", "source": src, "auto": True})
        if path.suffix.lower() not in (".svg", ".png"):
            ctx.rep.warn(f"{where}: illustration source is {path.suffix} — expected .svg or .png line work")
    else:
        ctx.rep.error(f"{where}: unknown figure kind {kind!r}")
    try:
        W, H = image_size(path)
    except Exception as exc:  # noqa: BLE001
        ctx.rep.error(f"{where}: cannot read image size: {exc}")
        return '<div class="fig"></div>'
    vx, vy, vw, vh = fig.get("crop") or (0, 0, W, H)
    u = max(vw / 700.0, vh / 560.0)
    img_id = ctx.next_id("img")
    ov = render_overlays(fig.get("overlays", []), u, img_id, where, ctx)
    ctx.figures.append(f"{where}: {src}")
    label = esc(fig.get("caption") or where)
    svg = (
        f'<svg viewBox="{num(float(vx))} {num(float(vy))} {num(float(vw))} {num(float(vh))}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="{label}">'
        f'<defs><image id="{img_id}" href="{data_uri(path)}" x="0" y="0" width="{num(W)}" height="{num(H)}" preserveAspectRatio="none"/></defs>'
        f'<use href="#{img_id}"/>{ov}</svg>'
    )
    cap = f'<div class="cap">{esc(fig["caption"])}</div>' if fig.get("caption") else ""
    # the frame takes the figure's aspect ratio so it hugs the picture instead of letterboxing it
    return f'<div class="fig{" free" if free else ""}" style="--ar:{num(float(vw))}/{num(float(vh))}">{svg}</div>{cap}'


def picture(item: dict, ctx: Ctx, where: str, cls: str = "") -> str:
    """Small picture of a part/tool: image file or built-in symbol."""
    if item.get("image"):
        p = ctx.path(item["image"])
        if p.exists():
            return f'<img class="{cls}" src="{data_uri(p)}" alt="{esc(item.get("name", ""))}">'
        ctx.rep.error(f"{where}: image not found: {item['image']}")
    sym = item.get("symbol")
    if sym:
        if sym not in SYMBOLS:
            ctx.rep.error(f"{where}: unknown symbol {sym!r}")
        return f'<svg class="sym {cls}" viewBox="0 0 100 70"><use href="#sym-{esc(sym)}" width="100" height="70"/></svg>'
    return ""


def ball(n) -> str:
    return f'<span class="ball">{esc(n)}</span>'


# --------------------------------------------------------------------------- sheets

def sheet(inner: str, cls: str = "") -> dict:
    return {"html": inner, "cls": cls}


def cover_sheet(ctx: Ctx, status: str, fig: str) -> dict:
    d = ctx.doc
    name = d.get("name") or str(d.get("title", "")).upper()
    models = " · ".join(d.get("models", []))
    badges = "".join(f'<span class="badge">{esc(b)}</span>' for b in d.get("badges", []))
    rows = [
        ("Document no.", d.get("number")), ("Title", d.get("title")), ("Revision", d.get("revision")),
        ("Date", d.get("date", "")), ("Models", models), ("Figures", "Photographs" if ctx.mode == "photo" else "Technical illustrations"),
        ("Source", d.get("source", "")), ("Status", status),
    ]
    if d.get("company"):
        rows.insert(0, ("Company", d["company"]))
    table = "".join(f'<tr><td class="k">{esc(k)}</td><td>{esc(v)}</td></tr>' for k, v in rows)
    title_line = "" if name.strip().upper() == str(d.get("title", "")).strip().upper() else f'<div class="title">{esc(d.get("title", ""))}</div>'
    inner = (
        f'<div class="cover" style="display:contents">'
        f'<div><div class="name">{esc(name)}</div>{title_line}'
        f'{f"<div class=models>Models: {esc(models)}</div>" if models else ""}</div>'
        f'{fig}<div class="badges">{badges}</div><table class="doc">{table}</table></div>'
    )
    return sheet(inner, "cover")


def part_card(p: dict, ctx: Ctx) -> str:
    where = f"part {p.get('item')}"
    pic = picture(p, ctx, where) or '<span class="sub">no picture</span>'
    pn = p.get("part_no")
    pn_html = f"<b>{esc(pn)}</b>" if pn else '<span class="missing">missing</span>'
    torque = f'<div class="meta">Torque <b>{esc(p["torque"])}</b></div>' if p.get("torque") else ""
    note = f'<div class="meta">{esc(p["note"])}</div>' if p.get("note") else ""
    qty = p.get("qty", "")
    qty_txt = f"{qty}×" if isinstance(qty, (int, float)) else esc(qty)
    return (
        f'<div class="part"><div class="top">{ball(p.get("item"))}<span class="qty">{qty_txt}</span></div>'
        f'<div class="pic">{pic}</div><div class="nm">{esc(p.get("name"))}</div>'
        f'<div class="meta">Part no. {pn_html}</div>{torque}{note}</div>'
    )


def parts_sheets(ctx: Ctx) -> list[dict]:
    parts = ctx.data.get("parts", [])
    tools = ctx.data.get("tools", [])
    chunks = [parts[i:i + PARTS_PER_SHEET] for i in range(0, len(parts), PARTS_PER_SHEET)] or [[]]
    out = []
    for ci, chunk in enumerate(chunks):
        head = "Parts" + (f" ({ci + 1}/{len(chunks)})" if len(chunks) > 1 else "")
        inner = f'<div><h1 class="page">{head}</h1><div class="sub">Item numbers are the source item numbers. Check every part and quantity before you start.</div></div>'
        inner += '<div class="parts">' + "".join(part_card(p, ctx) for p in chunk) + "</div>"
        if ci == len(chunks) - 1 and tools:
            cards = ""
            for t in tools:
                spec = f'<div>{esc(t["spec"])}</div>' if t.get("spec") else ""
                cards += f'<div class="tool">{picture(t, ctx, "tool " + str(t.get("id")))}<b>{esc(t.get("name"))}</b>{spec}</div>'
            inner += f'<div><h1 class="page" style="font-size:13pt">Tools</h1></div><div class="tools">{cards}</div>'
        out.append(sheet(inner))
    return out


def step_html(n: int, st: dict, ctx: Ctx) -> str:
    where = f"step {n}"
    title = st.get("title", "")
    if not title:
        ctx.rep.error(f"{where}: missing title")
    elif len(title) > MAX_TITLE:
        ctx.rep.warn(f"{where}: title is {len(title)} characters (max {MAX_TITLE})")
    if not st.get("source"):
        ctx.rep.error(f"{where}: missing source reference")
    if len(st.get("text", "")) > MAX_TEXT:
        ctx.rep.warn(f"{where}: text is {len(st['text'])} characters (max {MAX_TEXT}) — split the step or move detail to a note")

    chips = []
    for use in st.get("uses", []):
        item = use.get("item")
        p = ctx.parts.get(item)
        if not p:
            ctx.rep.error(f"{where}: uses item {item}, which is not in the parts list")
            continue
        q = use.get("qty", "")
        torque = f' · <span class="spec">{esc(p["torque"])}</span>' if p.get("torque") else ""
        chips.append(f'<span class="chip">{ball(item)}<span class="q">{esc(q)}{"×" if isinstance(q, (int, float)) else ""}</span>'
                     f'{picture(p, ctx, where)}<span>{esc(p.get("name"))}{torque}</span></span>')
    for tid in st.get("tools", []):
        t = ctx.tools.get(tid)
        if not t:
            ctx.rep.error(f"{where}: tool {tid!r} is not in the tools list")
            continue
        spec = f' <span class="spec">{esc(t["spec"])}</span>' if t.get("spec") else ""
        chips.append(f'<span class="chip">{picture(t, ctx, where)}<span>{esc(t.get("name"))}{spec}</span></span>')
    strip = f'<div class="strip">{"".join(chips)}</div>' if chips else ""

    lis = []
    for w in st.get("warnings", []):
        lis.append(f'<div class="li warn"><span class="ic">⚠</span><span>{esc(w)}</span></div>')
    for note in st.get("notes", []):
        lis.append(f'<div class="li note"><span class="ic">i</span><span>{esc(note)}</span></div>')
    for c in st.get("checks", []):
        lis.append(f'<div class="li check"><span class="ic">Q</span><span>{esc(c)}</span></div>')
    lists = f'<div class="lists">{"".join(lis)}</div>' if lis else ""

    extra = ""
    if st.get("lookalike"):
        panels = []
        for k, la in enumerate(st["lookalike"]):
            wrong = la.get("wrong")
            pic = picture(la, ctx, f"{where} look-alike {k + 1}")
            panels.append(f'<div class="panel{" x" if wrong else ""}"><span class="mk">{"✕" if wrong else "✓"}</span>{pic}<span>{esc(la.get("label"))}</span></div>')
        extra += f'<div class="row" style="--n:{max(len(panels), 2)}">{"".join(panels)}</div>'
    if st.get("compare"):
        cmp_ = st["compare"]
        panels = []
        for key, mk, cls in (("ok", "✓", ""), ("no", "✕", " no")):
            if key in cmp_:
                c = cmp_[key]
                panels.append(f'<div class="panel{cls}"><span class="mk">{mk}</span>{render_figure(c.get("figure"), f"{where} compare {key}", ctx)}'
                              f'<span>{esc(c.get("caption"))}</span></div>')
        extra += f'<div class="row" style="--n:2">{"".join(panels)}</div>'

    text = f'<div class="stext">{esc(st["text"])}</div>' if st.get("text") else ""
    fig = render_figure(st.get("figure"), where, ctx)
    return (
        f'<div class="step {"half" if st.get("size") == "half" else "full"}">'
        f'<div class="shead"><div class="snum">{n}</div><div class="stitle"><h2>{esc(title)}</h2>'
        f'<div class="src">SOURCE: {esc(st.get("source", "—"))}</div></div></div>'
        f'{text}{fig}{strip}{lists}{extra}</div>'
    )


def step_sheets(ctx: Ctx) -> list[dict]:
    steps = ctx.data.get("steps", [])
    out: list[dict] = []
    i = 0
    while i < len(steps):
        st = steps[i]
        if st.get("size") == "half" and i + 1 < len(steps) and steps[i + 1].get("size") == "half":
            out.append(sheet(step_html(i + 1, st, ctx) + step_html(i + 2, steps[i + 1], ctx)))
            i += 2
        else:
            out.append(sheet(step_html(i + 1, st, ctx)))
            i += 1
    return out


def open_items_sheet(items: list[dict]) -> dict:
    rows = "".join(
        f'<tr><td class="n">{k + 1}</td><td>{esc(it.get("text"))}{" <i>(found by build)</i>" if it.get("auto") else ""}</td>'
        f'<td>{esc(it.get("source", ""))}</td><td class="box"></td><td></td></tr>'
        for k, it in enumerate(items)
    )
    inner = (
        '<div><h1 class="page">Open items</h1><div class="sub">This document is a DRAFT until every item below is closed '
        'and the document is re-issued with a new revision.</div></div>'
        f'<table class="grid"><tr><th>#</th><th>Open item</th><th>Source</th><th>Closed</th><th>By / date</th></tr>{rows}</table>'
    )
    return sheet(inner)


def release_sheet(ctx: Ctx) -> dict:
    revs = ctx.data.get("revisions") or [{"rev": ctx.doc.get("revision", ""), "date": ctx.doc.get("date", ""), "by": "", "change": "First issue"}]
    rrows = "".join(f'<tr><td>{esc(r.get("rev"))}</td><td>{esc(r.get("date"))}</td><td>{esc(r.get("change"))}</td><td>{esc(r.get("by"))}</td></tr>' for r in revs)
    so = ctx.data.get("signoff", {})
    srows = "".join(
        f'<tr><td class="k">{label}</td><td>{esc(so.get(key, {}).get("name", ""))}</td><td></td><td>{esc(so.get(key, {}).get("date", ""))}</td></tr>'
        for key, label in (("prepared", "Prepared"), ("checked", "Checked"), ("approved", "Approved"))
    )
    figs = "".join(f"<tr><td>{esc(f)}</td></tr>" for f in ctx.figures)
    inner = (
        '<div><h1 class="page">Revision and sign-off</h1></div>'
        f'<table class="grid"><tr><th>Rev</th><th>Date</th><th>Change</th><th>By</th></tr>{rrows}</table>'
        f'<table class="grid sig"><tr><th>Role</th><th>Name</th><th>Signature</th><th>Date</th></tr>{srows}</table>'
        f'<div><h1 class="page" style="font-size:12pt">Figure sources</h1></div><table class="grid" style="font-size:7.5pt">{figs}</table>'
    )
    return sheet(inner)


# --------------------------------------------------------------------------- checks

def cross_check(ctx: Ctx) -> None:
    d = ctx.doc
    for key in ("number", "title", "revision", "mode"):
        if not d.get(key):
            ctx.rep.error(f"doc.{key} is required")
    if ctx.mode not in ("photo", "illustration"):
        ctx.rep.error("doc.mode must be 'photo' or 'illustration'")
    if not ctx.data.get("steps"):
        ctx.rep.error("no steps")
    seen = set()
    for p in ctx.data.get("parts", []):
        if p.get("item") in seen:
            ctx.rep.error(f"duplicate item number {p.get('item')}")
        seen.add(p.get("item"))
        for key in ("item", "name", "qty"):
            if p.get(key) in (None, ""):
                ctx.rep.error(f"part {p.get('item')}: {key} is required")
    totals: dict = {}
    for st in ctx.data.get("steps", []):
        for use in st.get("uses", []):
            if use.get("count", True) and isinstance(use.get("qty"), (int, float)):
                totals[use.get("item")] = totals.get(use.get("item"), 0) + use["qty"]
    for item, p in ctx.parts.items():
        q = p.get("qty")
        if isinstance(q, (int, float)):
            used = totals.get(item, 0)
            if used != q:
                ctx.rep.warn(f"item {item} ({p.get('name')}): parts list says {q}, steps use {used}")
        if not any(item == u.get("item") for st in ctx.data.get("steps", []) for u in st.get("uses", [])):
            ctx.rep.warn(f"item {item} ({p.get('name')}) is never used in a step")
    missing_pn = [str(p.get("item")) for p in ctx.data.get("parts", []) if not p.get("part_no")]
    texts = " ".join(str(o.get("text", "")).lower() for o in ctx.data.get("open_items", []))
    already = re.search(r"(part|drawing)\s*(/\s*drawing\s*)?(no\b|nos\b|number)", texts)
    if missing_pn and not already:
        ctx.auto_open.append({"text": f"Part number missing for item(s) {', '.join(missing_pn)}.", "source": "Parts list", "auto": True})


# --------------------------------------------------------------------------- main

def build(json_path: Path, out_dir: Path | None) -> int:
    rep = Report()
    data = json.loads(json_path.read_text(encoding="utf-8"))
    ctx = Ctx(data, json_path.parent, rep)
    cross_check(ctx)

    # Render every figure before counting open items: figure checks can add auto open items.
    d0 = ctx.doc
    cover_fig = render_figure(d0["cover_figure"], "cover", ctx, free=True) if d0.get("cover_figure") else '<div class="fig free"></div>'
    body = step_sheets(ctx)
    parts = parts_sheets(ctx)
    open_items = list(data.get("open_items", [])) + ctx.auto_open
    so = data.get("signoff", {})
    if open_items:
        status = f"DRAFT — not released for production ({len(open_items)} open items)"
    elif not (so.get("approved", {}).get("name") and so.get("approved", {}).get("date")):
        status = "Not released — sign-off incomplete"
    else:
        status = "Released"
    sheets = [cover_sheet(ctx, status, cover_fig)] + parts + body
    open_page = None
    if open_items:
        open_page = len(sheets) + 1
        sheets.append(open_items_sheet(open_items))
    sheets.append(release_sheet(ctx))

    d = ctx.doc
    total = len(sheets)
    foot_left = " · ".join(x for x in (d.get("company"), d.get("number")) if x)
    html_sheets = []
    for k, s in enumerate(sheets, 1):
        bar = (f'<div class="draftbar">DRAFT — NOT RELEASED FOR PRODUCTION · {len(open_items)} open items, see page {open_page}</div>'
               if open_items else "")
        html_sheets.append(
            f'<section class="sheet {s["cls"]}">{bar}<div class="body">{s["html"]}</div>'
            f'<footer class="sfoot"><span>{esc(foot_left)}</span><span>{esc(d.get("title"))}</span>'
            f'<span>Rev {esc(d.get("revision"))}</span><span>{k} / {total}</span></footer></section>'
        )
    tpl = TEMPLATE.read_text(encoding="utf-8")
    out_html = tpl.replace("{{TITLE}}", esc(f'{d.get("number", "")} {d.get("title", "")} Rev {d.get("revision", "")}')).replace("{{SHEETS}}", "\n".join(html_sheets))

    out_dir = out_dir or (json_path.parent / "out")
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", f'{d.get("number", "doc")}-{d.get("title", "")}').strip("-")
    out_file = out_dir / f"{slug}.html"
    out_file.write_text(out_html, encoding="utf-8")
    rep.info(f"sheets: {total}  steps: {len(data.get('steps', []))}  open items: {len(open_items)}  status: {status}")
    rep.info(f"written: {out_file}")
    (out_dir / "build-report.txt").write_text(rep.text(), encoding="utf-8")
    print(rep.text())
    print(f"\nOUTPUT {out_file}")
    return 1 if rep.errors else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("json", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()
    sys.exit(build(a.json.resolve(), a.out.resolve() if a.out else None))


if __name__ == "__main__":
    main()
