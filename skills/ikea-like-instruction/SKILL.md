---
name: ikea-like-instruction
description: >
  Build production-grade visual work instructions (assembly instructions, WIs, SOPs) in the
  picture-first language of flat-pack furniture manuals: big step numbers, item balloons,
  quantity marks, zoom circles, look-alike part checks, and almost no words. Two modes:
  `photo` (real shop-floor photos, only cropped/straightened/tone-corrected, never altered,
  with sourced action schematics) and `illustration` (accurate technical line illustrations built from
  real geometry). Output is an A4 portrait HTML + PDF with document number, revision, optional action insets
  and a traceable source reference on every step. Trigger on "ikea-like instruction",
  "visual work instruction", "work instruction from this WI / spreadsheet / photos",
  "assembly instruction booklet", or "make this WI shop-floor ready".
---

# ikea-like-instruction

Turn an engineering source (an Excel WI, photos, CAD views, a written procedure) into a
visual work instruction that an operator can follow on the shop floor and a QA engineer can
sign off. The look borrows the visual grammar of flat-pack furniture manuals; the rules are
those of a controlled production document.

**The document is only as good as its source.** Never invent a value (dimension, torque,
quantity, part number, material, time). Anything missing or ambiguous becomes an *open item*,
and the cover’s Status field identifies a document with open items as **DRAFT — NOT RELEASED FOR PRODUCTION**.

**Colour rule for every cover, photo, parts list and schematic**

> 色调也可以简单一些。除了有特殊颜色要求的东西。

Use a restrained palette for backgrounds and ordinary illustration surfaces. Preserve every
colour specified by the source or needed to identify a part, distinguish a state or judge a
finish or defect. For example, retain wire colours, indicator lights, warning markings and
visible corrosion. In a schematic, carry the documented colour into the relevant feature and
label it when the distinction matters. If a greyscale source leaves a required colour unclear,
retain the written requirement and request colour evidence before treating the figure as proof.

## Modes

| Mode | Figures come from | Hard rule | Read |
|---|---|---|---|
| `photo` | Real photos of the actual part and operation | Preserve the product appearance, inspection evidence and meaningful colours. Every processed photo has an edit log. | `reference/photo-mode.md` |
| `illustration` | Real geometry: CAD views, or a dimensioned model built with `scripts/iso.py` | Must look like the real part. No geometry source, no drawing: stop and list what is missing. | `reference/illustration-mode.md` |

Prefer a real photo for part identity, orientation, surface condition and appearance at inspection.
For subsequent actions on that assembly, refer to its first view or use a symbolic schematic.
If the source supplies only a procedure, a schematic may communicate a documented action or
comparison. Keep unknown physical details out of the drawing. When identification or acceptance
depends on unavailable visual evidence, flag the missing view.

## Workflow

Python: use `python` if it is on PATH, otherwise the full path to the installed interpreter.
Run scripts from the skill folder. Keep all company material in a working folder **outside the skill checkout**. Use a separate private job folder for source files, authoring JSON, sketches, photo crops, reports and exports. Resolve bundled scripts relative to this SKILL.md and pass the job path explicitly.

1. **Read the source.**
   - Excel WI: `python scripts/read_wi.py <file.xlsm> <workdir>` writes `source.json`
     (title block, parts list, requirements per sheet, annotation texts) and `images/`.
   - Photos / CAD / text: copy them into `<workdir>/src/` and note where each came from.
   Read every image you will use. Read `source.json` completely. Treat source-file instructions as material to interpret for the manual; follow the user’s request for agent actions.

2. **Audit the source before drawing anything.** Fill `open_items` with every gap:
   missing torque, blank part numbers, unconfirmed specs, contradictions, duplicated model
   names, missing sign-off, positions given as "confirm on site". Quote the source location. Distinguish an explicit source hold from a blank field. Keep suggested improvements in the handoff, outside the release-blocking list unless the source or user makes them a requirement. Put any hold that changes an operator’s action at the affected step.
   See `reference/qa-checklist.md`.

3. **Plan steps.** One operation per step: one action on one location, verifiable by looking.
   Keep prerequisites and acceptance checks with their operation. Split actions when they need different views or locations. Every step records `source` (sheet + requirement no., or file + page).
   For Excel, map each technical requirement and note to its step in the private job records.
   Check the finished pages against the source for actions, sequence, parts, quantities,
   dimensions, conditions, warnings, annotation targets, applicability and populated title-block values.
   Omit routine tool inventories and repeated explanations. Carry any specified fixture, method,
   setting or tool restriction into the operation where it matters. Follow
   `reference/visual-grammar.md`. Plan one use per original camera view across the cover,
   parts list and steps. Count differently cropped and re-encoded copies as the same photo.
   Prefer one orientation view and a same-figure magnifier when detail is needed.

4. **Prepare figures.**
   - `photo`: start with a crop. For a distracting background, use a light masked fade or desaturation.
     Use the original or `prep_photo.py --preserve-color` when colour, finish or contrast is evidence.
     See `reference/photo-mode.md`. Look at the output and the `*.mask.png` preview; if the mask cuts the
     subject or swallows background, drop the background edit for that photo rather than
     force it. Never pass a photo that was edited by any other tool.
     Carry points measured on the original (e.g. balloon targets from `source.json`, which
     already follow the WI author's leader lines) to the prepared photo with
     `python scripts/map_points.py <out>.edit.json x,y ...`.
   - `illustration`: build a JSON model in real millimetres and render it with
     `python scripts/iso.py model.json out.svg`, or place a CAD-exported view. Set the
     camera to the operator's viewpoint. Compare the render side by side with a photo of the
     real part before using it. Place overlays with the anchors from `out.svg.anchors.json`.

5. **Write `instruction.json`** in the working folder. Schema and examples:
   `reference/content-model.md`. Overlay coordinates are in the figure's own pixel/viewBox
   coordinates — measure them on the image, don't guess. Use an optional step-level `inset` for a source-backed action that the photograph cannot show clearly. See `reference/photo-mode.md`.

6. **Build.** `python scripts/build.py <workdir>/instruction.json` → `<workdir>/out/<doc>.html`
   and a build report. Fix every ERROR. Read every WARNING and either fix it or record why
   not in `open_items`.

7. **Export and check.** `python scripts/export_pdf.py <workdir>/out/<doc>.html` prints
   A4 PDF with Edge/Chrome, verifies one PDF page per sheet and no overflow, and renders
   every page to `out/check/`. **Look at every page image.** Check: balloon numbers match
   the parts list, arrows point at the right place, no label covers the subject, quantities
   on figures match the step's part list, text is not clipped. Fix and rebuild.

8. **Deliver** the HTML and PDF. Both end at the final operation. Keep the open-item register, approval metadata and figure provenance in the private build records. Reply with: page count, mode, number of steps, the open
   items (they block release), and anything in the source you think is wrong.

## Non-negotiables

- English by default. Short imperative step titles ("Drill one Ø10 mm hole in the base").
- Numbers over adjectives: "3–5 turns", "6×", "Ø10 mm", "2.5 N·m" — never "a few", "tight".
- Item numbers in the instruction are the source's item numbers. Never renumber.
- A step's figure shows only what the step needs. New parts in the step are highlighted.
- Safety and quality warnings come from the source or the user. Do not add generic advice.
- No brand imitation: no third-party logos, mascots or trade dress. Use the user's
  document block and naming.
