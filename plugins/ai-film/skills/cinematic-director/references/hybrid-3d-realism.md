# Hybrid 3D Realism

Deliberately stylised 3D people in a completely photographic world. `"style": "hybrid-3d-realism"` in the plan switches it on; a plan without it is exported exactly as before. `look` stays the film's own direction, such as light and colour.

The user says "make this scene in Hybrid 3D Realism". You do the rest in this order, and stop at each **yes**. Everything is prepared on this Mac. Nothing here sends a job.

| Step | Command | The user's yes |
|---|---|---|
| 1. Find the actors, outfits, places and props | `cine.py asset find WORDS` | Which one, if two have the same name |
| 2. Make what is missing | `cine.py picture REQUEST.json -o FOLDER --generator muse` | Spending, for each job. Then the picture: `asset approve` |
| 3. Plan the shots, with a route for each | `cine.py check PLAN` | The plan |
| 4. Make the picture just before the action | `cine.py composite PLAN --shot S1 -o FOLDER --generator muse` | Spending. Then that exact picture: `frame` |
| 5. Prepare the shot | `cine.py export PLAN --shot S1 --generator muse` | Spending, for this job |
| 6. Review the clip and its last frame | `continuity.py attach`, then the dashboard | The ending. Only then can a shot that continues it be exported |

Sending and spending: [issue-muse-job](../../issue-muse-job/SKILL.md). A complete example: `../examples/hybrid/`.

## Story, place and language
`"setting": {"place": "Bengaluru, Karnataka, India", "language": "Kannada"}` comes from the story and is required. Never put in a place or language the story does not have. For Bengaluru there are ready pictures of a living room, kitchen, auto-rickshaw and office (`cine.py picture` lists them as `bengaluru/...`). Choose details that fit this family, street and income; do not add every local thing to every scene. Check Kannada wording that matters against the user's text, letter by letter.

## 1. Assets
They live in `~/Library/Application Support/ai-film/assets/`, or in `$AI_FILM_ASSETS`. This is not the `cinematic-library`. A draft stays in the film's art folder until the user approves it:

```json
{"version": 1, "id": "arun", "kind": "character", "name": "Arun", "about": "Bengaluru software engineer, thirty, thin, round glasses",
 "facts": {"age": "30", "hair": "short, side parting", "posture": "slightly bent", "movement": "quick, careless hands"},
 "views": [{"file": "arun.png", "role": "identity"}, {"file": "faces.png", "role": "expression", "shows": ["disgust", "betrayal"]}],
 "made": {"model": "Muse", "prompt": "jobs/arun/prompt.txt"}}
```

```sh
python3 "$S/cine.py" asset check art/arun.json
python3 "$S/cine.py" asset approve art/arun.json --approved "THEIR WORDS" --write   # without --write a dry run
```

- Kinds and picture roles: `character` (`identity`, `turnaround`, `face`, `expression`), `wardrobe` (`wardrobe`, and `"of": "arun@1"`), `location` (`place`, `angle`), `prop` (`prop`). The first role is required.
- `facts` hold what is always true. Clothes, gaze, mood, pose and held things belong in the plan, and are refused here.
- An approved revision never changes. More or other pictures make `arun@2`. A plan names the exact revision; a newer one is never used by itself. An outfit goes with every revision that has the same identity picture.
- A place has `rooms` (`{"id", "connects": []}`) and `fixtures` (`{"id", "room", "at": [x, y]}`, seen from above, 0 to 1). A picture may say what it shows: `"camera": {"from", "to"}`, `"room"`, `"left_to_right": ["sofa", "window"]`. Write that from looking at the picture. The check then finds a mirrored room, a thing nobody approved and a door that leads nowhere. A new room is named and waits for the yes.
- An approved clip approves no asset.

Pictures: `cine.py picture` alone lists the tasks and what each must be told. A request:

```json
{"version": 1, "task": "expression", "references": [{"asset": "arun@1"}], "views": ["suspicion", "disgust", "betrayal"], "size": [1920, 1080]}
```

Without `views` all are asked for: 8 turnaround views, 8 face angles, 24 expressions. Small groups keep the face better. Other files: `{"file": "x.png", "role": "what to take from it"}`. Places are asked for as photographs, without a word about animation; people are added only in the composite.

## 2. The plan
Registry: `"approved": "arun@1"`, `"wardrobe": "arun-home@1"`; places have the kind `set`. Every shot gets `hybrid`. Without a blockout, `nodes` and `tracks` are `[]`.

