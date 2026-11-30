# Photo mode

Figures are real photos of the real part and operation. The goal is a cleaner, more
consistent photo that is still evidence of what the part looks like. An operator must be able
to hold the part next to the page and see the same thing.

## Allowed edits (and only these)

| Kind | Edit | `prep_photo.py` option |
|---|---|---|
| Geometric | crop | `--crop x,y,w,h` |
| Geometric | rotate / level the horizon | `--rotate deg` |
| Geometric | perspective straightening of a flat face | `--perspective x1,y1,x2,y2,x3,y3,x4,y4` |
| Global tone | auto levels, white balance, exposure, contrast | `--auto-level`, `--wb gray`, `--exposure EV`, `--contrast k` |
| Background | fade / grey / blur the background **outside** the subject mask | `--subject x,y,w,h` + `--background fade\|grey\|blur` |
| Size | downscale for the document | `--max-size px` |

Global tone edits apply to the whole image equally, so they change pixel values but not
content. Background edits never touch pixels inside the subject mask; the script verifies
this and refuses to write output if any subject pixel changed.

## Never

- Retouch, clone, heal, paint, inpaint, or generate pixels in the subject.
- Remove or add screws, cables, sealant, labels or damage.
- Replace the background with something that wasn't there.
- Combine two photos into one figure without a visible divider.
- Use a photo of a different variant, model or revision than the document covers, unless
  it is labelled as such and recorded as an open item.
- Edit photos in another tool and pass them in as originals.

## Choosing and preparing a view

Inventory camera views before laying out pages. Give each original one job across cover,
parts, comparison panels and steps. A mirrored view, crop or re-encoding can depict the
same exposure. Compare thumbnails as well as original checksums. Prefer a cross-reference,
one magnifier on the first view, or a separate sketch. When repeating a view is necessary
for an inspection decision, record the reason in the repeated item's `repeat_reason`.

Begin with framing. Protect adjacent features needed to identify the location as well as
markings, thin wires, surface texture, cracks, discolouration and edges used for inspection.
For colour-coded components, finishes, indicator states and defect acceptance, retain the
original or use `--preserve-color` with lossless PNG. This option accepts ordinary 8-bit
RGB or greyscale JPEG/PNG, retains embedded colour profiles, uses upright image coordinates,
and keeps source resolution. For a backdrop edit it protects the entire `--subject` rectangle.
Start with `--background fade --strength 0.2` or less. Compare the output, mask and original
at inspection size. Keep the original framing or crop alone if the background also carries
evidence. Use the source's colour code, reference sample or measurement for a specified colour match.

## Traceability

`prep_photo.py` writes, next to each output:

- `<name>.edit.json`: source file, SHA-256 of source and output, every operation with its
  parameters in order, tool versions, time.
- `<name>.mask.png` (when a background edit ran): the mask outline drawn on the photo, for
  review.

`build.py` refuses a `photo` figure without an `.edit.json` unless the figure says
`"unedited": true`. The build report lists every figure with its source file.

## Taking good source photos (pass this to whoever shoots them)

- One operation per photo, shot from where the operator stands.
- Fill the frame with the work area; keep the whole relevant part in view.
- Even light, no flash glare on white parts. Plain background if possible.
- Shoot the finished state and, for critical steps, the before state from the same position.
- Shoot a close-up for each detail you want a zoom circle of, or a photo sharp enough to
  crop it from.
- Include a ruler or a known dimension in parts-list photos if the parts must be shown 1:1.

## Overlays on photos

Overlays are drawn by `build.py` as a separate layer from `instruction.json`: balloons,
arrows, zoom circles, region boxes, count marks, labels, sealant paths. They never get
burned into the photo file. Line art of a structure (e.g. a hidden bracket) may be overlaid
as dashed line work, clearly distinguishable from the photo.

## Small action insets

Use the photo for location and the inset for a single action or relationship, such as
repeating a fixing, closing a sealant loop or wrapping a joint. Choose a close-up when the
operator only needs to identify a surface feature. Add an inset when it contributes a
direction, count, path or finished state that is difficult to read in the photograph.

Draw an original, plain black-on-white SVG in the private job folder. Use a viewBox,
self-contained vector paths, a short caption and, when useful, a dashed alignment guide.
Use one representative fixing with the source count when several positions would overlap.
Keep arrows, hole patterns, quantities and part identity consistent with the source.
A schematic communicates the action; exact placement and dimensions require a drawing or datum.
Preserve the primary photograph and keep the inset in its own frame beside it. Record
the requirement or figure that supports the sketch in `steps[].inset.source`.

Use `figure.kind: schematic` for a full step when another photo would repeat the view.
Show the source-supported action or comparison. Use CAD or measured dimensions for
geometry-dependent checks. A schematic of a gauge reading, movement or count cannot
establish the observed condition of a particular product. Cite the source and caption the
meaning of the diagram. Keep binding colour names and codes from the source visible in text.
