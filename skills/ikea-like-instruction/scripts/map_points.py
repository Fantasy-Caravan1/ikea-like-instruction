#!/usr/bin/env python3
"""Map points from a source photo to a prepared photo using its edit log.

    python map_points.py <out.jpg.edit.json> x,y [x,y ...]

Use it to carry coordinates measured on the original photo (e.g. balloon targets from
read_wi.py's source.json) onto the photo produced by prep_photo.py.
Points that fall outside the prepared photo are flagged.
"""
from __future__ import annotations

import json
import sys


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    log = json.load(open(sys.argv[1], encoding="utf-8"))
    H = log["source_to_output"]
    w, h = log["output_size"]
    for arg in sys.argv[2:]:
        x, y = (float(v) for v in arg.split(","))
        X = H[0][0] * x + H[0][1] * y + H[0][2]
        Y = H[1][0] * x + H[1][1] * y + H[1][2]
        Z = H[2][0] * x + H[2][1] * y + H[2][2]
        X, Y = X / Z, Y / Z
        flag = "" if 0 <= X <= w and 0 <= Y <= h else "  OUTSIDE"
        print(f"{arg} -> {X:.0f},{Y:.0f}{flag}")


if __name__ == "__main__":
    main()
