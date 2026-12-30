# Choosing a curve

A curve says how a move is spread between two keys. It cannot mend a wrong pose or a wrong length: settle those first, see [poses-and-timing.md](poses-and-timing.md).

| It should feel | Curve | Start with, at 24 fps |
|---|---|---|
| Calm, sure of itself, from rest to rest | `ease_in_out` | 12-24 frames |
| Quick to answer, softly arriving: a hand, a graphic that appears | `ease_out` | 6-10 |
| Falling, or leaving the frame: slow at first, hard at the end | `ease_in` | 6-12, and the next thing starts on the last frame |
| Steady and without will: a signal, a machine, a fade | `linear` | what the distance needs |
| Not moving but changing: a pose, a gaze, a switch; or a look at held poses | `step` | - |
| Gathering first: a jump, a shove, a creature about to run | `back` | 10-16 |
| Springy or heavy, unable to stop at once | `overshoot` | 8-14 |

The frame counts are starting values, chosen and not measured. At 30 fps take a quarter more.

## Back and overshoot
- `back` goes a tenth of the way backwards before it leaves. `overshoot` goes a tenth too far, a little after the middle, then settles.
- A tenth of a long way is a lot, and of a short way cannot be seen. Below about 6 frames there is no time for either.
- They work only on `xy`, `offset` and `scale`. Something cannot be more than fully visible.
- The curve counts between **every** two keys of its track. A move with several keys would spring at each; leave only the two that matter.
- For both at once, or another amount, write the extra poses as keys with `ease_in_out`. This prepares, goes slightly past, and rests:

```json
{"target": "plug", "property": "xy", "curve": "ease_in_out", "keys": [[10, [0.5, 0.6]], [14, [0.48, 0.6]], [22, [0.72, 0.6]], [27, [0.7, 0.6]]]}
```

- **Avoid** them on a quiet or sad move, on something that is held or lies on something, and on everything at once. One springy thing in a shot is seen; five are noise.

Source: study `keyframe-like-a-pro-full`, 242-275 s and 400-408 s. There the spacing is made with poses, not by naming a curve; the table is this skill's own advice.
