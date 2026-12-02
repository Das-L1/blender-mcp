# Topology: how the cage should look

The cage (base mesh) is what you edit. SUBSURF/BEVEL turn it into the final surface. A clean cage gives a clean result, and a bad cage can't be saved by any modifier. Inspect it with `look mode:"cage"`.

## Keeping edges crisp under SUBSURF (✓ tested, demo/topology.py)
Same 1 m box + SUBSURF 2, four ways:

| method | result | use when |
|---|---|---|
| nothing | turns into a **ball** | never, unless you want a blob |
| **BEVEL mod before SUBSURF** (width ~3–6 % of size, 2 seg) | cleanest rounded-crisp edges, cage stays 8 verts | default for products / hard-surface |
| **support loops** (`cut {axis, at:[0.06,0.94]}` per axis) | crisp, slightly soft corners. Loop distance controls sharpness | when you'll keep editing the shape by hand, or for organic + hard mixes |
| **crease 1.0** (`select all edges` → `crease`) | sharp edge but **shading smudges** on faces | quick tests, small or far-away parts only |

Loop distance rule: support loop at d from an edge gives a corner radius of about d. Closer is sharper. Use 5–10 % of the face size for products and 1–3 % for machined parts.

## Quads, tris, ngons
- Under SUBSURF use **quads only** on curved or deforming areas. Ngons pinch, and tris make visible stars. `check` flags ngons under subsurf.
- Ngons are **fine on flat caps** without subsurf (plate bottoms, flat panels) and under a BEVEL-only stack.
- A cylinder cap is a big ngon. For subsurf use `inset` once or twice (✓ mug) so the pinch shrinks into the centre, or `fill grid`.
- Poles (verts with 3 or 5+ edges) are unavoidable. Put them on flat areas, not on silhouettes or highlights.

## Resolution: how many segments
| object | cylinder segments | with SUBSURF |
|---|---|---|
| small round part (screw, knob) | 12–16 | 8 + subsurf 1 |
| cup, bottle, can | 24–32 | 16–24 + subsurf 2 |
| hero round object, close-up | 48–64 | 32 + subsurf 2 |
| torus/donut | 32 × 12–16 | + subsurf 2 (✓ donut: 32×14) |
| UV sphere | 32 × 16 | 16 × 8 + subsurf 2 |

Fewer cage verts are easier to shape. Add resolution with SUBSURF, not by hand. 500–3000 cage verts is plenty for a prop.

## Cutting loops
- `cut {axis, n}` adds evenly spaced loops. `cut {axis, at:[fractions]}` places them exactly. Both weld automatically and don't leave doubles (✓).
- Cutting twice in the same place is harmless (welded), but wasteful.
- `cut` uses plane bisection, so it is perfect on prismatic shapes (boxes, cylinders along the axis). On spheres or diagonal shapes it slices through triangles. There, use `subdivide` or a SUBSURF cage instead.

## Mirror workflow (✓ head test)
1. Add `cut {axis:"x", n:1}` (centre loop), then `half "+x"` (keeps +X and welds the cut).
2. Model only +X. Add MIRROR axis X with clip on (the default) **first in the stack**.
3. `check` flags verts that crossed to −X. Clip keeps the centre seam closed.

## Organic shaping (✓ donut)
- Shape with a few proportional moves: `select` a region (`near(atan2(y,x), angle, tol)` picks an angular sector, `x*x+y*y<r²` a radial zone), then `move [dx,dy,dz]` with `falloff` R. R = 30–60 % of the object size gives soft lumps.
- Follow with `relax 1–3, factor 0.3` on the area to even out pinching.
- Real things aren't perfect: 3–5 subtle pushes beat any noise modifier for silhouettes.

## Limbs out of a body (✓ hand, fox)
- Extrude from a **2×2 face patch** → an 8-sided ring that stays round under SUBSURF. A single face gives a 4-sided ring, which is fine only for stylised limbs.
- Neighbouring limbs need a gap column of faces between their patches, or the webs pinch.
- Do rigid setbacks (arcs, staggered bases) **before** extruding. Afterwards, every move drags the whole chain.
- `relax` on a region that includes an end cap collapses the cap into a lens. Relax only the loops before it.
- Proportional moves near another limb: `connected:true`.

## Things the cage must not have
`check` catches all of these:
- non-manifold edges
- loose verts or edges
- duplicate verts
- zero-area faces
- inward normals
- unapplied scale under BEVEL/SOLIDIFY
- wrong stack order: MIRROR/SHRINKWRAP after SUBSURF/BEVEL
