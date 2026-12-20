# Hard-surface (machines, props, sci-fi, products)

Worked example (✓ tested): `demo/crate.py` → `demo/crate.png`, a sci-fi crate with recessed panels, boolean vents, screws, and a mounted handle. About 20 ops, and the base cage is 96 verts.

## The standard stack
```
[BOOLEAN cutters…] > BEVEL (width 0.3–1 % of size, 2–3 seg, limit ANGLE, harden_normals) > WEIGHTED_NORMAL (keep_sharp) + shade smooth
```
- BEVEL + WEIGHTED_NORMAL + shade smooth give crisp edges with flat, clean faces (no smoothing smears). ✓
- Booleans go **before** the bevel so the cut edges get bevelled too.
- No SUBSURF needed. Hard-surface stays low-poly (crate: 1650 final tris).

## Techniques
| detail | how | notes |
|---|---|---|
| **recessed panels** ✓ | `cut` loops to lay out the panel borders → select the panel faces → `inset 0.01` → `extrude -0.02` | select every side's panels in one expression: `(abs(ny)>0.9 and between(fx,a,b) and between(fz,c,d)) or …` |
| **raised panels / plates** | same, but `extrude +0.01` | or a separate thin cube with BEVEL, sitting on the surface |
| **panel lines (grooves)** | select edges along the line (`mode edges`) → `bevel 0.004` → select the new faces → `extrude -0.004` | or a thin cutter + BOOLEAN |
| **vents / slots / grilles** ✓ | one slot cutter cube → ARRAY → BOOLEAN difference on the body (cutter auto-hidden) | **centre arrays**: first copy at `−(n−1)·step/2`, where step = width × relative offset |
| **holes / sockets** | cylinder cutter + BOOLEAN difference | keep cutters as separate objects (named `*Cutter`), never apply until the end |
| **screws / bolts / rivets** ✓ | model one (cylinder 12–16 seg + inset top + small BEVEL) → `dup` linked at a list of positions | linked dups share the mesh, so editing one edits all |
| **handles / rails / cables** ✓ | `curve` (spline poly for bent bars, bezier for soft cables) + `bevel` depth | ends must sink into **mounts** (see contact rule) |
| **repeated ribs / teeth** | ARRAY, or ARRAY `around` an empty for radial patterns | |
| **chamfered blockout** | BEVEL with segments 1 = chamfer | sci-fi look |

## Contact rule (lesson from the crate handle)
Parts must **touch or sink into** what they're attached to. Nothing floats.
- Recessed or extruded surfaces move the real surface height. Compute where the surface actually is now (e.g. top 0.8 − recess 0.025 = 0.775), not where the primitive was.
- Attachments need a visible joint: mounts, brackets, washers, or the part sinking 2–5 mm in.
- Verify joints with an isolated close-up: `look {obj:"Mount", views:["front","right"], isolate:false, zoom:0.5}`, framed on the small part, not the whole assembly.

## Scale and believability
- Bevel width is what sells scale. Real machined parts have 0.5–2 mm edges. A 2 cm bevel on a 1 m crate reads as a toy.
- Add one or two secondary detail levels (panels → screws), not ten. Leave rest areas so details read.
- Real reference sizes: screw head Ø 6–12 mm, handle bar Ø 15–25 mm, crate wall panels inset 1–3 cm.

## Mechanisms: gears, nested shafts, orbits (✓ `demo/orrery.py`)
- **Gears that really mesh:** wheel N and pinion n on axles a distance d apart → pitch radii `d·N/(N+n)` and `d·n/(N+n)`, turn ratio n/N in opposite directions. Put a tooth of one and a gap of the other on the line between the axles (pinion phase + π + π/n).
- Teeth: trapezoids, addendum 0.82·m, dedendum 1.15·m (m = 2r/N), slightly under half the pitch wide so there is play.
- **Perfect loop:** every part makes a whole number of turns over the loop, with LINEAR keys. One countershaft drives wheels on concentric tubes (inner tube longest).
- Arms at different heights: the innermost orbit highest, posts up to a shared height. Clearance between neighbouring arms must exceed rod radius + counterweight radius.
- **Collision check on every frame**, not every sixth: BVHTree overlap of each moving group against the others and the frame (`verify()`). The first version looked perfect as a still and had counterweights cutting through arms.

## Making brass look expensive (✓ `demo/orrery.py`, Cycles)
- Metal only looks as good as what it reflects: warm disc lights (round, not square: spheres show the shape), a cool rim light, and a dark room with bright spots (candles, window).
- Roughness varies with noise (×0.7–1.9), dark patina from an AO node, bevels everywhere.
- Mix metals: polished brass, aged brass, copper, steel screws, silvered dial with black engraving.
- **A glowing object with visible texture:** Light Path `Is Camera Ray` → low emission for the camera, high for the room.
- Bloom: compositor Glare node, type Bloom, threshold above 1.
- Lettering and tick marks need their own lighter, rougher plate, or reflections make them unreadable.
