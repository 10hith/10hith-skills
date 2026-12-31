# Direct a story

Settle first: story, length, aspect ratio, cast, style, target (flat blockout, staged blockout, finished film, video model). If the user names Hybrid 3D Realism, read [../references/hybrid-3d-realism.md](../references/hybrid-3d-realism.md) too. Read the film's own `FILM_PLAN.md` if it has one; its story, shot order and approvals stand. If the film has a voice, its recording comes before the shots: [film-voice](../../film-voice/SKILL.md). Copy `../examples/repair/plan.json` as a start and save the plan in the film's folder, `films/NAME/direction/plan.json`.

## 1. Feelings before cameras
Split the story into scenes and beats. For each beat fill in objective, obstacle, what becomes known, each character's feeling before and after, what the audience should feel, and the order in which the eye should travel. If nothing changes, it is not a beat.

## 2. Look for a pattern
`cine.py find` lists the triggers there are, `cine.py words` the words that stand for them. Choose the ones that mean what the beat needs, since only words are matched, and write them in the beat's `needs`. Then `cine.py find --plan PLAN --beat ID [--model NAME]`, or `find WORDS --cast N` before there is a plan. Open one to three cards, not more. Choose the simplest that serves the beat and say why in one sentence, or say why none fits. Invent the staging; never copy a scene.

## 3. Shots
Each shot needs a `reason` and one thing the viewer `learns`. Then:
- `camera_sees`: a literal sentence of what is in the frame. If a stranger could not follow the story from these lines alone, neither can the film.
- Lens and move only after the attention order is clear. A camera that stands still needs no excuse; one that moves does.
- `continuity`: start each shot from the end of the last one: side of the screen, gaze, pose, who holds what.
- Leave the last reaction readable. Count it in frames.
- With a narration, the shots of a scene add up to that scene's `frames` in the agreed `audio/build/rNNN/timing.json`. If they need more, change the silences there and build again, not the shots alone.
- Graphics: read [../motion/guide.md](../motion/guide.md) only if a beat may need one. "None, because ..." is a good answer.

## Only for two sides: battles, chases, games
The viewer must always know who is where. Add a small map to the plan, seen from above (x right, y down, 0 to 1), and give each shot its directions:

```json
"map": {"sides": [{"id": "home", "at": [0.5, 0.9], "who": ["guns", "riders"]},
                  {"id": "enemy", "at": [0.5, 0.1], "who": ["elephant", "foot_soldiers"]}]}
```
```json
"view": {"from": [0.9, 0.5], "to": [0.5, 0.5]},
"directions": [{"who": "guns", "does": "fires", "screen": "right"}, {"who": "elephant", "does": "advances", "screen": "left"}]
```
- `does` is about the other side: `advances` and `fires` go at it, `retreats` goes away from it. `flanks` and `holds` are not compared and need no `screen`.
- `screen` is what the audience sees: `left`, `right`, `towards` us, `away` from us. In a view from above, `up` counts as away and `down` as towards.
- `view` is optional: where the camera stands on the map, and what it looks at. With it, each direction is checked against the map; without it, only against the others.
- `directions` stand in time order. Write `[]` when both sides are there and neither moves nor fires.

Which way a body **moves** is not enough: say which way it **faces**. Give it `front_back` in the registry and `facing` in every shot ([../references/contracts.md](../references/contracts.md)). In a film about Panipat the fleeing elephants came out facing the guns, because the prompt only named their colours.

`cine.py check` warns when a side goes or fires the wrong way, when it turns round, and when the two sides change places on the screen. A turn needs a reason that is **seen**: list it in the shot's `changes` with the property `direction`, and as target the group, its side, or `camera` if the camera crosses to the other side. The check reads the plan only. Look at the blockout, and at the generated clip, for the same mistakes.

Crowds:
- Choose the map before the first shot. Show it whole once, early, and come back to the same view when it has changed.
- Give each side one colour, one outline and one way to go.
- Tell what happens to the crowd through one face or one animal in it, and show the cause before the turn.
- Let no story point hang on a number: video models draw a crowd as a handful.

## 4. Poses before movement
For each action that must read clearly:
1. List the three to five poses that tell it like a comic, preparation included. If they do not tell it, change them now.
2. Add one pose in the middle of each big change, and set how long each is held. How: [../motion/poses-and-timing.md](../motion/poses-and-timing.md).
3. Write them as keys. Whatever else moves gets the curve `step` for now, and is looked at that way first ([../references/compile-and-review.md](../references/compile-and-review.md), step 3).

A character that only stands and looks needs no such list. If a feeling changes in the shot, plan it with [../references/acting-over-time.md](../references/acting-over-time.md).

## 5. Timeline
Give every action a node, a property, frames and a curve ([../motion/easing.md](../motion/easing.md)). Put what must be exact into `fixed` and the rest into `flexible`. If two demands contradict each other (locked camera and a push in; a graphic during the reaction), change one now.

Then `cine.py check PLAN`. Fix the plan, not the check.

## 6. Show it
Give the beat map, the shot list and your assumptions, and wait for a yes before building much. Afterwards: [../adapters/previz-dashboard.md](../adapters/previz-dashboard.md).

**This is the place to change things, as many times as it takes.** The generation comes once, at the end. A second version of an important shot is cheap at this stage. Offer one that solves the same beat by other means, such as without graphics.
