---
name: blender-modeling
description: Model 3D objects in Blender like a skilled artist through the Blender MCP (tools scene/build/mesh/nodes/look/check/api/python/session) — modifier-first, semantic selection, look-and-fix loop. Use whenever the user wants something modelled, edited, shaded, scattered, rendered or exported in Blender, asks for a 3D asset/prop/scene, or mentions the Blender MCP / blender-mcp.
---

# Blender modelling (artist workflow)

You drive a live Blender through the `blender` MCP server. Its tools are made for the way artists work. Use them like an artist would, not like a vertex generator.

## 0. Connect
- MCP tools missing or failing? Start Blender: `blender-mcp [file.blend]` (GUI, the user watches live with the animated AI overlay) or `blender-mcp --headless [file]`. Check with `curl -s 127.0.0.1:9877/health`. Ask before opening a window.
- Start with `scene`. Existing work: `inspect` the objects you'll touch. Use `session save copy:true` as a checkpoint before risky changes.

## 1. Plan in operations, not coordinates
Before calling tools, write the plan as a short recipe. Example: "cylinder → inset top → extrude down → BEVEL → SUBSURF → handle = bevelled curve". A good model is **5–30 operations**. If you're about to type more than ~6 coordinates, stop. There's a primitive, modifier or selection expression for it.

| shape | technique |
|---|---|
| symmetric (characters, vehicles, furniture) | `mesh half "+x"` → MIRROR (clip) → model one side |
| smooth organic | low cage → SUBSURF 2 → proportional `move` with `falloff` → `relax` |
| crisp product / hard-surface | box cage → BEVEL (2–3 seg, before SUBSURF) or support loops (`cut`) / `crease` |
| repeats (slats, teeth, bolts, columns) | ARRAY (`offset`, `along` curve, `around` pivot) or `dup` linked at a list of positions |
| lathe (vase, bottle, wheel, glass) | `profile` (few points) → `spin 360` or SCREW |
| limbs, fingers, tails growing out of a body | a 2×2 face patch (→ 8-sided ring) → `extrude` chain with a loop per joint (joint loops wider than the shafts). Leave a gap column between neighbouring patches |
| realistic anatomy (hands, faces, bodies) | measurements in a table → generated steps; pose it through a rig BEFORE judging (see characters.md) |
| tubes, cables, handles, rails | curve + `bevel` depth |
| shells, panels, cloth-ish | plane/partial mesh + SOLIDIFY |
| clothes (shirts, hoodies, stockings, skirts) | copy the body faces → delete the rest → DISPLACE (no texture, mid_level 0) to fatten → SOLIDIFY; skin to the same rig (see clothing.md) |
| layer on a surface (icing, paint, armour) | dup (copied) → delete the part you don't want → SHRINKWRAP target + SOLIDIFY |
| scatter (sprinkles, rocks, grass, rivets) | geometry nodes: Distribute → Instance on Points (Collection Info + Pick Instance for variety) |
| holes, cut-outs | BOOLEAN difference with a hidden cutter (non-destructive) |

Size everything in real metres. Z is up, and the front of an object faces −Y. Angles are degrees.

## 2. Build in batches
- **Stages, not one shot.** Main shape → secondary parts → details → materials → light, with a `look` and fixes after each. Roughly 3–15 related ops per batch: smaller when the result is hard to predict (organic, booleans, posing), bigger for proven routine work. Never script a whole model blind in one `python` call.
- Use one `build` call per logical stage (e.g. "dough", "icing"). It's one undo step and shows the user a smooth animated sequence. Use `mesh` steps inside it (`{"op":"mesh","obj":..,"steps":[..]}`).
- Select by meaning: `nz>0.9` (top faces), `fz>0.95` (top 5 %), `angle>40` mode edges (hard edges), `boundary`, `near(atan2(y,x),0.6,0.15)` (an angular sector), `x*x+y*y<0.5` (inner ring). If a select matches 0, the result prints the bounds, so adjust the expression.
- Every new `select` defaults to faces. Pass `"mode":"edges"` or `"verts"` explicitly.
- `$` = the last object created in this call. Globs work in lists (`"Leg*"`).
- Unsure of a modifier property, node idname or socket name? Use `api` (`search`, `type`, `node`). Never guess Blender-version names.

## 3. Look, check, fix (mandatory)
- `look` after every stage. It returns an image, so actually study it. Use `mode:"cage"` to see the editable topology and `wire` for the final mesh. Compare proportions to the real object. Fix the big shapes first, details last.
- `check` before calling anything done, and fix every ✗. That includes **joint gaps**: parts that join must overlap (insert one into the other: a pipe ends *inside* the collar, a handle sinks into the mug). A hairline gap or a rod floating loose in a hole reads as broken; hidden interpenetration never does. **Look at every kind of joint up close, from a low angle**, on every model with connected parts: the main view hides gaps, and `check` only flags hairline gaps, not parts that hover further away.
- **Water must be continuous:** it has a hidden source, never cuts through rock or banks, and ends *below* the surface it lands in, with no visible edge. Check source, drop, landing and shoreline up close (environments.md).
- Final quality pass: a camera + lights + `look mode:"render" views:["camera"] isolate:false` (the real shot) (or an EEVEE render through `python`). Then critique yourself honestly, the way you'd critique someone else's render: washed-out colours (try view look "AgX - Punchy"), framing, surfaces too perfect (add noise bump or small proportional imperfections), scale of details. Do one more pass.
- **Aim every realism fix.** "Make it more realistic" is not a plan. Name the one spot that looks fakest, pick one technique for exactly that spot, fix it, look again (table in environments.md).
- **Judge organic subjects posed.** A dead-flat, straight hand or body reads as a mannequin no matter how good the details are. Curl or pose it (rig + `pose`) before critiquing realism, and check the SIDE view: a flat plank profile is the most common failure.
- Close-ups of small parts: `look {obj:[…whole…], focus:"Nail", isolate:false}` frames the small part while still showing its surroundings.
- Done? `{"op":"cleanup","groups":{"Wood":["Plank*"],"Iron":["Strap*","Rivet*"]}}` tidies node trees and collections without changing the look.
- Tell the user what's still weak, not just what worked.

