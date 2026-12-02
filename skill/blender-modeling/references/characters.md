# Characters and creatures

Worked example (✓ tested): `demo/character.py` → `demo/character.png`, a stylised fox: box-modelled body, separate head with ears, muzzle and eye sockets, placed eyes and nose, curve tail. About 45 ops, cages of 64 + 60 verts.

## Proportions first (head units)
Measure in head heights (H) before modelling anything:
| style | total height | notes |
|---|---|---|
| chibi / mascot | 2–3 H | huge head, short limbs, big eyes low on the face (✓ fox ≈ 2.3 H) |
| cartoon | 4–5 H | |
| stylised hero / anime | 6–7 H | |
| realistic adult | 7–8 H | crotch at about half height, elbows at the waist, fingertips at mid-thigh |

Eyes sit on the head's horizontal midline for realistic characters and **below it** for cute ones. Get the silhouette right in front and side `look` views before any detail.

## Box-modelling workflow (✓)
1. **Cube sized to the torso** → add **MIRROR first** (axis X, clip). The `mesh` tool keeps verts on the mirror plane pinned while you transform, so the centre seam can't open.
2. **Lay out ALL topology before extruding:** `cut` x at [0.5, 0.75] (centre + leg split), y [0.3, 0.7], z [0.33, 0.66] (shoulder band) → `half "+x"`.
   - **Evenly spaced loops.** A thin strip next to wide faces becomes a visible groove under subsurf (✗ first attempt: a 3 cm strip gave a crease down the belly).
3. **Limbs come out of faces:** legs = outer bottom face → `extrude` 2 segments (knee loop). Arms = side face in the shoulder band → `extrude` + `move` down for an A-pose. Feet = front face of the lowest leg segment → `extrude` forward. Neck = centre top face.
4. **Round the box:** CAST modifier (sphere, factor 0.35 body / 0.55 head) between MIRROR and SUBSURF, then SUBSURF 2 + shade smooth. CAST is the quickest cure for "it still looks like a box".
5. **Shape** with proportional `move` (falloff 0.06–0.12 at this scale): belly forward, chest tapered (`scale` with pivot origin on the upper verts).

Stack: `MIRROR > CAST > SUBSURF`.

## Head and face (✓)
- A separate head object is easiest for stylised characters. For VRChat or games, join it or parent it to the body later.
- Same cut layout as the body → `half`.
- **Ears:** outer top face → 2 tapering extrudes (`scale` ~0.75 then 0.25) with a small outward `move` each.
- **Muzzle / snout:** front lower centre face → `extrude` 0.06 → scale y/z only. On the mirror plane, don't scale x (clipping now protects this, but it's still the habit).
- **Eye sockets:** front outer middle face → `inset` → `extrude` slightly negative.
- **Colour zones** (muzzle, belly, paws): `material` with `faces` on cage coordinates, e.g. `"y<-0.185 and z<0"`.

## Attachments: always onto the FINAL surface (✓ lesson)
SUBSURF shrinks and CAST inflates the real surface relative to the cage. Cage coordinates lie about where the skin is:
- **Eyes go at the socket's centre**, not at a guessed x. The socket is the inset face. Compute its centre from the cut fractions (fox: the face spans x 0.105–0.21, so the centre is about 0.16). ✗ The first fox had its eyes 3 cm inboard of the sockets: `place` fixes the depth, never the sideways position. Check with a front `look` that the socket ring is even around the eye.
- Eyes, nose, buttons, horns: put them roughly in place, then `{"op":"place","obj":"Eye","on":"Head","from":"front","offset":-0.012}`. That raycasts onto the evaluated surface. Use a negative offset to sink eyes in a little.
- Mirror pairs: place one, then `dup … "mirror":"x"`.
- Standing characters: `{"op":"ground","obj":["Body","Head","Eye*",…]}` puts the lowest final point on z=0 (✓ the fox floated 10 cm before this).

## Selections on characters
- Expressions use **object-local coordinates.** Compute the cage extents from the `add` size (torso ±0.17/±0.12/±0.16 here). If you write `z<0.17` thinking "world", you'll grab the wrong faces (✗ first attempt extruded the torso front instead of the feet).
- `fx/fy/fz` fractions shift as soon as limbs extend the bounds. Use them only before extrusions, or prefer local coordinates.
- After each select, read the count in the result (`select: 1 faces`). If it's wrong, stop and fix it before extruding.

## Pose, topology, and what's still out of scope
- Model in an **A-pose** (arms ~30–45° down) if it will be rigged. Keep a loop at each joint (knee, elbow) and 3 loops around a bend.
- Stylised limbs: a 4-face ring (square) + SUBSURF reads fine. For realistic limbs and faces you need 8-face rings and edge loops around the eyes and mouth. That's sculpt or retopo territory and not covered by these recipes yet.
- Fur: geometry-nodes fur cards or hair curves (see the fursona project), not modelled.
- Rigging and animation: see `animation.md` (✓ the fox walks: `demo/fox_rig.py`).
