# Environments: rock, plants, trees, water, air

All recipes are ✓ tested in `demo/environment.py` → `demo/environment.png` (Blender 5.3, EEVEE, about 6 s per frame on an RTX 5060). Copy the node dicts from there; run single stages with `python3 demo/environment.py water`. The first stage (`rock`) starts a new scene, so never run it over unsaved work.

## Rule: one technique, aimed at one spot
"More realistic" is not an instruction. Look at the render, **name the spot that looks fakest**, then fix that spot with one technique from this table. Repeat.

| what gives it away | technique | aimed at |
|---|---|---|
| smooth or lumpy "dough" rock | faceted displacement | cliff, boulders |
| one flat colour per object | splatting (mask-mixed materials) | moss on ledges, wet band at the waterline |
| solid paper-like leaves | alpha mask on bent cards | ferns, foliage |
| dark, dead leaves against the light | Translucent mix | every thin leaf |
| plants in a grid, or overlapping copies | Poisson scatter + clump noise + random yaw/size/colour | banks, ledges |
| lollipop tree | recursive branches | trees, roots, coral |
| waterfall looks like a glass slab | stretched noise driving alpha | the falling sheet |
| pool looks like plastic | dark base, low roughness, two ripple scales, foam only at the impact | water surface |
| razor-clean boxes | chipped geometry + edge mask | planks, posts, stone blocks |
| no depth, everything equally sharp | thin haze + sun shafts | the whole set |
| parts hover or don't quite meet | overlap + `verify()` | every joint, every foot on the ground |
| water starts or stops nowhere, cuts through rock | notch, measured path, foot under the surface | source, drop, landing, shoreline |
| objects float | shadows, plants and moss at the contact line | where things meet the ground |

Work in this order: big shapes → rock → splat → plants → water → air → light balance. Light comes last because haze changes exposure.

## Rock: faceted displacement
- Start from a plain dense sheet (cliff ≈ 420×170 for 16×10 m), geometry nodes `Set Position` along the normal.
- **Soft noise alone looks like dough.** Rock has flat tilted faces. For each Voronoi cell: `height = dot(p − cell Position, cell Color − 0.5)`. Two sizes (scale 0.55 and 1.7), plus big soft noise for the overall shape and a little fine noise.
- Warp the Voronoi input with noise (×0.8), or the cell borders are ruler-straight.
- Stretch the input Z: below 1 gives tall blocks, above 1 gives flat ledges.
- Strength about 1.0 on a 10 m cliff; 1.5 grew long spikes. Anything smaller than ~5 cm belongs in Bump.
- Sheet normals must face the viewer's side, or the rock displaces backwards.

## Splatting: moss, wetness, snow, dust
- Mask = `Normal.Z + noise × 1.3` → Map Range **0.92–1.12** → Mix factor. A narrow range gives crisp patches; a wide one looks airbrushed. Use the same mask for colour and for moss-only bump.
- Wet band: Map Range on world Z around the waterline → darker colour, roughness 0.35. Fade the fine bump out there: fine bump + low roughness sparkles with fireflies.
- Use `New Geometry` Position/Normal (world space), so the pattern runs across separate objects.
- Snow = same mask, no noise. Dust = same mask, weak. Rust streaks = noise stretched in Z.

## Leaves: alpha cards that let light through
- Card = 3 verts wide, ~10 segments long, V-folded and drooping. UV u across, v from base to tip. A plant is 6–11 cards around a stem at random yaw. Make 3–4 variants.
- Outline: `|u−0.5| < width · sin(π · v^0.6)`. Fern leaflets: keep where `sin(16·2π·(v − 0.35·|u−0.5|)) > −0.45`, always keep the midrib. No image needed.
- Mix Shader (alpha) between Transparent and the leaf. Shadows are cut out too.
- Thin leaf = 55 % Principled + 45 % **Translucent** in a yellower green. Use this, not Subsurface: SSS is for things with volume (wax, skin, fruit).
- `Object Info.Random` → Mix between two greens; it works per instance.

## Scatter
- Distribute Points **POISSON**, `Distance Min` ≈ half the plant width (fern 0.42, small plants 0.22).
- Density Factor = `Normal.Z > 0.45` × `Z > waterline` × clump noise (Map Range over a narrow band). The empty patches are what make it look natural.
- Two layers: big plants sparse, small ones dense. Scale range at least 1:2.
- Plants grow up: mix world Z with 35 % surface normal before Align Rotation, then random yaw.
- The scatter modifier goes after displacement. Never `apply` it.

## Fractal tree
- Recursive function writing POLY splines into **one** curve, `bevel_depth 1`, with `point.radius` as the thickness.
- Per level: length ×0.62–0.82, radius ×0.65, angle 28–55°, children turned ~137° apart, 5–6 levels. Add small random wander plus a slight upward pull at each step.
- Start each child a little inside its parent so there is no gap.
- Store the twig points with a `dir` attribute in a vertex-only mesh → Instance on Points with leaf tufts. `check` reports that mesh as loose geometry: expected here.

