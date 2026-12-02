# Skeletons and animation

Worked example (✓ tested): `demo/fox_rig.py` → `demo/fox_walk.mp4` / `.gif`. The fox from `character.py` gets a 19-bone rig with IK legs, a looping walk cycle, and root motion with no foot sliding. That's 5 build ops for the rig and 3 for the animation.

## Build ops
| op | what |
|---|---|
| `armature` | bones as **world-space joint points**. Use `chain: [p0,p1,p2]` + `names` for limbs, spines and tails. Only define `*.L` bones: `*.R` twins are mirrored automatically. `ik: {target, chain}` on the last bone of a chain. |
| `skin` | `obj` meshes → automatic (heat) weights. The Armature modifier is placed **before SUBSURF** and the result reports unweighted verts. `bone: NAME` = rigid parenting for eyes, props, hard parts and curves. |
| `pose` | `bones {B: {rot, loc, wloc, scale}}`, `reset`, `mirror`, `key FRAME` |
| `anim` | `waves` (sine channels, summed) and/or `keys {frame: {bone: {…}}}`; `length`, `cycle`, `interpolation`, `mirror`, `mirror_shift`, `clear` |
| `look` | `frames: [1,7,13,19]` gives a filmstrip with a fixed camera. `bones: true` draws the bones over an x-ray of the mesh. |
| `inspect RIG` | bone tree with world head→tail, current pose, skinned/rigid users, action |

## Placing bones (✓ lesson)
- **Measure joints on the evaluated mesh, not the cage.** CAST and SUBSURF move the surface. Use `python` to slice the final verts (e.g. the centroid of verts with |z−z0|<0.012 and x>0.03 at a few heights for a leg). Bones need to run through the middle of the limbs.
- Root (on the floor, deform false) → Hips → Chest → Head. Limbs parent to Hips/Chest, the tail to Hips.
- Give the knee a slight forward bend in the rest pose (knee y −0.015). IK then bends it the right way without a pole target.
- Look with `look {obj:"Rig", views:["front","right"], bones:true}` before skinning.

## Skinning
- Organic mesh with MIRROR: model and skin the half mesh. The `.L` vertex groups get mirrored to `.R` by the MIRROR modifier. Stack after skin: `MIRROR > CAST > ARMATURE > SUBSURF`.
- Curves (tails, cables): `convert` to MESH, then `mesh: merge 0.0001, select boundary, fill` (a converted tube has a doubled seam and open ends: `check` flags both), then `skin`.
- Hard parts (eyes, nose, a separate head, helmets, props): `skin {bone: "Head"}`. They follow the bone rigidly, so nothing can tear.
- "bones with no verts" in the skin report is normal for bones whose mesh is rigid (Head) or a separate object (tail bones on the body).

## Walk cycle (✓ 24 frames)
**Feet: IK targets + keys** (the way animators do it). Pure sine waves on thighs make the foot rise at both ends of its arc and slide (✗ first attempt: the planted foot was at its highest point).
```
FootIK.L wloc: 1:[0,-A,0] contact · 7:[0,0,0] passing · 13:[0,A,0] toe-off · 16:[0,.6A,.8H] · 19:[0,0,H] · 22:[0,-.8A,.5H]
anim {keys…, mirror:true, mirror_shift:12, cycle:true, interpolation:"LINEAR"}   → right foot = left foot half a cycle later
```
A = half stride, H = lift. LINEAR keeps the planted foot's speed constant, which makes root motion exact.

**Body: waves** (`anim {waves, mirror:true}`. Mirrored `.R` waves run half a cycle later; set `antiphase:false` for bones that should stay in phase):
| channel | wave |
|---|---|
| hips bob | `wloc [0,0,0.01]`, harmonic 2, phase 0.75 (lowest at contact) |
| hips twist / chest counter-twist | `rot [0,7,0]` / `rot [0,-10,0]` |
| arms | `rot [0,0,22]`, phase 0.25 (opposite to the same-side leg) |
| head | nod `rot [4,0,0]` harmonic 2 + a small sway |
| tail chain | the same sway with phase 0.1 / 0.2 / 0.3 down the chain (overlapping action) |

**Root motion:** the stance foot travels 2A every half cycle, so key `Root wloc` with LINEAR from 0 to −(2A/12)·frames. Verify it with `python`: the world position of `FootIK.L` must stay constant during its stance (✓ fox: y 0.35 for frames 1–13, then 0.15 for 25–37).

## Axes: use `wloc`
Bone-local axes depend on the bone's direction and roll. `wloc` takes **world-axis** offsets and converts them. For rotations, the local axes on a roll-0 rig were:
- legs and arms pointing down/out: rot X = swing forward/back (+ = foot backward)
- arm along +X: rot Z = forward/back
- a vertical bone (hips, chest, head): rot Y = twist, rot X = nod
- a tail pointing back: rot Z = sideways sway

If unsure, pose one bone and `look` before writing waves.

## Check and render
- `look {obj:"Rig", frames:[1,7,13,19], views:["right"], cols:4}` for contact/passing poses. Front view for sway. Top view for arm direction.
- Playback in the GUI: `python` → `bpy.ops.screen.animation_play()` with a `gui_context()` override.
- Video: render the animation to PNGs, then ffmpeg (`-c:v libx264 -pix_fmt yuv420p` for mp4; palettegen/paletteuse for a small gif). 16:9 crops a framing tested at 1:1: re-check the camera at the final aspect ratio (✗ ears were cut off).

## Not covered yet
Facial shape keys, weight-paint touch-ups, NLA (mixing several actions), exporting animation to glTF/VRChat (see the export reference once it exists).
