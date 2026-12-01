# Content model: `instruction.json`

`build.py` turns this file into the document. Paths are relative to the JSON file.
Fields marked * are required.

```jsonc
{
  "doc": {
    "number": "WI-001",            // * document number, printed on every sheet
    "title": "Antenna Installation", // * printed on every sheet
    "revision": "V1",              // *
    "mode": "photo",               // * "photo" | "illustration"
    "name": "ANTENNA",             //   big cover name (default: title in capitals)
    "date": "2026-11-30",
    "company": "Example Co.",      //   printed in the document block
    "models": ["Model A", "Model B"],
    "source": "WI-001.xlsm, sheets 1-5",  // what this document was built from
    "badges": ["9 steps", "1 operator"],  // cover badges — facts from the source only
    "cover_figure": { /* figure */ }
  },

  "parts": [
    {
      "item": 1,                   // * source item number — never renumber
      "name": "Antenna base",      // *
      "qty": 1,                    // * number or text ("as req.")
      "part_no": "",               //   blank → open item
      "torque": "",                //   e.g. "2.5 N·m"; blank is fine if not applicable
      "note": "",
      "image": "img/part-1.png",   //   picture of the part (crop or drawing)
      "symbol": "screw"            //   or a built-in symbol if no picture exists
    }
  ],

  "steps": [
    {
      "title": "Drill one Ø10 mm hole in the base",   // * imperative, ≤ 60 characters
      "source": "Sheet 01 · Req. 1",                   // * where this step comes from
      "size": "full",                                  //   "full" (default) | "half"
      "text": "Confirm the hole position first.",      //   ≤ 200 characters
      "figure": { /* figure */ },                      // *
      "inset": {                                       // optional secondary line sketch
        "src": "sketches/repeated-fixing.svg",
        "caption": "One screw per mounting hole",
        "source": "Sheet 02 · Req. 3",
        "placement": "below"                           // optional wide inset below the primary figure
      },
      "uses": [ { "item": 1, "qty": 1 } ],             //   items consumed or worked on
      "notes": ["…"],                                  //   ⓘ information
      "warnings": ["…"],                               //   ⚠ from the source only
      "checks": ["Hole edge is free of burrs"],        //   Q: quality checks
      "lookalike": [                                   //   look-alike part check
        { "label": "Screw 4.2 × 19", "image": "img/screw-19.png" },
        { "label": "Screw 4.2 × 25", "image": "img/screw-25.png", "wrong": true }
      ],
      "compare": {                                     //   ✓ / ✕ pair
        "ok": { "caption": "One unbroken bead", "figure": { } },
        "no": { "caption": "Gaps let water under the base", "figure": { } }
      }
    }
  ],

  "open_items": [ { "text": "Torque for item 3 not specified", "source": "Parts list" } ],
  "revisions":  [ { "rev": "V1", "date": "", "by": "", "change": "First issue" } ],
  "signoff": {
    "prepared": { "name": "", "date": "" },
    "checked":  { "name": "", "date": "" },
    "approved": { "name": "", "date": "" }
  }
}
```

A step with `uses` items counts toward the cross-check: for each item with a numeric `qty`,
the sum of `uses[].qty` over all steps must equal `parts[].qty` (items worked on in several
steps without being consumed again can set `"count": false` on the later uses).

## Figure

```jsonc
{
  "src": "img/step-01.jpg",   // * .jpg/.png (photo or render) or .svg (illustration/CAD)
  "kind": "photo",            //   defaults to doc.mode
  "unedited": false,          //   photo used as shot, no prep_photo.py → no edit log needed
  "geometry": "measured",     //   illustration: "cad" | "measured" | "estimated"
  "crop": [x, y, w, h],       //   show only this part of the image (in image pixels)
  "caption": "",
  "overlays": [ /* overlay */ ]
}
```

In a photo-first booklet a main figure can be a schematic:

```json
{"kind": "schematic", "src": "sketches/inspection.svg", "source": "Sheet 3, check 4", "caption": "Check the indicated clearance"}
```

Use a local self-contained SVG with a viewBox. Trace each operational detail to the cited
source. Use `kind: illustration` and the geometry field when physical geometry is required.
For a justified repeated camera view, add `repeat_reason` to the repeated figure, part or
look-alike picture. The build report groups edited photos by their original SHA-256 and
unedited photos by file content. Visually check independently encoded copies.

## Overlays

Coordinates are in the figure's own pixels (photos) or viewBox units (SVG), measured on the
*uncropped* image. Sizes (line weight, balloon radius, text) are scaled automatically so they
look the same on paper whatever the image resolution.

| `t` | fields | draws |
|---|---|---|
| `balloon` | `n`, `at` [x,y], optional `to` [x,y] | circled item number, leader line to `to` |
| `arrow` | `from`, `to`, optional `bend` (−1…1), `dash` | motion arrow (curved if `bend`) |
| `rotate` | `at`, `r`, `dir` "cw"/"ccw" | rotation arrow around a point |
| `zoom` | `from` [x,y,r], `at` [x,y,R] | magnifier circle of the same image |
| `box` | `rect` [x,y,w,h] | dashed region |
| `circle` | `at`, `r`, optional `dash` | ring around a point |
| `count` | `text` ("6×"), `at` | quantity mark |
| `label` | `text`, `at`, optional `anchor` start/middle/end | text on a white backing |
| `bead` | `points` [[x,y]…], optional `closed` | sealant / adhesive path |
| `line` | `points`, optional `dash` | plain or dashed line work |
| `mark` | `ok` true/false, `at` | ✓ or ✕ badge |
| `cross` | `rect` | large ✕ over an area (wrong example) |
| `svg` | `markup` | raw SVG in figure coordinates (last resort) |

## Built-in symbols

`drill`, `driver`, `caulk-gun`, `tape`, `knife`, `wrench`, `hand`, `screw`, `two-person`.

The printed booklet ends at the final step. Open-item details and inset sources appear in the build report. Revisions and approval metadata remain in the private job JSON.

Author source-mandated equipment and settings directly in step text. Older jobs may still link tool IDs from a step. Referenced specifications and explicitly sourced equipment names print as plain text. Routine tools have no printed list or pictograms.
