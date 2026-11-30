# Visual grammar

Rules distilled from studying flat-pack furniture assembly booklets, adapted for controlled
production documents. Each rule exists because it removes a way for an operator to get the
step wrong.

## 1. One sheet, one idea

- A4 portrait. One step per sheet when the figure needs detail; two steps per sheet
  (`size: "half"`) when both are simple. Never three.
- The step number is the biggest thing on the sheet (top-left). The title sits next to it.
- Words are a fallback, not the channel. A step must still be doable if the operator cannot
  read the text; the text exists for values a picture cannot carry (torque, time, spec) and
  for the inspector.
- Max 2 short lines of body text per step. More text means another step or a note.

## 2. The parts list is a counting tool

- Every item appears once in the parts list, with its source item number in a circled
  balloon, quantity (`6×`, `as req.`), part number, and torque if it applies.
- Show each part as a picture: a crop of the real part (`photo`) or an accurate drawing
  (`illustration`). Small hardware is shown at 1:1 scale when the scale is known, so it can be
  laid on the page and compared.
- Group hardware the way it arrives (bag, box, kit) when the source says so, and show the
  group's mark at the step where it is opened.

## 3. Each step lists what it consumes

- Keep item IDs and quantities traceable to the parts list. Use a count mark at the location
  when it helps the operator identify repeated work.
- Keep routine tools out of the booklet. Put a source-specified fixture, bit size, torque,
  method or restriction beside the operation. Retain all workbook instructions, including
  conditions that an experienced operator might otherwise assume.
- Omit prose that explains the legend again, describes a visible photo or repeats the title.
  Verify coverage against the workbook before delivering.

## 4. Point, don't describe

- **Balloons**: circled item number with a thin leader line to the part.
- **Motion arrow**: solid arrow for "push / insert / move here". Curved arrow for rotation,
  drawn in the direction of rotation.
- **Dashed line**: alignment, "goes into", hidden path, optional.
- **Zoom circle**: a circle on the detail, a thin leader, and a larger circle showing it
  magnified. Use a sequence of 2–3 zoom circles left-to-right for "insert → turn → done".
- **Region box**: dashed rectangle for "this area" (e.g. all six fixing points).
- **Count mark**: `6×` placed beside the location, not inside the part.

## 5. Show the wrong way next to the right way

- **Look-alike check**: when two parts look similar (screw lengths, dowel sizes, two
  sealants), show both side by side; cross out the wrong one. Put it on the step where the
  confusion happens, not in a general page.
- **✓ / ✕ pairs**: the correct result next to the most likely wrong result, same viewpoint.
  The ✕ caption names the consequence ("water gets under the base").
- Use these only for real failure modes from the source, QA history or the user.

## 6. Keep the viewpoint still

- Keep the same viewpoint across consecutive steps on the same assembly; when it must change,
  change it at a sub-assembly boundary or show a small orientation figure.
- Highlight what is new in this step (light grey fill in illustrations, a dashed outline or
  a balloon in photos). What was already done stays plain.
- Build sub-assemblies in their own section, then show them arriving at the main assembly.

For a cover illustration, compare the silhouette with the source photograph at the same
viewpoint and scale. Check the widest points, the height-to-width ratio and how the features
align. A circular face reads as a circle face-on and as an ellipse in an oblique view.
Project concentric features from the same part axis. Use subtle grey shading to distinguish
visible steps and lips, and omit details the source cannot establish. The cover identifies
the assembly; dimensional checks require a measured drawing or datum.

Carry the verified part geometry into the parts list and operation drawings. Keep the
same opening, rim, proportions and material shading across views. For a loose part,
choose an angle that reveals the features hidden after assembly. Check small pictures
at their printed size. If applying material to one of several adjacent features, outline
the full target on the real photo and show the finished state in the companion sketch.
Match the contact face and the extent of coverage to fixed landmarks visible in both views,
such as a flange edge or a cable entry. Where adjacent materials look alike, identify each
from its source callout or process step. Show coatings, wraps and fixings in the state they
have reached at the depicted step.

## 7. People and handling

- Show a person only when handling matters: two people for heavy or long parts, a hand
  holding something in place, a protective surface under the work.
- A hand icon means "hold / press here". A finger-press icon with a click means "until it
  clicks".

## 8. Symbols with fixed meaning

| Symbol | Meaning |
|---|---|
| ⓘ | Information: correct orientation, what it should look like |
| ⚠ | Safety or damage risk — from the source only |
| ✓ / ✕ | Correct / wrong |
| ① ② … | Source item numbers |
| `N×` | Quantity at this location |
| Q | Quality check the operator or inspector must confirm |

## 9. Line, type and colour

- Use neutral tones for line work, shading and backgrounds. Source-defined colours for
  identification, status, warnings and inspection take priority over the neutral palette.
  Keep every required colour when several are needed in the same view.
- Overlay line weight is constant relative to the figure (the build script scales it).
- Overlay text always sits on a white backing so it stays legible on photos.
- Fonts: a plain sans-serif. Numbers tabular. Units always with a space: `10 mm`, `2.5 N·m`.

## 10. The document is controlled

Every sheet carries document number, title, revision and `page / total`. End the booklet
at the last operation. Retain source references and action-critical holds on the relevant
steps. Open items keep the document in DRAFT and are itemized in the private build report.
