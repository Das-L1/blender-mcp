# Blender MCP — built for how an AI should model

![brass orrery with gemstone planets and a glowing sun, running in a loop](demo/orrery_loop.gif)
*A working orrery: six meshing gear pairs on nested tubes, gemstone planets, an engraved zodiac ring, lit by its own sun ([still](demo/orrery.jpg) · [wide shot](demo/orrery_wide.jpg) · [video](demo/orrery_loop.mp4) · `demo/orrery.py`)*

![donut built entirely by an AI through this MCP](demo/donut.png)

![parliament](demo/parliament.jpg)
*A neoclassical parliament: one tower mirrored to four, one window cutter per facade row, fluted columns, a glass dome with a SCREW spiral ramp (`demo/parliament.py`, about 150 ops)*

| ![crate](demo/crate.png) | ![materials](demo/materials.png) | ![character](demo/character.png) |
|---|---|---|
| *Hard-surface: panels, boolean vents, screws, mounted handle (`demo/crate.py`)* | *12 tested material recipes (`demo/materials_board.py`)* | *Furry fox: box-modelled body, fused head, about 195k combed strands (`demo/character.py`, `demo/fox_rig.py`)* |

![treasure chest opening, filling with cartridges and slamming shut in a loop](demo/chest_loop.gif)
*A seamless loop: hinged lid with anticipation and bounce, 126 rigid-body cartridges baked to keyframes, contents reset while the lid is shut (`demo/chest_loop.py`, [video](demo/chest_loop.mp4)).*

![fox walk cycle](demo/fox_walk.gif)
*The fox, rigged and walking: 19 bones from joint points, auto weights, IK feet on a keyed foot path, body motion as a few sine waves, and root motion matched to the stride so the feet don't slide (`demo/fox_rig.py`, 8 build ops)*

*The classic donut, built by Claude through this MCP in four staged scripts: torus + proportional lumps, shrink-wrapped icing with drips, and geometry-nodes sprinkles. Watch it build: [demo/donut_build.mp4](demo/donut_build.mp4) · [demo/mug_build.mp4](demo/mug_build.mp4)*

An MCP server that lives **inside Blender** (a normal add-on, no fork). It runs over HTTP on `127.0.0.1:9877/mcp` with a bearer token from `~/.config/blender-mcp/token`. Any MCP client can use it: Claude Code, Gemini, or a local model.

## Why it's different
Most Blender MCPs hand the model `exec(python)`. The model then types out hundreds of vertex coordinates and gets rough low-poly blobs. This server's tools speak the **artist workflow** instead:

| tool | what it's for |
|---|---|
| `scene` / `inspect` | compact, token-lean state: transforms, dimensions, poly counts, the modifier stack in one line |
| `build` | **batched** object ops in one call and one undo step: primitives sized in metres, modifier stack with shorthands (mirror, subsurf, bevel, array along curve or radial, boolean, NODES inputs…), linked duplicates, instances, materials, transforms, **UV unwrap** (`uv`) and **texture baking** (`bake`: high → low or self, normal/AO/colour/roughness/metallic…, with warnings for overlapping UVs and missed rays), a final `cleanup` (readable node layouts, sorted collections). Keys an op doesn't use are reported (`⚠ ignored: 'colour' (did you mean color?)`), never silently dropped; SUBSURF past ~2M faces is refused unless `force:true` |
| `mesh` | edit the cage with **semantic selection**: `{"select":"nz>0.9"}`, `{"select":"angle>40","mode":"edges"}`, `fz>0.9`. Then extrude, inset, bevel, cut loops, half + mirror, proportional move (falloff), spin, bridge, crease… No vertex indices. |
| `nodes` | any node tree (material, world, geometry nodes) from `{nodes, links:["a.Out -> b.In"]}` |
| `look` | renders a 4-view contact sheet (ortho + perspective, auto-framed) and **returns the image** to the model. Modes: solid / wire / cage / render / uv / viewport. `views:["camera"]` shows the scene camera's real shot |
| `check` | lint with fix hints: non-manifold, doubles, flipped normals, ngons under subsurf, mirror overlap, unapplied scale, blobby subsurf, wrong stack order, and **joint gaps**: parts that nearly touch but don't (open gaps and loose fits, measured on the final surfaces) |
| `api` | introspects *this* Blender version (modifier props, node sockets, operators), so names aren't guessed |
| `python` | escape hatch, REPL-style |
| `session` | undo/redo (only real changes become undo steps; read-only calls never do), save (checkpoint copies), open, new, import/export glb/fbx/obj/stl/usd/vrm… |

The modelling mindset (modifier-first, look after every step, never type out coordinate lists) is sent as the MCP server **instructions**, so every client gets it.

Errors explain themselves and suggest fixes ("unknown property 'segmnts'. Did you mean: segments?"). Batches stop at the first failure and report what was applied.

## AI presence in the viewport
In GUI mode the AI has its own visible presence. Your mouse and selection are never touched.
- **Selection box with handles** (PowerPoint-style) that glides to whatever the AI is working on, plus a small orange cursor and a badge with a custom tool icon, the step name and its result.
- **AI-coloured highlights** on the faces and edges it selects.
- **Animate** (on by default): each step plays out in about 0.15 s. Extrudes grow, insets slide in, loop cuts slide into place, new objects pop in, and modifier values (bevel width, thickness, array count, subsurf levels…) ramp up. See `demo/mug_build.mp4`.
- Sidebar (N) > MCP: toggles for the AI cursor and Animate, a speed slider, and a live log.
- `overlay.S['capture'] = '/some/dir'` saves every animation frame (`demo/record.py` uses this to make a video).

## Run
```sh
ln -s "$PWD/blender-mcp" ~/.local/bin/blender-mcp   # once

blender-mcp [file.blend]              # GUI Blender + add-on from this repo (sidebar N > MCP tab)
blender-mcp --headless [file.blend]   # no window; look still renders
```
Permanent install: download `blender_mcp.zip` from the [latest release](https://github.com/Das-L1/blender-mcp/releases/latest) (or build it with `./make-zip.sh`) and drag it into Blender (it's an extension; it auto-starts the server). Use either the zip or the launcher, not both.

Client setup (already done for Claude Code, user scope):
```sh
claude mcp add --scope user --transport http blender http://127.0.0.1:9877/mcp \
  --header "Authorization: Bearer $(cat ~/.config/blender-mcp/token)"
```
The sidebar panel has a copy button for this command.

## Known issues
- **Vulkan GPU backend (Blender 5.x):** drawing a SUBSURF result is very slow on some drivers (about 10 s for 130k faces that draw in 0.01 s as a plain mesh), so every edit to a dense subdivided object stalls the GUI. If builds feel stuck, try Preferences > System > GPU Backend: OpenGL.

## Skill (for Claude Code)
`skill/blender-modeling/` teaches the agent the workflow: plan in operations, which technique fits which shape, batch builds, look-check-fix, an honest self-critique pass, and gotchas. It also includes worked recipes (`references/recipes.md`).
```sh
ln -s "$PWD/skill/blender-modeling" ~/.claude/skills/blender-modeling
```

## Dev
`demo/donut_1..4.py` and `demo/record.py` rebuild the demos against a running Blender. `./dev-restart.sh` restarts a headless dev server. `./dev-gui.sh` restarts a throwaway GUI Blender (factory settings, no splash). `./mcpc.py TOOL '{json}'` calls a tool from the shell.
Code: `blender_mcp/server.py` (MCP + main-thread dispatch), `guide.py` (instructions + schemas), `tools/*.py`.
