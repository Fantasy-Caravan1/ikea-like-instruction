#!/usr/bin/env python3
"""Render a dimensioned model (millimetres) as an isometric technical line illustration.

    python iso.py <model.json> <out.svg> [--width PX]

Model format (see reference/illustration-mode.md):
{
  "camera": {"azimuth": 45, "elevation": 35.264},  # default = true isometric; lower elevation
                                  # to match a photo taken nearer the horizon
                                  # (x and y swap sides when azimuth changes by 90°)
  "solids": [                     # drawn in this order: list back-to-front, bottom-to-top
    {"type": "cyl", "at": [x,y,z], "r": 50, "r2": 30, "h": 20, "holes": [{"at": [x,y], "r": 2}]},
    {"type": "box", "at": [x,y,z], "size": [w,d,h], "holes": [...]},
    {"type": "ring", "at": [x,y,z], "r": 45, "w": 6},
    {"type": "poly", "points": [[x,y,z], ...], "w": 5},
    {"type": "circle", "at": [x,y,z], "r": 5, "normal": [nx,ny,nz]},   # hole on any face
    any solid may add "new": true (grey fill) or "dash": true (hidden/optional)
  ],
  "anchors": {"name": [x,y,z]}    # written to <out>.anchors.json in SVG pixel coordinates
}
Coordinates: x to the right-front, y to the left-front, z up. Cylinder "at" = centre of the
bottom face; box "at" = minimum corner; hole "at" = position on the top face relative to the
solid's own axis/corner.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ISO_ELEV = math.degrees(math.asin(math.tan(math.radians(30))))  # 35.264°: true isometric
LINE = 3.0          # outline width in output px (at the default 900 px width)
THIN = 1.8
NEW_FILL = "#e4e4e4"


class Proj:
    """Orthographic camera. azimuth 45° + elevation 35.264° = true isometric.

    Lower the elevation to match a photo taken from closer to the horizon; keep it the same
    for every figure of one assembly sequence."""

    def __init__(self, azimuth: float = 45.0, elevation: float = ISO_ELEV) -> None:
        a, e = math.radians(azimuth), math.radians(elevation)
        self.ca, self.sa, self.se, self.ce = math.cos(a), math.sin(a), math.sin(e), math.cos(e)
        n = math.sqrt(self.sa ** 2 + self.ca ** 2 + (self.se / self.ce) ** 2)
        self.view = (self.sa / n, self.ca / n, (self.se / self.ce) / n)  # unit vector towards the viewer
        self.scale, self.ox, self.oy = 1.0, 0.0, 0.0

    def raw(self, p):
        x, y, z = p
        u = x * self.ca - y * self.sa
        v = x * self.sa + y * self.ca
        return (u, v * self.se - z * self.ce)

    def faces_viewer(self, n) -> bool:
        return sum(a * b for a, b in zip(n, self.view)) > 1e-9

    def __call__(self, p):
        X, Y = self.raw(p)
        return (X * self.scale + self.ox, Y * self.scale + self.oy)


def f(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def style(s: dict, fill: str = "#fff") -> str:
    fill = NEW_FILL if s.get("new") else fill
    dash = f' stroke-dasharray="{f(6)} {f(5)}"' if s.get("dash") else ""
    w = THIN if s.get("dash") else LINE
    return f'fill="{fill}" stroke="#111" stroke-width="{f(w)}" stroke-linejoin="round" stroke-linecap="round"{dash}'


# --------------------------------------------------------------------------- solids

def sample_points(s: dict) -> list:
    t = s["type"]
    if t == "cyl":
        x, y, z = s["at"]
        r, r2, h = s["r"], s.get("r2", s["r"]), s["h"]
        pts = []
        for k in range(16):
            a = 2 * math.pi * k / 16
            pts += [(x + r * math.cos(a), y + r * math.sin(a), z), (x + r2 * math.cos(a), y + r2 * math.sin(a), z + h)]
        return pts
    if t == "box":
        x, y, z = s["at"]
        w, d, h = s["size"]
        return [(x + i * w, y + j * d, z + k * h) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    if t == "ring":
        x, y, z = s["at"]
        r = s["r"] + s.get("w", 4) / 2
        return [(x + r * math.cos(a), y + r * math.sin(a), z) for a in [2 * math.pi * k / 16 for k in range(16)]]
    if t == "poly":
        return [tuple(p) for p in s["points"]]
    if t == "circle":
        return circle_points(s, 12)
    raise ValueError(f"unknown solid type {t!r}")


def ellipse(P: Proj, centre, r: float) -> tuple[float, float, float, float]:
    """A horizontal circle projects to an axis-aligned ellipse under this camera."""
    X, Y = P(centre)
    return X, Y, r * P.scale, r * P.se * P.scale


def draw_holes(P: Proj, s: dict, top_z: float, origin) -> list[str]:
    out = []
    for hole in s.get("holes", []):
        hx, hy = hole["at"]
        X, Y, rx, ry = ellipse(P, (origin[0] + hx, origin[1] + hy, top_z), hole["r"])
        out.append(f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="{f(rx)}" ry="{f(ry)}" fill="#fff" stroke="#111" stroke-width="{f(THIN)}"/>')
    return out


def draw_cyl(P: Proj, s: dict) -> list[str]:
    x, y, z = s["at"]
    r, r2, h = s["r"], s.get("r2", s["r"]), s["h"]
    Xb, Yb, rxb, ryb = ellipse(P, (x, y, z), r)
    Xt, Yt, rxt, ryt = ellipse(P, (x, y, z + h), r2)
    st = style(s)
    out = []
    if r2 > 0:
        d = (f"M{f(Xb - rxb)} {f(Yb)} A{f(rxb)} {f(ryb)} 0 0 0 {f(Xb + rxb)} {f(Yb)} "
             f"L{f(Xt + rxt)} {f(Yt)} A{f(rxt)} {f(ryt)} 0 0 0 {f(Xt - rxt)} {f(Yt)} Z")
        out.append(f'<path d="{d}" {st}/>')
        out.append(f'<ellipse cx="{f(Xt)}" cy="{f(Yt)}" rx="{f(rxt)}" ry="{f(ryt)}" {st}/>')
    else:  # cone to a point
        d = f"M{f(Xb - rxb)} {f(Yb)} A{f(rxb)} {f(ryb)} 0 0 0 {f(Xb + rxb)} {f(Yb)} L{f(Xt)} {f(Yt)} Z"
        out.append(f'<path d="{d}" {st}/>')
    out += draw_holes(P, s, z + h, (x, y))
    return out


def draw_box(P: Proj, s: dict) -> list[str]:
    x, y, z = s["at"]
    w, d, h = s["size"]
    V = {(i, j, k): (x + i * w, y + j * d, z + k * h) for i in (0, 1) for j in (0, 1) for k in (0, 1)}
    faces = [  # (corner keys in order, outward normal in model space)
        ([(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)], (0, 0, 1)),
        ([(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)], (0, 0, -1)),
        ([(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)], (1, 0, 0)),
        ([(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)], (-1, 0, 0)),
        ([(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)], (0, 1, 0)),
        ([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)], (0, -1, 0)),
    ]
    out = []
    for keys, n in faces:
        if not P.faces_viewer(n):
            continue
        pts = " ".join(f"{f(a)},{f(b)}" for a, b in (P(V[k]) for k in keys))
        out.append(f'<polygon points="{pts}" {style(s)}/>')
    out += draw_holes(P, s, z + h, (x, y))
    return out


def draw_ring(P: Proj, s: dict) -> list[str]:
    X, Y, rx, ry = ellipse(P, s["at"], s["r"])
    w = s.get("w", 4) * P.scale
    return [f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="{f(rx)}" ry="{f(ry)}" fill="none" stroke="#111" stroke-width="{f(w + 2 * LINE)}"/>',
            f'<ellipse cx="{f(X)}" cy="{f(Y)}" rx="{f(rx)}" ry="{f(ry)}" fill="none" stroke="{NEW_FILL if s.get("new") else "#fff"}" stroke-width="{f(w)}"/>']


def draw_poly(P: Proj, s: dict) -> list[str]:
    pts = " ".join(f"{f(a)},{f(b)}" for a, b in (P(p) for p in s["points"]))
    w = s.get("w", 4) * P.scale
    dash = f' stroke-dasharray="{f(8)} {f(6)}"' if s.get("dash") else ""
    if s.get("dash"):  # hidden / alignment line: a single thin dashed line
        return [f'<polyline points="{pts}" fill="none" stroke="#111" stroke-width="{f(THIN)}" stroke-linejoin="round"{dash}/>']
    return [f'<polyline points="{pts}" fill="none" stroke="#111" stroke-width="{f(w + 2 * LINE)}" stroke-linejoin="round" stroke-linecap="round"/>',
            f'<polyline points="{pts}" fill="none" stroke="{NEW_FILL if s.get("new") else "#fff"}" stroke-width="{f(w)}" stroke-linejoin="round" stroke-linecap="round"/>']


def circle_points(s: dict, n: int = 36) -> list:
    """Points of a circle of radius r centred at `at`, in the plane perpendicular to `normal`."""
    cx, cy, cz = s["at"]
    nx, ny, nz = s.get("normal", [0, 0, 1])
    ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
    nx, ny, nz = nx / ln, ny / ln, nz / ln
    ax = (0, 0, 1) if abs(nz) < 0.9 else (1, 0, 0)          # any vector not parallel to the normal
    u = (ny * ax[2] - nz * ax[1], nz * ax[0] - nx * ax[2], nx * ax[1] - ny * ax[0])
    lu = math.sqrt(sum(c * c for c in u))
    u = tuple(c / lu for c in u)
    v = (ny * u[2] - nz * u[1], nz * u[0] - nx * u[2], nx * u[1] - ny * u[0])
    r = s["r"]
    return [(cx + r * (math.cos(t) * u[0] + math.sin(t) * v[0]),
             cy + r * (math.cos(t) * u[1] + math.sin(t) * v[1]),
             cz + r * (math.cos(t) * u[2] + math.sin(t) * v[2])) for t in (2 * math.pi * k / n for k in range(n))]


def draw_circle(P: Proj, s: dict) -> list[str]:
    """A hole or round feature on any face (e.g. a cable hole in a cone side)."""
    pts = " ".join(f"{f(a)},{f(b)}" for a, b in (P(p) for p in circle_points(s)))
    return [f'<polygon points="{pts}" {style(s)}/>']


DRAW = {"cyl": draw_cyl, "box": draw_box, "ring": draw_ring, "poly": draw_poly, "circle": draw_circle}


def render(model: dict, width: float) -> tuple[str, dict]:
    cam = model.get("camera", {})
    P = Proj(cam.get("azimuth", 45.0), cam.get("elevation", ISO_ELEV))
    solids = model.get("solids", [])
    pts = [P.raw(p) for s in solids for p in sample_points(s)] + [P.raw(tuple(p)) for p in model.get("anchors", {}).values()]
    if not pts:
        sys.exit("model has no solids")
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = 0.06
    span_x, span_y = max(xs) - min(xs) or 1, max(ys) - min(ys) or 1
    P.scale = width * (1 - 2 * pad) / span_x
    height = span_y * P.scale / (1 - 2 * pad)
    P.ox = -min(xs) * P.scale + width * pad
    P.oy = -min(ys) * P.scale + height * pad
    body = []
    for s in solids:
        body += DRAW[s["type"]](P, s)
    anchors = {k: [round(c, 1) for c in P(tuple(v))] for k, v in model.get("anchors", {}).items()}
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(width)} {f(height)}" width="{f(width)}" height="{f(height)}">\n'
           + "\n".join(body) + "\n</svg>\n")
    return svg, {"scale_px_per_mm": round(P.scale, 4), "anchors": anchors}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--width", type=float, default=900)
    a = ap.parse_args()
    model = json.loads(a.model.read_text(encoding="utf-8"))
    svg, meta = render(model, a.width)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(svg, encoding="utf-8")
    Path(str(a.out) + ".anchors.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"OUTPUT {a.out}  scale {meta['scale_px_per_mm']} px/mm  anchors: {', '.join(meta['anchors']) or 'none'}")


if __name__ == "__main__":
    main()
