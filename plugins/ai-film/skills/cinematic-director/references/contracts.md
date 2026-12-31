# The files

All are JSON with `"version": 1`, checked by `python3 "$S/cine.py" check FILE`. The exact fields are in `../schemas/`; this page says what they mean. Examples: `../examples/`.

| File | Holds | Lives in |
|---|---|---|
| Study | What was seen in one source, and how | `studies/ID.json` in the library |
| Pattern | One reusable way to stage a change | `patterns/ID.json` in the library |
| Plan | One film: registry, scenes, beats, shots | the film's folder, never the skill |
| Asset draft | One actor, outfit, place or prop to approve | the film's art folder, then the personal library |
| `frames.json` | Which exact pictures may start or end a shot | beside the plan, written by `cine.py frame` |
| `handoff.json` | What one shot revision is made from: inputs with checksums and slots, lengths, unknowns | written from the plan; do not edit |
| Timeline | One shot as nodes and tracks | written from the plan; do not edit |
| Ability | Something this skill cannot do yet: what is lacking, where it was seen, where it would go | `abilities/ID.json` in the library |
| Words | The agreed labels in four groups, with similar words | `words.json` in the library |
| Attempt | One try at one shot revision: patterns, model, inputs, what came out | `attempts/ID.json` in the library |
| Verdict | One judgement of one attempt. A correction is the next revision | `reviews/ID@N.json` in the library |
| Change | One edit, merge, split, status or restore of a card | your own file; kept in `proposals/` until the owner agrees |
| Review | Findings on one blockout revision | recorded in the film's `shots/manifest.json` |

**The plan is the only file to change.** Timeline, prompt, C++ and pass notes are written from it. A change gives a new revision folder; the same content gives none.

## Playback
- Frames run from 0 to `frames` - 1. A key outside that range is an error.
- Before the first key and after the last, the value holds.
- `step` changes on its own frame. Names (`pose`, `gaze`) and `visible` need `step`. The others are `linear`, `ease_in`, `ease_out`, `ease_in_out`, `back` and `overshoot`, each applied between two keys. The last two go a tenth of the way beyond a key, so only `xy`, `offset` and `scale` may use them. Which to choose: [../motion/easing.md](../motion/easing.md).
- Positions run from 0 to 1, x to the right, y down, from the top left. `_px` values are pixels of the full canvas. A proxy or block `size` is a share of width and height.
- Later nodes are drawn in front of earlier ones.
- No value depends on earlier frames, so jumping to a frame equals playing to it. `render` proves this for every track.

| Node | Can animate |
|---|---|
| `proxy` (character or prop from the registry) | `xy` or `offset`, `visible`, `pose`, `gaze` |
| `block` | `xy` or `offset`, `visible` |
| `polyline` | `trim_end`, `opacity`, `visible` |
| `circle` | `xy` or `offset`, `opacity`, `scale`, `visible` |
| `burst` (shards around a point; `strokes`, and `arc_deg` for a part of the circle, 0 is right and 90 is up) | `xy` or `offset`, `opacity`, `scale`, `visible` |
| `label` | `xy` or `offset`, `opacity`, `visible` |

A node has either `xy` or an `anchor` (another node) with an `offset`.

## Registry
One entry for each character and prop, under one id for the whole film. `source` names the finished character (such as `characters/fox`) or its reference picture. A pose is `lean` in degrees (minus is to the left), `height` as a factor, `shift`, and `hand`, the node it holds. A gaze is a point on the screen; the name of a node also works. `front_back` names the two blockout colours of a body, such as `{"front": "orange", "back": "purple"}`. With it, every shot with that body needs `facing`.

## Beats and shots
- A beat is one change of intent, knowledge, power or feeling. A shot may hold several, and a beat may take several shots.
- `events` tell the shot in order. Layer `performance` goes into the prompt; layer `graphic` does not.
- `constraints.fixed` must come out exactly so; `flexible` is the video model's or the animator's freedom.
- `facing` says which way each two-coloured body faces, as the audience sees it: `[{"who": "elephant", "way": "towards"}, {"who": "elephant", "way": "right", "frame": 76}]`. `up` and `down` are for views from above, `mixed` for a crowd that turns every way. The prompt then explains the colours and names the side that is seen.
- `continuity.in` and `out` say how things stand on the first and last frame. `side`, `visible`, `pose` and `gaze` are checked against the timeline. Everything, also free entries such as `held_by`, must match the next shot of the same scene, or be listed in `changes` with the visible reason.

## Shots with a style
`style`, `setting`, the pins `approved` and `wardrobe` in the registry, and `hybrid` in each shot: [hybrid-3d-realism.md](hybrid-3d-realism.md). Without `style` none of it applies. Such a shot may have empty `nodes` and `tracks`; then there is no blockout, and `pose`, `gaze`, `side` and `visible` in `continuity` are compared only from shot to shot.

An event may also have `end_frame` (the first frame after it), `dialogue`, `sound` and `expression`, with or without a style: [performance.md](performance.md).

`handoff.json`: `inputs[]` with `role` (`start`, `end`, `identity`, `wardrobe`, `location`, `prop`, `guide`, `motion`, `previous`, `audio`, `timing`), `path`, `sha256` and `slot` (`timing` has none); `result_mode`; `source_frames`, the length of the extended clip, else 0; `requested_frames`, the new part; `previous`, the approved ending it was made for; `unknown`, what nobody has confirmed about the model.

## What a source allows
| Access | Allowed |
|---|---|
| `playback` | everything |
| `sampled_frames` with exact times | cuts seen on neighbouring frames can be `verified`; camera moves at most `medium` |
| `sampled_previews`, `stills` | approximate times; camera moves `low` or `unverified`, with alternatives |
| `captions`, `metadata`, `none` | `narrative` only; no shots |

Sound may be described only if `audio` is `heard`.

A second, better look at the same source is another **viewing** of the same study. Its observations say which older ones they refine; the older ones stay.

## Three kinds of version
| Field | Means |
|---|---|
| `"version": 1` | The format of the file |
| `"revision"`, written `ID@N` | The content. Every revision of a card, study and attempt stays in `history/` |
| First line of `index.jsonl` | How and from what the index was built |

`@N` on a pattern in a plan pins it. Without it, `export` pins today's revision in `shots/manifest.json`, and later exports of that shot keep it.

## Attempts and verdicts
- `execution` says what the machine did: `planned`, `rendered`, `failed`, `cancelled`. `verdict` says what we think of the picture. Only a rendered attempt can be judged.
- Unknown things are left out, never guessed.
- Each finding has a `dimension`, a `result` and a `scope`: `pattern`, `character`, `project`, `editor`, `generator`, `prompt`, `compositing` or `unknown`. Only scope `pattern`, with the exact revision in `pattern_ref`, counts for or against a card.
- `reviewer` is `owner`, `human`, `agent`, `automated` or `synthetic`. Write `owner` only for what the user really said.

## Limits of a pattern
Optional, and checked before ranking: `cast_min`, and `limits` with `min_seconds`, `camera`, `graphics` (`required`, `optional`, `none`), `setting`, `editor`. Also useful on a card: `reaction`, `continuity_risks`, `failure_modes`.

Patterns are `observed`, with evidence in a study, or `authored`, meaning made up for practice. Never present the second as the first. Contradicting evidence is kept: `"supports": "against"`, or in `conflicts`.
