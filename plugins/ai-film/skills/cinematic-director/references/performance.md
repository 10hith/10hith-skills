# Acting, speech and sound on one clock

Use this when a shot needs exact acting, spoken lines or sound cues. How to plan the feeling itself: [acting-over-time.md](acting-over-time.md). How to place rough voices: [dialogue-previz.md](dialogue-previz.md).

The words and the numbers are written once, in the same event of the plan, so they cannot drift apart. All new fields are optional and belong to events with `"layer": "performance"`.

| Field | Meaning |
|---|---|
| `end_frame` | The first frame after the event, at most the shot's `frames`. |
| `expression` | Numbers for the face of `who`, a character in the cast. |
| `dialogue` | The exact line, in its own script. `who` speaks it. A character outside the cast is heard off screen. |
| `sound` | One sound cue. `who` may be a prop. |

Keep recorded performances and comparison files in the film. Treat authored keyframes as direction and captured data as measurements. Obtain consent before recording or sharing identifiable media. A timing note never grants permission to attach the recording.

## How the numbers behave
- **Names** are the 52 channels of ExpressionKit, 0 to 1, plus `headYaw`, `headPitch` and `headRoll` in degrees. Nothing else: `mouthSmile` is refused, `mouthSmileLeft` is right. Use all three head angles or none. Use finite angles and check them against the performer’s range of motion.
- **Left and right are the actor's own.** Yaw above 0 turns the head to the actor's left, pitch above 0 lifts the chin, roll above 0 tips the crown to the actor's left. To look to their left: `eyeLookOutLeft` with `eyeLookInRight`.
- **The face is reached at `frame`** and held until `end_frame`. From there it changes in a straight line to the next expression. Without `end_frame` it is passed through. So describe the face as it is at that frame, and leave frames free between two events for the change.
- **The same channels in every expression of one performer.** Write a 0 rather than leaving one out.
- One performer has one face at a time. For a line spoken over a changing face, give the line its own event, without `expression`.
- The export adds rows at the start, and on the last two frames, where they are missing. ekit lets a take last one step longer than its last row, so this makes it end on the cut.

Only words can carry breathing, a tucked chin moving backwards, shoulders, hands, the weight of the body, and what a person thinks. Put them in `does`.

## Building a reaction
Start face, trigger, a delay of a few frames, eyes, head, peak, hold, release, next feeling. Put the eyes on their target in an event **before** the head turns. Make the two sides differ a little. Give the peak a short hold and the last face enough time to be read. Listeners get events too: a glance or a breath on the word that matters to them.

- **Lines first:** time `dialogue` from the edited voices, then put reactions on the words that cause them.
- **Picture first:** time the acting, and leave `end_frame` off a line that is not measured yet. No subtitle file is made until every line has one.
- **Both:** move the events against each other and export again. A pause is the space between two lines.

Lip shapes are not derived from the line. Ask for them only from a model that takes audio or makes speech.

## What the export holds
In the shot's revision, only when the plan uses the fields:

| File | Holds |
|---|---|
| `performance/performance.md` | One table: time, who, what we see, line, sound, where eyes and head point, values |
| `performance/WHO.keyframes.json` | The rows for `ekit import`, one file for each performer |
| `performance/dialogue.srt` | The lines, when each has an end |

`prompt.txt` gets the holds, lines and sounds, without channel values. No video model has been shown to follow them. A model that is known to read them needs that written in its guide first.

## Try the numbers with ExpressionKit
```sh
python3 "$S/performance.py" check films/NAME/direction/plan.json SHOT
```
It imports and inspects each performer in a temporary folder with the real `ekit`, and compares every time, value and the length with the plan. It finds `ekit` through `--ekit`, `$EKIT`, the `PATH` or `~/.local/bin/ekit`. Exit 0: valid, or no numbers. Exit 1: faulty. Exit 3: `ekit` is missing, so the numbers are **unvalidated**; the words can still be used. Valid means well formed, not well acted.

To look at a face: `ekit import WHO.keyframes.json -o WHO.ekit.json`, then `ekit preview WHO.ekit.json --snapshot 2.0 -o face.png`. The portrait cannot show every channel; `ekit inspect` lists what is lost.

These numbers are **authored intent**, and ekit marks their takes `synthetic`. A captured face is **measured**. Keep it as its own take, never copy it into a plan as if it were authored, and keep captures, their evaluation files and private takes on this machine.

## Example: disgust after a sip
96 frames at 24 fps. Authored, not observed in any film.