| `route` | Needs | For |
|---|---|---|
| `image` | `start` | The normal case: performance from an approved composite |
| `start-end` | `start`, `end` | A controlled change between two approved pictures |
| `extend` | `previous`, `result` | Going on from the approved clip itself |
| `still` | `previous` | The fallback: a new clip from the approved last frame. It loses speed and sound at the join. Tell the user and let them choose |
| `references` | `place` | A fresh shot from pictures of people and place |
| `guided` | `guide`, and `start` or `place` | Exact blocking, vehicles, collisions, complicated camera |
| `motion` | `motion`, and `start` or `place` | A body movement to copy |
| `combined` | two or more of `start`, `end`, `guide`, `motion`, `audio`, `previous` with `result` | When one is not enough |

- `why`: the reason for the route, in a sentence.
- `opening` / `closing`: for each person `position`, `posture`, `expression`, `gaze`, `hands`; also `between` and `props`. The composite is made from these.
- `introduce`: people or rooms that the start does not show. Their pictures are attached.
- `result`: `full` if the model returns the old and new part together, `addition` if only the new part. `frames` is always the **new** part. The review and the edit use this to find the join and avoid double footage.
- `audio` is a recording the model must follow; `timing` is an SRT for reading only. Speech, sound and numbers for the face are written in the events: [performance.md](performance.md).
- `end_state`, `sound` (`silent`, `native`), `wardrobe` (another outfit in this shot), `place_view`.
- `detail`: `short` (normal) or `full`. A picture that already shows the look needs few words.
- `add`: ready directions in `../styles/hybrid-3d-realism/add/`: `body`, `object`, `enter`, `follow`, `dialogue-coverage`, `reaction`, such as `{"use": "reaction", "values": {"emotional_event": "...", "reaction_hold_duration": "2 seconds"}}`. Take only what the shot needs.

## 3. The starting picture
It shows the moment **just before** the action. `cine.py frame PLAN` lists eleven points to look at: action not begun, faces, layout, eye lines, scale, contact, reach, room to move, camera, first feeling, style. Answer each in a file with `"yes"` or `"not needed: WHY"`; anything else is refused. Then:

```sh
python3 "$S/cine.py" frame PLAN.json start.png --shot S1 --as start --look look.json --approved "THEIR WORDS" --write
```

The yes is for this file with these assets, and is kept in `frames.json` beside the plan. Pictures may be made again until they fit.

## 4. A blockout as guide
Write `nodes` and `tracks`, or use previz-blockout. For the flat one: `export --blockout`, `render`, then name `shots/S1/r001/conditioning.mp4` as `guide`. It must be silent, without graphics, and have exactly the frames, fps and size of the shot. Give two-coloured bodies `front_back` and `facing`. In the review look for colours and shapes that leaked.

## 5. The handoff
`export` writes `prompt.txt`, `handoff.json` (inputs with path, checksum and slot, exact assets, source and new length, what is **not known** about the model) and, for Muse, a checked `job.json`. Prompt, slots and job come from the same list. For another model, `prompt.txt`, `negative.txt` (only if it has a field for that) and the files in `handoff.json` are the package.

It stops when a file is missing, changed or not approved, when a needed input has no slot, or when the prompt is too long. It says what else can be done. An "unknown" is not a yes: tell the user, and let the model report it before anything is spent. What a model takes stands in `../adapters/generators.json` under `inputs`: `yes` (only after it was seen to work), `no` (stops the export) or `unknown`; what is not listed is unknown.

A shot with `previous` starts from what was **seen** at the end of the approved clip, not from the plan. If he put the glass down with the other hand, change the events of the next shot to fit; the prompt says so too, but cannot mend a contradiction. Compare each action with the approved state before requesting a generation. Resolve conflicts such as a right-hand reach when the cup is still in the left hand. The checker cannot infer every conflict in prose. If the ending is reviewed again, export again.

## 6. After the clip
```sh
python3 "$S/continuity.py" attach shots/manifest.json S1 CLIP.mp4
```
Use [the dashboard review and approval workflow](clip-review.md) and review the result with [film-review](../../film-review/SKILL.md). Judge appearance and fidelity to the instructions separately. For a blocking fault, one focused repair in words, never sent by itself:

```sh
python3 "$S/cine.py" correct environment --keep "his performance, the camera movement and the timing"
```
Kinds: `identity`, `environment`, `character`, `contact`, `emotion`.

## Not proven
How well a model keeps a face over independent generations, speaks Kannada in time, or extends a clip natively. A checked file says nothing about acting. No video model is claimed to read the numbers for the face.
