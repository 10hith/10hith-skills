# From a plan to the C++ editor

For speaking scenes, use [dialogue and reaction timing](../references/dialogue-previz.md) to match the acting, voice track and subtitles to the selected cut.

The editor is the Previz Dashboard, a separate local tool. It is looked for in `$PREVIZ_DASHBOARD`, then `~/misc/previz-dashboard`. Without it, plans, prompts and graphics timing still work; blockouts cannot be drawn. It reads C++, not JSON. What it can and cannot do is listed in [previz-dashboard.json](previz-dashboard.json). There are two ways in.

## 1. The flat blockout: one command, locked camera
```sh
python3 "$S/cine.py" export PLAN --shot ID     # writes shots/ID/rNNN/ beside the plan
python3 "$S/cine.py" render shots/ID/rNNN --size 960x540
```
Every node stands at its exact place on the screen. It answers: is the order of attention right, do graphic and gaze and hand follow each other, is the timing long enough? Poses and gazes **jump** on their frame, and people are pills with one arm. That is enough to judge timing and too little to guide a performance.

The render runs the dashboard's own command in a temporary copy, so nothing is added to the user's dashboard.

## 2. A staged blockout: moving cameras, walking, real space
Use the skill `previz-blockout`, with the plan as its shot list. For each shot carry over exactly:

| Plan | `sequence.cpp` |
|---|---|
| `frames` / fps | end time in `cut.to`, counted in film seconds, not shot seconds |
| `camera.lens_mm`, `move` | `Camera{eye, target, mm}` or a rig from `coverage::` |
| `camera_sees`, `reason`, `learns` | the action, "why this shot" and "what changes" texts |
| `events` with layer `performance` | keys of `Track`, `Look` and `animate` |
| node `xy` | where the thing must land on screen; check with `./previz sheet NAME` |
| `registry` colours | one swatch per character for the whole film; with `front_back`, one for the front and one for the back |
| `facing` | the way the body is turned; compare it on the sheets |

`cine.py render` still draws `composite.mov` for such a shot, since the graphics do not depend on the camera. Lay it over by hand and check the anchors.

For lens and camera examples, read the dashboard's `DIRECTING.md`.

### Several people on fixed marks

- Give each person one continuous track across the edit. Repeat the same foot coordinates at each key. Use `Key::adjust.trunk` for a lean and `Look` for the head turn. Check the seated head with `actor->at(t).head()`. The hips sit behind the feet. Run `./previz motion NAME` to verify zero travel while the head and trunk move.
- Cue a change of attention with a glance. For a move between a seated and standing person, combine `coverage::through` for the camera position with `coverage::reveal` for pan, tilt and independent focus timing. If changing focal length, check the composition again since changing the lens after framing shifts an off-centre subject.
- Give `cut.to` an attention point that travels between the two heads during the pan. A fixed destination can trigger an edge warning for the whole opening hold. Keep the required visible ID tied to the actual story frame. Use `shot.axis` for the active pair and keep its direction consistent across their reverse angles.
- Inspect the start, transfer and landing. In Last Signal, the default sheet for shot 3 sampled frames 133, 288 and 310, missing the entire pan at 9.6–11.45 s. Running `./previz sheet last-signal --shots 3 --per 7` exposed both faces at frame 251. Use `./previz frame NAME --at FRAME` for a precise check. Inspect frame zero too, especially if the camera begins near a wall.