## Water
- **Pool:** base almost black (#031210), roughness 0.04. A mid-tone base shows sunlight as flat coloured blotches. Bump: noise scale 1.6 and 9, both weak. Foam: distance to the impact point + noise → Map Range, also raises roughness.
- **Waterfall:** 3 overlapping sheets at different depths. UV scale **[14, 0.9]** (stretched along the fall) → 4D noise → Map Range 0.47–0.6 → alpha. Subtract toward the side edges so they fray. Per-sheet seed: Object Info Random → W.
- **Flow:** driver on the Mapping Location, `-frame*0.05` (fall) and `frame*0.012` (pool).

### Water continuity (check every time)
Water must come from somewhere, go somewhere, and never cut through anything on the way. The first demo render looked fine from the main camera, but the fall started in mid-air and landed on the moss.
- **Source:** water starts out of sight, behind a rim or inside a channel. Give the rock a **notch** where it flows over; never begin a sheet in front of a wall.
- **Path:** measure, don't guess. Raycast the *displaced* rock for the rim height and the nearest point of the face, then keep the sheet 0.3 m or more in front of it. Make the face vertical behind the fall.
- **Landing:** the pool must reach under the fall (shape a bay into the bank). End the sheet 0.3–0.4 m **below** the surface and hide the line with foam and mist at the measured landing point.
- **Pool edge:** the surface runs *under* the banks on all sides, and the banks continue below it. No water edge may be visible from any planned camera, so make the plane far bigger than the set.
- **Rivers:** the surface only ever goes down along the flow, the banks stay above it on both sides, and segments overlap at joins.
- Keep the scatter out of the water (distance mask around the fall, `Z > waterline`).
- Look at four places up close, with haze and mist **hidden**: source, side of the drop, landing, shoreline. Check the last animation frame too.

## Connections: no gaps
- List every joint before calling it done (plank–beam, beam–post, knot–rope, post–ground, trunk–ground) and look at each kind up close from a low angle. The main camera hides gaps.
- Every part needs a believable support path down to the ground. Planks in a row need beams under them.
- Uneven ground: raycast the final surface under **each** foot. Use the lowest hit under the whole footprint, then sink 0.3 m or more. One height for a wide object leaves one side floating: add sills or longer posts.
- Chipping and displacement shrink parts, so overlap by more than the chip depth.
- Let the computer check too: `verify()` in the demo builds a BVHTree per evaluated object. `a.overlap(b)` must be non-empty for joints and empty for water against rock. It caught two floating beam ends that the close-ups had missed. It doesn't replace looking.

## Air: haze, sun shafts, mist
- Haze: one box around the set *and the camera*, Volume Scatter density **0.005–0.01** for a ~20 m scene, anisotropy 0.3. 0.02 already turned everything grey.
- Shafts need contrast: strong sun + dim world (0.4) + something with holes. The **gobo** is a plane above the set with noise-cut alpha and `visible_camera = False`. Blobs of 1–2 m make clear shafts.
- The sun must come from the side or from behind the scene.
- Mist: sphere with density = (1 − distance from centre) × noise, peak ≈ 2. Shafts show best in here.
- Fill lights wash out the haze: set `light.data.volume_factor = 0` on them.
- EEVEE: `use_volumetric_shadows`, `volumetric_tile_size "4"`, `volumetric_samples 128`, custom range ending just behind the set.
- Haze lowers contrast. Recheck exposure afterwards (the demo uses +0.9).

## Edge wear: planks, posts, stone blocks
- **Silhouette first:** geometry nodes `Subdivide (5)` → push verts inward by noise (Map Range 0.5–0.8 × 3.5 cm), stretched along the grain. On a sharp box the corners open into splinters, which is wanted for wood. Offset the noise by the object's location so each plank differs.
- **Pale edges:** Ambient Occlusion node, `inside` + `only_local`, distance ≈ half the plank thickness, broken up with grain noise → Mix to a lighter wood. ✓ works in EEVEE with raytracing on; no need for Cycles.
- Vary each part: length ±6 %, rotation ±2°, value ×0.65–1.25.
- Rope: 3 helical curves around the path. Knots: a tight helix around the post.

## Soft shadows, reflections, AO, GI
Mostly settings here, not modelling: `scene.eevee.use_raytracing = True` covers reflections and bounce light. Soft shadows = bigger light (`light_size`, sun `angle`). Cycles does all of it without setup, slower.

## Check
- One wide shot **and** a close-up per material: the wide shot hides broken masks, close-ups hide bad light.
- Squint at the wide shot: foreground, middle and background should separate by brightness.
- Still weak in the demo: leaf tufts look star-shaped up close, the rope has no fibres, and there are no falling droplets.