## 4. Gotchas
- MIRROR and SHRINKWRAP go **before** SOLIDIFY/BEVEL/SUBSURF in the stack. `check` flags wrong order.
- Apply scale before BEVEL/SOLIDIFY on objects you scaled (`apply_transform`). Primitives sized with `size` already keep scale 1.
- Workbench `look` colours come from the material's viewport colour, which the `material` op sets. Node-only material edits don't show there, so use `mode:"render"`.
- Hidden source collections still work as Collection Info / instances.
- Selection expressions use **object-local** coordinates. Derive them from the `add` size, and read the match count after every select.
- Attachments go on the FINAL surface: `build place` (raycast onto the evaluated mesh). Standing objects: `build ground`.
- Add MIRROR **before** editing: transforms then keep centre verts pinned on the mirror plane (clipping).
- "Still looks like a box" under SUBSURF → CAST modifier (sphere, 0.3–0.6) before SUBSURF.
- **Contact rule:** parts must touch or sink into what they attach to. After recessing or extruding a surface, recompute where it really is now. Verify joints with an isolated close-up `look`.
- Centre arrays: put the first copy at −(n−1)·step/2.
- Proportional edits on parts that sit close together (fingers, teeth, toes): add `connected:true`, or the falloff drags the neighbour along through empty space.
- `rotate` with `axis` is true axis-angle. Twist a diagonal limb around its own direction with `{"rotate":15,"axis":[dx,dy,dz],"pivot":[joint]}`.
- Intersect selections: `"sel and z<0"` keeps only the selected elements that match.
- `place align:true` tilts the part onto the surface normal but keeps its yaw: point it the right way (e.g. a nail's free edge toward the fingertip) before placing.
- `dup mirror:"x"` mirrors location, scale and rotation. `place anchor:"base"` puts a part's base (not its centre) on the surface.
- Posing rolled bones (arms): use `wrot` (world-axis rotation) instead of guessing local axes.
- Globs are greedy: `delete "Hood*"` also deletes `Hoodie`. List exact names when prefixes overlap.
- `look mode:"render"` needs lights or a world; it warns if the scene would render black.
- Scale light energy to the subject: area lights sized for a 1 m prop (60 W at 0.6 m) blow out a 20 cm hand. Use ~5 W key / 5 W rim / 1 W fill.
- BOOLEAN shorthand is `"operation":"difference"` (`op` is the op name).
- Game assets: `uv` then `bake` (see baking.md). Unwrap last: editing the cage afterwards breaks the layout.
- `python` is the escape hatch (bpy, bmesh, D, C, Vector preloaded; the last expression is returned). Use it for render settings and one-offs, not for modelling.

## References (read when relevant)
- `references/animation.md`: armature from joint points, auto weights vs rigid bones, IK feet, walk cycle as waves + keyed foot path, root motion without foot sliding, filmstrip checks, video export.
- `references/architecture.md`: symmetric buildings via MIRROR about the world origin, massing layers, boolean windows with glass transfer, columns/pediments/stairs, glass dome + spiral ramp, setting and camera.
- `references/environments.md`: nature and outdoor sets: faceted rock displacement, moss/wetness splatting, alpha-card leaves, Poisson scatter, fractal trees, pool and waterfall, haze/sun shafts/mist, edge wear, and the "what gives it away → technique" table.
- `references/clothing.md`: garments as shells made from the body (DISPLACE fatten, tight vs loose), folded hems, the layering rule, pleated skirt, hoodie, stockings, stylised hair, anime eyes painted in the shader, cat ears and tail.
- `references/characters.md`: head-unit proportions, the box-modelling workflow, ears/muzzle/eye sockets, attachment placement, a realistic hand (anatomy table, fingers, webs, nails, the critique path), pose and topology limits.
- `references/topology.md`: crisp-under-subsurf methods compared, quads/ngons/poles, segment counts, loop cuts, the mirror workflow, organic shaping.
- `references/hard-surface.md`: the BEVEL + WEIGHTED_NORMAL stack, panels, grooves, vents, screws, handles, the contact rule, scale cues, meshing gears and looping mechanisms, brass and glow in Cycles.
- `references/materials.md`: 12 tested material recipes (plastic, metal, glass, wood, fabric, rust, skin…), lighting, colour management, render settings.
- `references/baking.md`: UV unwrap methods, high → low baking, what each warning means, export.
- `references/recipes.md`: complete worked calls (mug, chair, mirror head, donut with icing and sprinkles).
- Runnable demos in the repo's `demo/` folder: `character.py` + `fox_rig.py`, `catgirl.py`, `hand.py`, `parliament.py`, `crate.py`, `materials_board.py`, `environment.py`, `topology.py`, `donut_1-4.py`.
