# QA checklist

Run this twice: on the **source** before planning (record source gaps and required confirmations; distinguish optional reviewer suggestions),
and on the **built PDF** before delivering.

## Source audit → `open_items`

- [ ] Every part has an item number, name, quantity.
- [ ] Every part has a part / drawing number.
- [ ] Every threaded fastener has a torque, or the source says why not.
- [ ] Every consumable (sealant, adhesive, tape) has a product/spec and an amount or bead size
      whose meaning is clear (width × height? diameter?).
- [ ] Every position ("drill here", "fix here") has a dimension or a reference feature.
- [ ] Cure / wait times are stated where a later step loads the joint.
- [ ] The model / variant list has no duplicates or typos.
- [ ] Notes in the source that say "confirm", "TBD", "check" — each one is an open item.
- [ ] Title block: document number, revision, date, prepared / checked / approved.
- [ ] Photos show the variant this document covers.

## Built document

- [ ] One PDF page per sheet; nothing clipped (`export_pdf.py` checks overflow).
- [ ] Every sheet: document number, title, revision, page / total.
- [ ] Every step has a source reference.
- [ ] Balloon numbers exist in the parts list; quantities on figures match the step's `uses`.
- [ ] Quantities add up across steps (`build.py` cross-check has no errors).
- [ ] Every photo figure has an edit log or is marked unedited.
- [ ] Each original camera view has one use, or a specific inspection reason for its repeat.
- [ ] The original and printed image agree on colour-coded features, labels, surface condition
      and defects. Mask boundaries leave surrounding landmarks and inspection evidence visible.
- [ ] Check each sketch's arrows, position, count, units and acceptance condition against its cited source.
- [ ] Every illustration figure has a geometry source; estimated geometry is an open item.
- [ ] Arrows point to the right feature; zoom circles show the right detail.
- [ ] No overlay hides the thing the operator needs to see.
- [ ] Warnings come from the source, word for word in meaning.
- [ ] Each inset agrees with its source, reads at actual print size and leaves the photo clear.
- [ ] Both HTML and PDF end on the final step. The build report lists open items with sources.
- [ ] The cover’s Status field reflects open items and approval. Check approval in the private job record before release.

- [ ] Reconcile each populated source requirement with the visible output, including exceptions, warnings, sequence and acceptance criteria. Compare item numbers, quantities, annotations and title-block values separately. Record the sheet, cell and output step in the private job records.
