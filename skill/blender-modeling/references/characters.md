# Characters and creatures

Worked example (✓ tested): `demo/character.py` + `demo/fox_rig.py` → `demo/character.png`, `demo/fox_walk.gif`: a furry fox. Box-modelled body (64-vert cage), head fused from 6 ellipsoids, cupped ears, about 195k combed fur strands that follow the rig.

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

## Organic head from fused primitives (✓ fox)
- Overlap ellipsoids (skull, bridge, muzzle, two cheeks) in one mesh → REMESH voxel (~5 % of the head radius) → SMOOTH factor 0.6 × 9. Faster than box modelling for animal heads, and the muzzle can't look glued on.
- **Check the side view.** From the front the fox looked finished, while its head floated above the neck and the ear corners hung off the skull. Push the neck and ear bases well inside.
- A box torso still reads as a box under CAST: pull the cross-section toward an ellipse and narrow the chest.
- Eyes: ellipsoids sunk into the surface, plus two small emissive catch lights on the **same side** of both eyes.

## Fur that survives animation (✓ fox)
- One mesh of tapered strands (3 segments, 7 verts). Roots are sampled on the real mesh with numpy; about 195k strands for a 1 m tall fox.
- One function of position returns colour, comb direction, length and lift, so the skin undercoat and the fur always match. Comb away from the nose, down the body, along the tail.
- **Custom normals = skin normal.** Raw ribbon normals look like noisy straw.
- Darken the roots (×0.5), lighten the tips (×1.2), vary each strand ±20 %.
- Short face fur: scale the root offset with the length, or short strands stay under the skin and the face looks shaved.
- Rig: copy the blended skin weights of the root triangle to **all 7 verts of a strand**. No shearing and no flicker. Don't scatter hair on the deformed mesh: the roots would swim.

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

## Realistic hand (◐ tested, rated about 3/5)
Worked example: `demo/hand.py` → `demo/hand.jpg`. Stages: `block shape beds rig nails pose material scene render`. The cage is about 820 verts and the steps are generated from an anatomy table.

**Anatomy targets** (adult, about 19 cm from the wrist crease to the middle fingertip):
- The palm is about as long as the middle finger. Width: about 8.5 cm across the knuckles, narrowing to a 5.5 × 3.5 cm oval wrist.
- Finger lengths: middle > ring ≈ index > little. Segment ratios are about 1 : 0.7 : 0.5. Girth is about 1.8–2 cm at the base, tapering to about 1.4 cm at the tip.
- The knuckle row is an **arc**, with the middle knuckle highest and farthest out.
- The thumb comes off a thenar mass low on the radial side and turns 45–90° (its nail faces partly sideways). It is thicker than the fingers (about 2.2 cm).
- The palm is a **wedge**: about 3 cm thick at the heel and about 2 cm at the knuckles. Its cross-section is a flattened lens (domed back, padded palm side), never a box with vertical sides.

**Build:**
1. Box palm → `cut` columns so each finger gets a **2×2 face patch** (an 8-sided ring), with 2 mm gap columns between the patches (webs).
2. Move each finger column back by its knuckle-arc offset **before** extruding (rigid moves; select with a generous normal threshold, because a neighbour's falloff tilts faces out of `ny>0.9`).
3. Extrude the fingers from a table: 3 loops per joint, knuckle loops scaled up, shafts slightly down. Push the palm-side pads per segment, and lift the tip ring so the pad sits below a flatter nail side.
4. Webs: pull the inner base verts forward and toward the palm, so the web sits about ⅓ of the way up the first segment.
5. Thumb: an 8-ring from the radial face. Bend each segment's cap with `rotate` + axis. Build the thenar mass with `connected` falloff moves.
6. Shape: relax the slab (only the loops before a cap: relaxing a cap collapses it into a lens), then a dorsal dome, a cupped palm, thenar/hypothenar pads.
7. **Pose through a rig** (armature from the same table joints, auto weights, a curl increasing toward the little finger: index 10/16/10°, little 23/33/19°). Keep the mesh fingers straight and parallel so selections stay exact.

**Nails:**
- On the hand: a nail bed (inset 0.9 mm, push in 0.5 mm, NailBed material).
- One nail plate: a rounded rectangle, curved across, SOLIDIFY 0.6 mm + SUBSURF. Make linked dups per finger, point each one along its finger, `place` from the top with `align`, at bed depth + plate thickness (shallower and the fold hides it). Parent it rigidly to the distal bone.
- A nail lies on the **back** of the last segment, covering its front half and ending 1–2 mm past the tip (✗ first attempt: caps on the very ends of the fingertips).
- Free edge: only slightly paler than the plate. Too white and sharp reads as a French manicure (✗).

**The critique path that got it from mannequin to hand** (user ratings in quotes):
- "2/5 sausages": a flat slab palm as wide as the wrist, uniform thin tube fingers with wide gaps, the thumb a stub.
- "better but uhm": still a plank in the side view and a boxy wrist → curl + profile mattered most.
- "looks blocky": vertical palm sides, a step at the knuckle row, a flat wrist stump.

**Still open:** joint creases and knuckle wrinkles, tendons and veins, a lunula, redness on knuckles and fingertips, a clearer thumb knuckle. Those need sculpting or normal/bump maps beyond these recipes.

## Pose, topology, and what's still out of scope
- Model in an **A-pose** (arms ~30–45° down) if it will be rigged. Keep a loop at each joint (knee, elbow) and 3 loops around a bend.
- Stylised limbs: a 4-face ring (square) + SUBSURF reads fine. For realistic limbs and faces you need 8-face rings and edge loops around the eyes and mouth. That's sculpt or retopo territory and not covered by these recipes yet.
- Fur: geometry-nodes fur cards or hair curves (see the fursona project), not modelled.
- Clothing, stylised hair, anime faces: see `clothing.md` (✓ `demo/catgirl.py`).
- Rigging and animation: see `animation.md` (✓ the fox walks: `demo/fox_rig.py`).
