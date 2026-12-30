# path-trace

A line grows along a path to show something that travels unseen: a fault, a sound, a scent, a route.

- **Node:** `polyline` with `points` along the real thing, `passes: ["review", "composite"]`.
- **Tracks:** `trim_end` 0 to 1 while it travels, `linear`. `opacity` 1, then 0 once it has arrived.

```json
{"target": "trace", "property": "trim_end", "curve": "linear", "keys": [[6, 0], [24, 1]]},
{"target": "trace", "property": "opacity", "curve": "linear", "keys": [[26, 1], [34, 0]]}
```

- **Timing:** wait a few frames after the cut, so the viewer has read the picture. Set `arrives` to the frame where it reaches the cause and `clear_by` to a frame before the reaction.
- **Hierarchy:** nothing else moves while it travels. Its colour appears nowhere else in the frame.
- **Avoid:** crossing a face; arriving together with the reaction; a path that does not follow anything real.
- **Fallback:** on a straight path, a plain line with a moving end. Otherwise make the thing itself move.
