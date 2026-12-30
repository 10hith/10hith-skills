# Poses and timing

For a body, a prop or a graphic that acts. Settle three things in this order, because each is cheap to change only until the next one is built on it: **poses, timing, movement**.

## Choose the poses
1. **The story poses.** The three to five that would tell the action as a comic. The preparation (the wind-up, the gathering) is one of them. If a stranger cannot follow these, movement will not help.
2. **The poses just before and just after.** A small dip the other way before a move, a little too far at its end, then rest. Only where weight or surprise needs it.
3. **One pose in the middle** of each big change. Never more than one before the timing is settled.

## Four questions for the pose in the middle
A plain average of its two neighbours looks weightless. So:
- **What leads?** One part is ahead and the rest follows: hips before the arm, wrist before the bat, eyes before the head.
- **Where is the weight?** On which foot, and how low is the body?
- **Which path?** Hands, head and feet mostly travel in arcs.
- **Which end is it close to?** Close to the start: it sets off slowly and arrives hard. Close to the end: it goes quickly and comes softly to rest.

## Then the timing
Hold every pose still and play it: a picture story in rhythm. **A move feels about twice as long as its middle pose is held.** To change the speed, move the middle pose in time, not the ones around it. Hold a pose that must be read; a hold needs a key at its start and at its end.

In the plan, `pose` and `gaze` are always held. For everything else set the curve to `step` for this look. A middle pose is one more entry in the registry with its own key:

```json
{"target": "robot", "property": "pose", "curve": "step", "keys": [[0, "freeze"], [12, "lean_in"], [16, "reach"]]}
```

Here `lean_in` is held for 4 frames, so the reach feels about 8 frames long: a third of a second at 24 fps.

## Only then let it move
Replace `step` with a curve from [easing.md](easing.md). If it now looks worse than the held version, the poses or the timing were wrong; go back to them, not to the curve. Marks and trails come last, over finished movement.

The flat blockout never blends poses. For bodies that move, hand the agreed poses and frames to `previz-blockout`, or to `character-movement`, if the project has it, for a finished 3D character.

Source: study `keyframe-like-a-pro-full`, 103-570 s and 748-805 s. The rule of twice as long is that teacher's experience, not a measurement.
