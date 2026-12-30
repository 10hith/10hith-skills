# attention-pulse

One ring opens on a thing and fades. It says "here", once.

- **Node:** `circle` with `anchor` set to the thing and `radius_px` a little larger than it, `passes: ["review", "composite"]`.
- **Tracks:** `opacity` up in about 3 frames and down in about 8. `scale` from about .6 to 1.4, `ease_out`.

```json
{"target": "ring", "property": "opacity", "curve": "linear", "keys": [[24, 0], [27, 1], [35, 0]]},
{"target": "ring", "property": "scale", "curve": "ease_out", "keys": [[24, 0.6], [35, 1.4]]}
```

- **Timing:** peak before the gaze gets there, gone before the hand does. The frame counts are for 24 fps and were chosen, not measured from a film.
- **Avoid:** a second pulse; a pulse on a face; a thing already obvious by colour or movement.
- **Fallback:** leave it out, and let the gaze or a small movement of the thing point to it.
