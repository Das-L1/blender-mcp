# Architecture and environments

Worked example (✓ tested): `demo/parliament.py` → `demo/parliament.jpg`, a neoclassical parliament with corner towers, a portico, a glass dome with a spiral ramp, and a park. About 150 ops in 5 stages, and almost nothing is modelled twice.

## Think in symmetry about the world origin
Public buildings are symmetric on one or two axes. Centre the building on the world origin and model **one** of everything:
- **One corner tower** at +X+Y → each part gets `origin to:"world"` → `MIRROR axis:"XY"` (clip off). That gives 4 towers. Window booleans go **before** the MIRROR in the stack, so all four get them.
- **One window cutter per facade row** → `ARRAY` along the facade → `origin world` → `MIRROR Y` (or X) → BOOLEAN difference on the wall. One cutter covers both opposite facades.
- **Pilasters, columns, balusters:** one, then `ARRAY` (gap = bay width) + MIRROR, or linked `dup` at a list of positions.
- `origin to:"world"` is what makes a mirror work about the building centre, not the part's own centre.

## Massing (real metres)
Build the volumes from the ground up as separate boxes. Each slightly larger box reads as a moulding:

| layer | size relative to wall | height (this example) |
|---|---|---|
| plinth / rusticated base | +0.5 m each side | 0–5 m |
| stringcourse | +0.3 m, 0.5 m thick | at the plinth top |
| main wall (piano nobile) | wall | 5–17 m |
| cornice | +0.7 m, 0.9 m thick | at the wall top |
| attic | −0.3 m | 2 m |

- **Don't let one solid sit inside another where you cut windows.** The tower body ran down through its own plinth and filled the plinth's window recesses (✗). Start the body on top of the plinth.
- Typical bay: 4 m (window 2 m + pier 2 m). Main-storey window ≈ 2 × 6 m, mezzanine 2 × 1.6 m, basement 1.6 × 2 m.

## Windows and doors
- BOOLEAN difference with a cutter **straddling** the wall face (depth 1.2 m → 0.6 m recess). Set `material_mode:"TRANSFER"` and give the cutter a dark glass material. The recess faces then come out as glass automatically, with no extra objects. ✓
- Doors: the same trick with a bronze material, cut behind the colonnade.
- Cutters are auto-hidden. Keep them as separate objects (named `Win*`, `*Cutter`) so the facade stays editable.

## Classical elements (✓)
| element | recipe |
|---|---|
| **fluted column** | cylinder 32 seg → select `abs(nz)<0.1 and i%2==0` → `inset 0.05 individual` → `extrude -0.09`. SIMPLE_DEFORM taper for entasis. Add a square base, a torus, a cone echinus and an abacus slab, then `dup` all parts at the column positions. |
| **pediment** | box → select the top face → `scale [0,1,1]` → `merge`. That gives a triangular prism. Front face `inset` + `extrude` negative gives the tympanum recess. |
| **entablature** | box → `cut z at 0.35` → recess the lower (architrave) front face with `extrude -0.25` |
| **staircase** | one slab (full depth) → ARRAY count n, `gap [0, tread, riser]` (0.6 / 0.333). Cheek walls: box with the front-top verts moved down to make a slope, then MIRROR X. |
| **inscription** | `text` op, rot [90,0,0], small extrude, bronze material, on the frieze |

## Glass dome (✓)
- UV sphere 32×16 → delete verts `z<-0.01` → scale z 0.85 → delete the top faces for an oculus.
- **Glass + ribs from the same mesh:** copy it (`dup linked:false`). The original gets SOLIDIFY 0.04 + glass. The copy gets **WIREFRAME** 0.22 + white steel. A torus ring closes the oculus.
- **Spiral ramp:** a small box profile at radius r, `origin` on the axis → SCREW (angle 360, screw_offset per turn, iterations 2) → SIMPLE_DEFORM **taper** so it follows the dome. The taper `factor` is relative to the object's height: −0.45 shrinks it to about 55 % at the top. Measure it, don't guess (a first guess of −0.05 did nothing visible). Duplicate it linked with rot z 180 for a double helix.
- Mirror funnel: a cone with radius2 > radius, metallic 1 / roughness 0.04.

## Setting and render
- **Ground plane huge** (30 km) and **camera `clip_end` 40000**, otherwise a dark band appears at the horizon.
- Grass base with a paved forecourt and path planes slightly above it (z 0.02–0.05) to avoid z-fighting.
- Trees: one trunk + ico-sphere crown (SUBSURF + DISPLACE with a CLOUDS texture; without a texture DISPLACE just inflates it), then linked `dup` along avenues. Avenues frame the building and lead the eye.
- Flags: a grid (24 segments) + WAVE modifier + SOLIDIFY. The colour bands come from a ColorRamp with CONSTANT interpolation on `Generated.Y`.
- Light: SUN (energy 4–5, ~55° elevation, from the front-left) + Sky texture world (strength 0.3, `sun_disc` off) + exposure −0.8 + AgX Punchy.
- Camera: 35 mm, about 150 m away, 40 m high, looking slightly down. Frame the dome above the pediment. From too low the pediment hides it.

## Order of work
1. Massing boxes → `look persp+front` (proportions!)
2. Window and door cutters → look
3. Repeated detail (pilasters, columns)
4. Hero element (portico, dome)
5. Setting, materials, light → quick 50 % / 16-sample render → fix → full render
