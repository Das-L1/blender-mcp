# Clothing, stylised hair and anime faces

Worked example (◐ tested, rated about 3/5): `demo/catgirl.py` → `demo/catgirl.jpg`, an anime-style character with an oversized hoodie, pleated skirt, thigh-high stockings, shoes, cat ears and a tail. It is fully rigged and posed. A full run from `session new` takes about 48 s. Stages: `new body head clothes hair details scene rig pose material backdrop render`.

## Garments are shells made from the body
Never model clothes from scratch around a body. Copy the body faces the garment covers:
1. `dup` the body (`linked:false`) → `mesh delete` everything the garment doesn't cover (legs, neck and hands for a hoodie; everything but the legs for stockings).
2. **Fatten non-destructively:** DISPLACE with no texture and `mid_level: 0` → pushes every vertex out along its normal by `strength`. It keeps MIRROR, the topology and the joint loops, so the garment can be skinned to the same rig.
   - **Tight** garments (stockings, leggings, a shirt): DISPLACE **after** SUBSURF, 2–8 mm. They follow the smoothed body exactly.
   - **Loose** garments (hoodie, coat): DISPLACE **before** SUBSURF, 2–4 cm. It rounds out like fabric.
3. SOLIDIFY 3–7 mm for the cloth thickness. `use_even_offset` is **off** by default (✗ on: metre-long spikes on folded rims and zig-zag tips).
4. Extend it where the garment is longer than the body: hoodie sleeves past the wrists (sweater paws), the hem below the hips.

| garment | recipe (✓ catgirl) |
|---|---|
| stockings | leg + foot faces → DISPLACE 3 mm (thigh) / 8 mm (foot) after SUBSURF → SOLIDIFY 1 mm. `cut` a loop near the top; the band above it is scaled up 3 % |
| shoes | foot faces → DISPLACE 8 mm → SOLIDIFY, a darker glossy material |
| pleated skirt | open cone, 32 segments, from the waist. Pleats: per ring select `round(atan2(y,x)/step)%2==0` and scale radially about the axis, more toward the hem. Do this **before** any non-uniform scale (it changes the angles). A waistband ring on top |
| oversized hoodie | torso + arm faces → DISPLACE "Loose" 3.6 cm before SUBSURF → SOLIDIFY 7 mm. Sleeves and hem extended. Cuffs and hem band **folded inward** (see below), with a ribbed wave-texture bump. Soft wrinkles: a second DISPLACE with a CLOUDS texture, 2–4 mm |
| hood | a teardrop half-ellipsoid resting on the back + a bevelled collar roll at the neck |
| pocket / patches | a flat piece → SHRINKWRAP onto the garment (offset 2 mm) + SOLIDIFY |
| drawstrings | curves with bevel, SHRINKWRAP onto the hoodie front, a small knot/aglet at the end |

## Rules
- **Fold open hems and cuffs inward:** extrude about 4 mm, scale in, extrude back up. An open boundary under DISPLACE goes wavy and shows its edge (✗).
- **Layering:** an outer garment must be wider than the inner one at **every** height it covers. Check it numerically (python: the max radius per z band of each evaluated mesh). ✗ The first skirt flared out through the hoodie.
- **The skirt hem peeks out below the hoodie hem.** Decide those two heights together.
- **Skin clothes to the same rig** (`skin` auto weights) so the pose moves everything. Rigid-parent stiff pieces (hood, pocket, strings → chest; skirt → hips). Then `look` front/side/back **after posing**: intersections appear at the elbows, hips and knees.
- Selections on garment shells inherit the body's coordinates. Torso selections must exclude the limbs (e.g. `x<0.16`): a z band also grabs the arm verts at that height (✗).

## Stylised hair
- **Cap:** copy the head cage, delete the face part, then extrude bangs and a bob from the boundary loops. Move every other tip for pointed clumps, and press the odd columns in for clump grooves. SOLIDIFY 6–10 mm (even offset off).
- **Locks:** flattened 6-sided cones, bent with `rotate` + `axis` per ring. An ahoge is a tapered curve.
- ◐ The catgirl's cap stayed rather round (mushroom-ish): deepen the clump grooves and break the silhouette with a few locks that stick out.

## Anime face
- **Eyes painted in the shader**, not modelled: a UV grid plate (14×14) SHRINKWRAPped onto the face, mirrored with `use_mirror_u` so both highlights sit on the same side. Material: Mapping (location −c/r, scale 1/r) → SPHERICAL gradient → ColorRamps for the outline (alpha), the upper lash band, the iris gradient, the pupil (a cat slit = a squashed circle) and 2 highlights.
- Mouth: a small curve (`:3`) SHRINKWRAPped on. Blush: an alpha-gradient decal plate.
- ◐ Still missing on the catgirl: eyebrows (the bangs hide where they'd go), a nose hint, the outer lash flick.

## Cat ears and tail
- Ears: flattened 8-sided cones with an inset inner ear (pink material), `place` on the hair with `anchor:"base"` (the origin is mid-cone) and `align`.
- Tail: a tapered curve → convert to MESH → weld + cap (see animation.md) → `skin` to a 4–5 bone chain.

## What made it still read as 3/5
- Hoodie: too puffy and boxy (wide shoulders) with no gravity folds → next time add bunching loops at the elbows and waist, and let the hem sag.
- Pose: stiff, with the arms hanging → judge the pose from the front AND the side, give it a gesture (sleeve paws near the face, hands in the pocket), and use `wrot` for rolled arm bones.
- Legs: thin tubes with no knee definition → add a knee loop pair and calf volume in the leg table.
