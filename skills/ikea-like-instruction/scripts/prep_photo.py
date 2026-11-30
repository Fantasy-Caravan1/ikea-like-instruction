#!/usr/bin/env python3
"""Prepare a shop-floor photo for photo mode — with only the edits photo mode allows.

Order of operations is fixed: geometry -> global tone -> background -> resize.

    python prep_photo.py <in> <out> [options]

Geometry (coordinates are pixels of the INPUT image):
    --rotate DEG                 rotate counter-clockwise (use negative for clockwise)
    --perspective x1,y1,...,x4,y4  straighten the quad (TL,TR,BR,BL) of a flat face to a rectangle
    --crop x,y,w,h               crop (applied after rotate/perspective, in their output pixels)
Global tone (whole image, equally):
    --auto-level                 stretch levels (0.5% clip per channel, luminance-preserving)
    --wb gray                    gray-world white balance
    --exposure EV                exposure in stops, e.g. 0.3
    --contrast K                 contrast factor around mid-grey, e.g. 1.1
Background (pixels OUTSIDE the subject mask only):
    --subject x,y,w,h            rectangle containing the whole subject (after crop), seeds the mask
    --background fade|grey|blur  how to simplify the background
    --strength 0..1              background strength (default 0.6)
Output:
    --max-size PX                longest side (default 1600)

Writes <out>, <out>.edit.json (traceability log) and, with --background, <out>.mask.png
(mask outline for review). Refuses to write if any subject pixel changed in the background step.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nums(s: str, n: int) -> list[float]:
    v = [float(x) for x in s.split(",")]
    if len(v) != n:
        raise argparse.ArgumentTypeError(f"expected {n} comma-separated numbers, got {len(v)}")
    return v


def read_image(path: Path) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)  # handles non-ASCII paths on Windows
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        sys.exit(f"cannot read image: {path}")
    return img


def write_image(path: Path, img: np.ndarray) -> None:
    ext = path.suffix.lower()
    params = [cv2.IMWRITE_JPEG_QUALITY, 92] if ext in (".jpg", ".jpeg") else []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        sys.exit(f"cannot encode {path}")
    buf.tofile(str(path))


# --------------------------------------------------------------------------- operations

def op_rotate(img, deg):
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
    cos, sin = abs(m[0, 0]), abs(m[0, 1])
    nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
    m[0, 2] += nw / 2 - w / 2
    m[1, 2] += nh / 2 - h / 2
    return cv2.warpAffine(img, m, (nw, nh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def op_perspective(img, quad):
    q = np.array(quad, dtype=np.float32).reshape(4, 2)
    w = int(max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3])))
    h = int(max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1])))
    dst = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float32)
    return cv2.warpPerspective(img, cv2.getPerspectiveTransform(q, dst), (w, h), flags=cv2.INTER_CUBIC)


def op_crop(img, rect):
    x, y, w, h = (int(round(v)) for v in rect)
    H, W = img.shape[:2]
    x, y = max(0, x), max(0, y)
    w, h = min(w, W - x), min(h, H - y)
    if w <= 0 or h <= 0:
        sys.exit("crop rectangle is outside the image")
    return img[y:y + h, x:x + w].copy()


def op_auto_level(img):
    # same linear stretch on all channels (based on luminance) so colours do not shift
    lum = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lo, hi = np.percentile(lum, 0.5), np.percentile(lum, 99.5)
    if hi - lo < 10:
        return img, {"skipped": "flat image"}
    out = np.clip((img.astype(np.float32) - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)
    return out, {"black": float(lo), "white": float(hi)}


def op_wb_gray(img):
    f = img.reshape(-1, 3).astype(np.float32)
    means = f.mean(axis=0)
    gains = means.mean() / np.maximum(means, 1)
    out = np.clip(img.astype(np.float32) * gains, 0, 255).astype(np.uint8)
    return out, {"gains_bgr": [round(float(g), 4) for g in gains]}


def op_exposure(img, ev):
    return np.clip(img.astype(np.float32) * (2.0 ** ev), 0, 255).astype(np.uint8)


def op_contrast(img, k):
    return np.clip((img.astype(np.float32) - 128.0) * k + 128.0, 0, 255).astype(np.uint8)


def subject_mask(img, rect):
    """GrabCut seeded with the subject rectangle; dilated so the subject edge is never touched."""
    x, y, w, h = (int(round(v)) for v in rect)
    mask = np.zeros(img.shape[:2], np.uint8)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img, mask, (x, y, w, h), bgd, fgd, 5, cv2.GC_INIT_WITH_RECT)
    m = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    # keep the connected components that touch the centre region of the rectangle, fill holes
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m)
    keep = np.zeros_like(m)
    min_area = 0.002 * m.size
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= min_area:
            keep[labels == i] = 255
    contours, _ = cv2.findContours(keep, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    filled = np.zeros_like(keep)
    cv2.drawContours(filled, contours, -1, 255, thickness=cv2.FILLED)
    margin = max(3, int(0.012 * max(img.shape[:2])))
    return cv2.dilate(filled, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1, 2 * margin + 1)))


def op_background(img, mask, mode, strength):
    bg = img.astype(np.float32)
    if mode == "fade":
        grey = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR).astype(np.float32)
        bg = (grey * 0.5 + bg * 0.5) * (1 - strength) + 255.0 * strength
    elif mode == "grey":
        grey = cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR).astype(np.float32)
        bg = grey * (1 - strength * 0.5) + 235.0 * strength * 0.5
    elif mode == "blur":
        k = max(3, int(0.02 * max(img.shape[:2])) | 1)
        bg = cv2.GaussianBlur(img, (k, k), 0).astype(np.float32) * (1 - strength * 0.4) + 255.0 * strength * 0.4
    else:
        sys.exit(f"unknown background mode {mode}")
    # soft transition only on the background side of the mask edge
    outside = (mask == 0).astype(np.uint8)
    dist = cv2.distanceTransform(outside, cv2.DIST_L2, 3)
    ramp = np.clip(dist / max(4.0, 0.01 * max(img.shape[:2])), 0, 1)[..., None]
    out = img.astype(np.float32) * (1 - ramp) + bg * ramp
    out = out.astype(np.uint8)
    out[mask > 0] = img[mask > 0]
    return out


def mask_preview(img, mask):
    prev = img.copy()
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    t = max(2, int(0.004 * max(img.shape[:2])))
    cv2.drawContours(prev, contours, -1, (0, 0, 255), t)
    return prev


# --------------------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--rotate", type=float)
    ap.add_argument("--perspective", type=lambda s: nums(s, 8))
    ap.add_argument("--crop", type=lambda s: nums(s, 4))
    ap.add_argument("--auto-level", action="store_true")
    ap.add_argument("--wb", choices=["gray"])
    ap.add_argument("--exposure", type=float)
    ap.add_argument("--contrast", type=float)
    ap.add_argument("--subject", type=lambda s: nums(s, 4))
    ap.add_argument("--background", choices=["fade", "grey", "blur"])
    ap.add_argument("--strength", type=float, default=0.6)
    ap.add_argument("--max-size", type=int, default=1600)
    a = ap.parse_args()
    if a.background and not a.subject:
        ap.error("--background needs --subject")

    img = read_image(a.src)
    log = {
        "source": str(a.src.resolve()),
        "source_sha256": sha256(a.src),
        "source_size": [int(img.shape[1]), int(img.shape[0])],
        "operations": [],
        "policy": "photo-mode: geometric and global tone edits only; background edits outside the subject mask; subject never retouched",
        "tools": {"opencv": cv2.__version__, "numpy": np.__version__},
        "time": dt.datetime.now().isoformat(timespec="seconds"),
    }
    ops = log["operations"]
    H = np.eye(3)  # source pixel -> output pixel, accumulated over geometric operations
    if a.rotate:
        h0, w0 = img.shape[:2]
        img = op_rotate(img, a.rotate)
        m = cv2.getRotationMatrix2D((w0 / 2, h0 / 2), a.rotate, 1.0)
        m[0, 2] += img.shape[1] / 2 - w0 / 2
        m[1, 2] += img.shape[0] / 2 - h0 / 2
        H = np.vstack([m, [0, 0, 1]]) @ H
        ops.append({"op": "rotate", "deg": a.rotate})
    if a.perspective:
        q = np.array(a.perspective, dtype=np.float32).reshape(4, 2)
        img = op_perspective(img, a.perspective)
        w1, h1 = img.shape[1], img.shape[0]
        dst = np.array([[0, 0], [w1 - 1, 0], [w1 - 1, h1 - 1], [0, h1 - 1]], dtype=np.float32)
        H = cv2.getPerspectiveTransform(q, dst) @ H
        ops.append({"op": "perspective", "quad": a.perspective})
    if a.crop:
        img = op_crop(img, a.crop)
        H = np.array([[1, 0, -max(0, round(a.crop[0]))], [0, 1, -max(0, round(a.crop[1]))], [0, 0, 1]], dtype=float) @ H
        ops.append({"op": "crop", "rect": a.crop})
    if a.auto_level:
        img, info = op_auto_level(img)
        ops.append({"op": "auto_level", **info})
    if a.wb:
        img, info = op_wb_gray(img)
        ops.append({"op": "white_balance", "method": a.wb, **info})
    if a.exposure:
        img = op_exposure(img, a.exposure)
        ops.append({"op": "exposure", "ev": a.exposure})
    if a.contrast:
        img = op_contrast(img, a.contrast)
        ops.append({"op": "contrast", "k": a.contrast})
    mask = None
    if a.background:
        mask = subject_mask(img, a.subject)
        before = img.copy()
        img = op_background(img, mask, a.background, a.strength)
        changed = int(np.count_nonzero(np.any(img[mask > 0] != before[mask > 0], axis=-1)))
        if changed:
            sys.exit(f"REFUSED: background step changed {changed} subject pixels")
        ops.append({"op": "background", "mode": a.background, "strength": a.strength, "subject_rect": a.subject,
                    "mask": "grabcut+fill+dilate", "subject_pixels": int(np.count_nonzero(mask)),
                    "subject_pixels_changed": 0})
    h, w = img.shape[:2]
    s = a.max_size / max(h, w)
    if s < 1:
        img = cv2.resize(img, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        if mask is not None:
            mask = cv2.resize(mask, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        H = np.diag([s, s, 1.0]) @ H
        ops.append({"op": "resize", "scale": round(s, 5)})
    log["source_to_output"] = [[round(float(v), 8) for v in row] for row in H]

    a.out.parent.mkdir(parents=True, exist_ok=True)
    write_image(a.out, img)
    log["output"] = a.out.name
    log["output_size"] = [int(img.shape[1]), int(img.shape[0])]
    log["output_sha256"] = sha256(a.out)
    Path(str(a.out) + ".edit.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    if mask is not None:
        write_image(Path(str(a.out) + ".mask.png"), mask_preview(img, mask))
    print(f"OUTPUT {a.out}  {img.shape[1]}x{img.shape[0]}  ops: {', '.join(o['op'] for o in ops) or 'none'}")


if __name__ == "__main__":
    main()
