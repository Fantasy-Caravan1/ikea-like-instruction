# ikea-like-instruction

An agent skill that turns engineering sources — Excel work instructions, shop-floor photos,
CAD views — into **visual work instructions** an operator can follow and QA can sign off.

The look borrows the picture-first language of flat-pack furniture manuals: big step numbers,
item balloons, `6×` quantity marks, zoom circles, look-alike part checks, almost no words.
The rules are those of a controlled production document: every value traced to its source,
nothing invented, and anything missing listed as an open item that keeps the document in
**DRAFT** until it is resolved.

Not affiliated with or endorsed by IKEA.

## Two modes

| Mode | Figures | Rule |
|---|---|---|
| `photo` | Real photos of the real part | Only crop, straighten, tone and background edits. The subject is never retouched. Every photo carries an edit log with checksums; the background step refuses to run if it would change a subject pixel. |
| `illustration` | Technical line illustrations | Built from real geometry: CAD views, or a millimetre model rendered by `iso.py`. Estimated geometry is allowed only as a draft and is listed as an open item automatically. |

## What you get

- A4 portrait, self-contained HTML + PDF, one sheet per page.
- Document number, title, revision and `page / total` on every sheet.
- Cover with document block and release status; parts and tools sheet; one or two steps per sheet.
- Every step: source reference, figure with overlays, parts and tools used, quality checks (Q),
  notes (ⓘ), warnings (⚠) from the source only, optional look-alike and ✓/✕ panels.
- Open items sheet, revision history, sign-off block, and a list of every figure's source file.

## Install

Claude Code — copy the skill folder into your skills directory:

```powershell
Copy-Item -Recurse skills\ikea-like-instruction $HOME\.claude\skills\
```

Python 3.10+ with:

```powershell
python -m pip install -r requirements.txt
```

PDF export uses Microsoft Edge or Google Chrome in headless mode.

## Use

> Make an ikea-like instruction from `WI-012.xlsm`, photo mode.

> Turn these photos and this procedure into a visual work instruction, illustration mode,
> using the CAD views in `./cad`.

The agent follows `skills/ikea-like-instruction/SKILL.md`: read the source, audit it, plan the
steps, prepare figures, write `instruction.json`, build, export, and check every page.

## Layout

```
skills/ikea-like-instruction/
├── SKILL.md                    workflow and non-negotiables
├── reference/
│   ├── visual-grammar.md       the picture language and why each rule exists
│   ├── photo-mode.md           allowed edits, traceability, how to shoot source photos
│   ├── illustration-mode.md    geometry sources, iso.py model format, camera
│   ├── content-model.md        instruction.json schema, overlays, symbols
│   └── qa-checklist.md         source audit and release checks
├── assets/template.html        A4 print template, symbol library, layout self-check
└── scripts/
    ├── read_wi.py              Excel WI -> source.json + images (with balloon targets)
    ├── prep_photo.py           photo-mode processing with edit log
    ├── map_points.py           carry coordinates onto a prepared photo
    ├── iso.py                  millimetre model -> isometric line illustration
    ├── build.py                instruction.json -> HTML, with validation report
    └── export_pdf.py           HTML -> A4 PDF, page checks, page images for review
```

## Keep company data out of this repository

Work in a folder outside the repository, or in `work/` / `local/` (both ignored by git).
Source workbooks, photos and generated manuals should never be committed here.

## License

MIT — see [LICENSE](LICENSE). The license covers the skill (code, template and documentation),
not the instructions you produce with it or the source material you feed it.
