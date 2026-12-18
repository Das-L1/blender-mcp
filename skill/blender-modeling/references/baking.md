# UVs and baking

## Unwrap (`build uv`)
| situation | call |
|---|---|
| most props, anything you will bake | `{"op":"uv","obj":"Crate"}` (smart, no seams needed) |
| clean islands along hard edges | `"method":"angle","seam_angle":40` |
| hand-placed seams (characters) | `mesh` select edges → `{"seam":true}`, then `"method":"angle"` |
| tiling texture on boxy shapes | `"method":"cube","pack":false` (overlap is fine here, not for baking) |
| several objects, one texture set | `"obj":["Body","Lid"]` in ONE call |

- Unwrap the finished cage. Cage edits afterwards break the layout.
- MIRROR and ARRAY copies share UVs. Fine for tiling, wrong for baking: `apply` them first, then `uv`.
- Look at it: `look {obj, mode:"uv"}`. `tight:true` packs irregular islands denser, but it is slow.

## Bake high → low (`build bake`)
1. The low and high mesh sit in the same place. The high one has the materials.
2. Low: `shade` smooth, then `uv`.
3. `{"op":"bake","obj":"Low","from":"High","maps":["normal","ao","color","roughness","metallic"],"size":512,"dir":"//textures","apply":true}`
4. Check the result over the UVs (`look mode:"uv" image:"Low_normal"`) and on the model (`look mode:"render"`, high and low side by side).
5. Happy? Bake again at 1024–2048. Baking blocks Blender while it runs.

Without `from`, the object's own material is baked. Use it to turn procedural nodes into textures before a GLB export.

| warning | fix |
|---|---|
| UV area missed the source | detail sticks out further than `extrusion` → raise it; it lies deeper than `depth` → raise that |
| UVs overlap | apply MIRROR/ARRAY, then `uv` again |
| target is flat-shaded | `shade` smooth, bake again |
| normal map is flat | the source has no more detail than the target |

- Colour, roughness, metallic and alpha are read straight from the Principled inputs: no lighting, and metals keep their colour.
- `combined` has the lighting baked in. The AO texture is created but not connected, because Principled has no AO input.
- DirectX engines (Unreal) want `directx:true` for the normal map.