```json
[
  {"frame": 0, "end_frame": 20, "who": "son", "does": "He takes a small sip from the steel tumbler. His face is neutral, his eyes rest on the rim.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.35, "eyeLookDownRight": 0.35, "eyeSquintLeft": 0, "eyeSquintRight": 0, "jawOpen": 0, "mouthPressLeft": 0, "mouthPressRight": 0, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0, "browDownRight": 0, "browInnerUp": 0, "cheekSquintLeft": 0, "cheekSquintRight": 0, "noseSneerLeft": 0, "noseSneerRight": 0, "headYaw": 0, "headPitch": -4, "headRoll": 0}, "layer": "performance"},
  {"frame": 26, "end_frame": 34, "who": "son", "does": "An unexpected taste. His eyes stop moving and the inner brows draw slightly together.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.3, "eyeLookDownRight": 0.3, "eyeSquintLeft": 0, "eyeSquintRight": 0, "jawOpen": 0, "mouthPressLeft": 0, "mouthPressRight": 0, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0.22, "browDownRight": 0.15, "browInnerUp": 0.2, "cheekSquintLeft": 0, "cheekSquintRight": 0, "noseSneerLeft": 0, "noseSneerRight": 0, "headYaw": 0, "headPitch": -3, "headRoll": 0}, "layer": "performance"},
  {"frame": 42, "who": "son", "does": "His nose wrinkles and one side of his upper lip starts to lift. The tumbler leaves his mouth.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.25, "eyeLookDownRight": 0.25, "eyeSquintLeft": 0.3, "eyeSquintRight": 0.22, "jawOpen": 0.05, "mouthPressLeft": 0, "mouthPressRight": 0, "mouthUpperUpLeft": 0.45, "mouthUpperUpRight": 0.2, "browDownLeft": 0.4, "browDownRight": 0.3, "browInnerUp": 0.15, "cheekSquintLeft": 0.3, "cheekSquintRight": 0.2, "noseSneerLeft": 0.5, "noseSneerRight": 0.32, "headYaw": 0, "headPitch": -6, "headRoll": -2}, "layer": "performance"},
  {"frame": 52, "end_frame": 62, "who": "son", "does": "His head draws back, chin tucked. He presses his lips together to hold the liquid in, then forces himself to swallow.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.1, "eyeLookDownRight": 0.1, "eyeSquintLeft": 0.45, "eyeSquintRight": 0.35, "jawOpen": 0, "mouthPressLeft": 0.75, "mouthPressRight": 0.65, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0.5, "browDownRight": 0.4, "browInnerUp": 0, "cheekSquintLeft": 0.4, "cheekSquintRight": 0.32, "noseSneerLeft": 0.45, "noseSneerRight": 0.35, "headYaw": 0, "headPitch": -9, "headRoll": -3}, "layer": "performance"},
  {"frame": 70, "end_frame": 78, "who": "son", "does": "The wave of disgust peaks: eyes squeezed almost shut, mouth a little open, one side of the lip higher. His shoulders tense.", "expression": {"eyeBlinkLeft": 0.65, "eyeBlinkRight": 0.55, "eyeLookDownLeft": 0, "eyeLookDownRight": 0, "eyeSquintLeft": 0.8, "eyeSquintRight": 0.7, "jawOpen": 0.2, "mouthPressLeft": 0, "mouthPressRight": 0, "mouthUpperUpLeft": 0.75, "mouthUpperUpRight": 0.45, "browDownLeft": 0.7, "browDownRight": 0.55, "browInnerUp": 0, "cheekSquintLeft": 0.65, "cheekSquintRight": 0.5, "noseSneerLeft": 0.85, "noseSneerRight": 0.65, "headYaw": -6, "headPitch": -8, "headRoll": -4}, "layer": "performance"},
  {"frame": 80, "who": "son", "does": "He puts the tumbler down on the table with controlled haste.", "sound": "a steel tumbler set down hard on a wooden table", "layer": "performance"},
  {"frame": 88, "end_frame": 96, "who": "son", "does": "The face loosens but does not recover. Lips part, brows stay low, he breathes out through his mouth: queasy.", "expression": {"eyeBlinkLeft": 0.2, "eyeBlinkRight": 0.15, "eyeLookDownLeft": 0.4, "eyeLookDownRight": 0.4, "eyeSquintLeft": 0.35, "eyeSquintRight": 0.3, "jawOpen": 0.15, "mouthPressLeft": 0, "mouthPressRight": 0, "mouthUpperUpLeft": 0.2, "mouthUpperUpRight": 0.1, "browDownLeft": 0.35, "browDownRight": 0.25, "browInnerUp": 0.3, "cheekSquintLeft": 0.2, "cheekSquintRight": 0.15, "noseSneerLeft": 0.3, "noseSneerRight": 0.2, "headYaw": -3, "headPitch": -6, "headRoll": -2}, "layer": "performance"}
]
```

## Example: confusion, recognition, disgust, betrayal
120 frames at 24 fps, with the mother behind him. The line means "That isn't milk, it's the water the rice was washed in." Have a Kannada speaker check wording before a real film. His eyes move at frame 40 and reach her at 46; the head starts only then.

