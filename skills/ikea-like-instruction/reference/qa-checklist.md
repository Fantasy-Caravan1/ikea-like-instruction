# QA checklist

Run this twice: on the **source** before planning (everything you find becomes an open item),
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
- [ ] Every illustration figure has a geometry source; estimated geometry is an open item.
- [ ] Arrows point to the right feature; zoom circles show the right detail.
- [ ] No overlay hides the thing the operator needs to see.
- [ ] Warnings come from the source, word for word in meaning.
- [ ] Open items present → DRAFT banner on every sheet. No open items → banner gone, and the
      sign-off block is filled in before release.
