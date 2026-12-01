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
- Cover with document block and release status; illustrated parts sheet; one or two steps per sheet.
- Every step: source reference, figure with overlays, part IDs and quantities, quality checks (Q),
  notes (ⓘ), warnings (⚠) from the source only, optional look-alike and ✓/✕ panels.
- Keep source-specified process settings at the point of use. Omit routine tool inventories and repeated explanations. Reconcile workbook requirements against the printed steps.
- An original photo establishes appearance or location once. Source-backed action sketches can accompany it or occupy subsequent steps. The build report flags reuse across crops and records justified exceptions.
- Colour-sensitive photos can retain their profiles and subject pixels through cropping and gentle background treatment with `--preserve-color`. The booklet ends on the final operation. The build report lists open items and figure sources; the private job retains revision and approval records.

## Install

Claude Code and OpenAI Codex use the same `skills/ikea-like-instruction` folder,
`SKILL.md`, Python scripts and JSON format. Copy the complete folder into the skills
directory discovered by your client, or point the agent at its SKILL.md in the checkout.
For example, use `~/.claude/skills/ikea-like-instruction` for Claude Code and
`~/.agents/skills/ikea-like-instruction` for Codex. The workflow runs locally with
Python 3.10+ and requires no model-provider SDK or API key for the build scripts.

From the checkout, install the Python dependencies in your chosen environment:

```shell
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

Use a separate private folder outside this checkout for source workbooks, reference manuals, photos, job-specific sketches, JSON, builds and review records. Only reusable skill code, documentation and generic assets belong here.

## License

MIT — see [LICENSE](LICENSE). The license covers the skill (code, template and documentation),
not the instructions you produce with it or the source material you feed it.
