# impact-marks

Shards burst out around the point of contact and are gone at once. They make a hit, a landing or a sudden noise felt.

- **Node:** `burst` with `anchor` or `xy` at the point of contact, `radius_px`, `width_px` (the thickest part of a shard, about a tenth of the radius; more looks like a flower), `strokes` (default 10; long and short take turns, so use an even number), `passes: ["review", "composite"]`. For a landing give `arc_deg` `[15, 165]` with 5 or 9 strokes: only upwards, never into the ground, and the middle one is long.
- **Tracks:** full from the frame of contact, away 5 or 6 frames later. `scale` grows, `ease_out`.

```json
{"target": "hit", "property": "opacity", "curve": "linear", "keys": [[23, 0], [24, 1], [26, 1], [30, 0]]},
{"target": "hit", "property": "scale", "curve": "ease_out", "keys": [[24, 0.5], [30, 1]]}
```

- **Timing:** the first full frame is the frame of contact, not one before. Gone before the recovery pose. Add it last, when the movement works without it. The frame counts are for 24 fps and were chosen, not measured.
- **Hierarchy:** once in a shot, for the one hit that matters. The body has to show the force: a stop, a squash, something thrown back.
- **Avoid:** pain or injury, which must not look funny or graphic; a face underneath; a hit the story hides; every footstep.
- **Fallback:** leave it out, and hold the contact pose for 2 frames.

Source: study `keyframe-like-a-pro-full`, 705-717 s.