```json
[
  {"frame": 0, "end_frame": 24, "who": "son", "does": "Mild confusion. He looks down at the tumbler in his hand, lips slightly apart, one brow lower than the other.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.4, "eyeLookDownRight": 0.4, "eyeLookInRight": 0, "eyeLookOutLeft": 0, "eyeSquintLeft": 0, "eyeSquintRight": 0, "eyeWideLeft": 0, "eyeWideRight": 0, "jawOpen": 0.1, "mouthFrownLeft": 0, "mouthFrownRight": 0, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0.3, "browDownRight": 0.14, "browInnerUp": 0.15, "browOuterUpLeft": 0, "browOuterUpRight": 0, "noseSneerLeft": 0, "noseSneerRight": 0, "headYaw": 0, "headPitch": -7, "headRoll": 3}, "layer": "performance"},
  {"frame": 12, "end_frame": 44, "who": "mother", "does": "Behind him, over his left shoulder, she speaks lightly, as if it were nothing.", "dialogue": "ಅದು ಹಾಲಲ್ಲ, ಅಕ್ಕಿ ತೊಳೆದ ನೀರು.", "layer": "performance"},
  {"frame": 32, "end_frame": 40, "who": "son", "does": "The words arrive. He stops moving. Only his lids lift.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.3, "eyeLookDownRight": 0.3, "eyeLookInRight": 0, "eyeLookOutLeft": 0, "eyeSquintLeft": 0, "eyeSquintRight": 0, "eyeWideLeft": 0.25, "eyeWideRight": 0.2, "jawOpen": 0.12, "mouthFrownLeft": 0, "mouthFrownRight": 0, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0.1, "browDownRight": 0.05, "browInnerUp": 0.25, "browOuterUpLeft": 0, "browOuterUpRight": 0, "noseSneerLeft": 0, "noseSneerRight": 0, "headYaw": 0, "headPitch": -7, "headRoll": 3}, "layer": "performance"},
  {"frame": 46, "who": "son", "does": "His eyes go to the voice at his left. His head has not moved yet.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0, "eyeLookDownRight": 0, "eyeLookInRight": 0.6, "eyeLookOutLeft": 0.6, "eyeSquintLeft": 0, "eyeSquintRight": 0, "eyeWideLeft": 0.3, "eyeWideRight": 0.25, "jawOpen": 0.14, "mouthFrownLeft": 0, "mouthFrownRight": 0, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0, "browDownRight": 0, "browInnerUp": 0.35, "browOuterUpLeft": 0.15, "browOuterUpRight": 0.2, "noseSneerLeft": 0, "noseSneerRight": 0, "headYaw": 0, "headPitch": -7, "headRoll": 3}, "layer": "performance"},
  {"frame": 62, "end_frame": 78, "who": "son", "does": "Recognition. His head has followed his eyes round to his left. He holds her gaze, stunned, brows high, mouth open.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0, "eyeLookDownRight": 0, "eyeLookInRight": 0.2, "eyeLookOutLeft": 0.2, "eyeSquintLeft": 0, "eyeSquintRight": 0, "eyeWideLeft": 0.55, "eyeWideRight": 0.45, "jawOpen": 0.28, "mouthFrownLeft": 0, "mouthFrownRight": 0, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0, "browDownRight": 0, "browInnerUp": 0.65, "browOuterUpLeft": 0.35, "browOuterUpRight": 0.45, "noseSneerLeft": 0, "noseSneerRight": 0, "headYaw": 38, "headPitch": 1, "headRoll": 0}, "layer": "performance"},
  {"frame": 92, "end_frame": 98, "who": "son", "does": "Disgust. He turns slowly back to us as the taste returns: nose wrinkled, upper lip lifting on one side, eyes narrowed.", "expression": {"eyeBlinkLeft": 0, "eyeBlinkRight": 0, "eyeLookDownLeft": 0.15, "eyeLookDownRight": 0.15, "eyeLookInRight": 0.05, "eyeLookOutLeft": 0.05, "eyeSquintLeft": 0.45, "eyeSquintRight": 0.35, "eyeWideLeft": 0, "eyeWideRight": 0, "jawOpen": 0.18, "mouthFrownLeft": 0.2, "mouthFrownRight": 0.25, "mouthUpperUpLeft": 0.55, "mouthUpperUpRight": 0.28, "browDownLeft": 0.45, "browDownRight": 0.35, "browInnerUp": 0.4, "browOuterUpLeft": 0, "browOuterUpRight": 0, "noseSneerLeft": 0.7, "noseSneerRight": 0.5, "headYaw": 8, "headPitch": -4, "headRoll": -2}, "layer": "performance"},
  {"frame": 108, "end_frame": 120, "who": "son", "does": "Quiet betrayal, held to the cut. Inner brows raised, corners of the mouth pulled down, a trace of disgust still at the nose, eyes on nothing.", "expression": {"eyeBlinkLeft": 0.12, "eyeBlinkRight": 0.08, "eyeLookDownLeft": 0.1, "eyeLookDownRight": 0.1, "eyeLookInRight": 0, "eyeLookOutLeft": 0, "eyeSquintLeft": 0, "eyeSquintRight": 0, "eyeWideLeft": 0, "eyeWideRight": 0, "jawOpen": 0.1, "mouthFrownLeft": 0.5, "mouthFrownRight": 0.42, "mouthUpperUpLeft": 0, "mouthUpperUpRight": 0, "browDownLeft": 0.12, "browDownRight": 0.08, "browInnerUp": 0.75, "browOuterUpLeft": 0, "browOuterUpRight": 0, "noseSneerLeft": 0.18, "noseSneerRight": 0.1, "headYaw": 3, "headPitch": -5, "headRoll": -3}, "layer": "performance"}
]
```
