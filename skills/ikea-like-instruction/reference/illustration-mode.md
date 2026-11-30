# Illustration mode

Figures are technical line illustrations. They are only worth making if they look like the
real part: same proportions, same features, same orientation. A stylised drawing that an
operator cannot match to the part is worse than a photo.

## Geometry sources, in order of preference

1. **CAD views** exported by the engineer (SVG, DXF converted to SVG, or high-resolution PNG
   line views) in isometric or the shop-floor viewpoint. Place them as `svg` / `image` figures.
2. **A dimensioned model** in `scripts/iso.py` format, built from drawing dimensions, CAD
   measurements or caliper measurements of the real part. Units are millimetres.
3. **Proportions measured from photos** with at least one known dimension in the photo.
   Allowed only as a draft: set `"geometry": "estimated"` on the figure; the build adds an
   open item automatically.

If none of these exist: stop. Tell the user which parts need dimensions or CAD views, and
offer photo mode instead. Never draw from memory or "typical" proportions.

## `iso.py` model

A JSON file of solids in millimetres, rendered in isometric projection (30°), drawn in the
listed order (list back-to-front, bottom-to-top). Supported solids:

| type | fields | use for |
|---|---|---|
| `cyl` | `at` [x,y,z] (centre of bottom face), `r`, optional `r2` (top radius → frustum), `h` | discs, flanges, cones, posts, screws, dowels |
| `box` | `at` [x,y,z] (min corner), `size` [w,d,h] | panels, brackets, blocks |
| `holes` | on a `cyl`/`box`: list of `{at:[x,y], r}` on its top face | screw holes, cable holes |
| `ring` | `at`, `r`, `w` (bead width) | sealant beads, O-rings |
| `poly` | `points` [[x,y,z]…], `w` | cables, hoses, paths (`dash` → thin alignment line) |
| `circle` | `at`, `r`, `normal` [nx,ny,nz] | a hole or round feature on any face, e.g. a cable hole in a cone side |
| `anchors` | name → [x,y,z] | points the overlays need (written to `<out>.anchors.json` in SVG pixels) |

Any solid can carry `"new": true` (light grey fill = new in this step) and `"dash": true`
(hidden / optional). `--width` sets the SVG width in pixels.

**Camera.** `"camera": {"azimuth": 45, "elevation": 35.264}` is true isometric. Match the
viewpoint the operator actually has: a roof part seen from a ladder is closer to
`elevation: 15–20`. At true isometric a wide part (a dish) can hide everything under it.
Keep one camera for a whole assembly sequence.

**Painting order.** Solids are painted in list order, so list them back-to-front: anything
behind a taller solid (screws behind a neck, a cable behind a post) goes before it.

**Features belong in the model.** A hole drawn as an overlay will not appear in a zoom
circle (zoom magnifies the drawing, not the overlays). Model every feature the operator must
see (`holes`, `circle`).

Workflow for one part:

1. Write the model from real dimensions. Comment each dimension's source in `"_src"`.
2. Render. Put the render next to a photo of the part at a similar angle and compare
   silhouette, feature positions and proportions. Fix until it matches.
3. Reuse the same model across steps; move parts with `at` offsets to show exploded or
   assembled states. Use `anchors` so overlays land on the right point.

## Drawing rules

- One line weight for outlines (the renderer's default); thinner for hidden/dashed lines.
- No shading, no gradients, no textures. Light grey fill only for "new in this step".
- Show holes, slots, threads, chamfers only if the operator needs them to orient the part.
- Keep the viewpoint fixed across a sequence (same isometric orientation).
- People and hands: only where handling matters (see visual grammar §7).
