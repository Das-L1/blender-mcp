# Materials, light and render

All 12 recipes below are ✓ tested in `demo/materials_board.py` → `demo/materials.png` (EEVEE). Copy the calls from that file. They are summarised here.

## Principled-only (one `material` op)
| material | settings |
|---|---|
| glossy plastic | color, roughness 0.3, `inputs {"Specular IOR Level":0.5}` |
| rubber | color #1c1c1e, roughness 0.85 |
| ceramic / porcelain | #f3f1ec, roughness 0.15–0.18, coat 1 |
| gold | #e8b15a, metallic 1, roughness 0.22 |
| steel | #a9adb3, metallic 1, roughness 0.3 |
| car paint | deep colour, metallic 0.55, roughness 0.35, coat 1, `Coat Roughness` 0.03 |
| glass | white, roughness 0, transmission 1, ior 1.45 (EEVEE: see render notes) |
| skin | #e3a58a, roughness 0.45, subsurface 0.35, `Subsurface Radius` [1,0.35,0.2], `Subsurface Scale` ≈ 1–10 % of object size |
| emissive | dark base, emission colour, **strength 2–4** (6+ blows out to white and loses its colour) |
| glaze / icing | saturated colour, roughness 0.25, coat 0.4 (✓ donut) |

## Node recipes (`nodes` tool, tree `material:NAME`)
Always drive procedural textures from `TexCoord.Object` (not UV) unless the mesh is unwrapped.
- **Wood:** TexCoord → Mapping (scale along the grain) → Wave (RINGS, distortion 4–7) + fine Noise (×0.25, MULTIPLY_ADD) → ColorRamp (dark #3b2213 → mid #7a4a28 → light #b07a45) → Base Color. Wave → Bump 0.15 → Normal. Roughness 0.55.
- **Brushed metal:** Mapping scale [120,1,1] (streak direction) → Noise (scale 8, detail 8) → Map Range 0.22–0.42 → Roughness. Metallic 1, Anisotropic 0.7. Needs a bright environment to reflect.
- **Fabric:** two Wave textures (X and Z, scale ~18) → Math MAXIMUM → Bump 0.8. Sheen Weight 1 + light Sheen Tint, roughness 0.9. The weave only reads up close. At distance, sheen is what sells it.
- **Rust / worn paint:** Noise (scale 3.5, detail 12) → ColorRamp with stops close together [0.48 black, 0.56 white] as a mask. Mask → Mix (A = clean metal or paint colour, B = rust ColorRamp from fine noise) → Base Color. 1 − mask → Metallic. Mask → Map Range 0.3–0.9 → Roughness. Fine noise → Bump.
- **Dough / bread / organic surface** (✓ donut): Noise (scale 18, detail 6) → Bump 0.25, distance 0.02.
- Colour ramps: `"ramp": [[pos, "#hex"], …]` on a `ShaderNodeValToRGB` node.

## Light and render (what made the renders look good)
- **Colour management:** set `view_settings.look = "AgX - Punchy"`. The default AgX is pastel and washed out, and was the biggest single improvement on the donut.
- **Light:** a big AREA key (size 2–6, about 45° from front-top) + a dimmer cool fill/rim from the other side + a dark-grey world (not black). Metals and glass need something to reflect: a brighter world (≈0.15) or an HDRI.
- **Light energy scales with the subject:** the same AREA light at the same relative distance needs far less power for small objects. A 20 cm hand: ~5 W key, 5 W rim, 1 W fill (60 W blew it out).
- **Ground:** always put the object on a surface (plane or plate). Floating objects with no contact shadow look fake.
- **Camera:** lens 50–60, about 20–35° from above, leave margin. Check the framing first with `look` or a quick render. The first donut render cut off the plate.
- **EEVEE:** `taa_render_samples` 48–64. Glass and refraction need `scene.eevee.use_raytracing = True` and `material.use_raytrace_refraction = True`.
- **Cycles:** use it for real caustics, accurate glass, or Bevel/AO-node edge wear. It's slower, so use it only when needed.
- Render through `python`: set `render.filepath`, then `bpy.ops.render.render(write_still=True)`, then look at the PNG yourself and critique it.
