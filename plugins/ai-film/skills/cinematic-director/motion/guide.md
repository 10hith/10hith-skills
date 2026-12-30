# Motion graphics

One question decides every graphic: **what should the viewer understand now that the character alone would leave unclear?** If there is no answer, use none and say so in `graphics.purpose`. The film without graphics is the normal case.

| Purpose | Example | When it is there |
|---|---|---|
| Explain what cannot be seen | A fault running along a cable | Follows the thing, stops at the cause, gone before the reaction |
| Show a thought | A small picture above the head | Enters after the gaze lifts, vanishes when reality interrupts |
| Direct attention | One pulse around a latch | Peaks before the reach, gone before contact |
| Show progress | A filling gauge | In clear space; the threshold sets off the action |
| Join two shots | A dial becomes the moon | Same centre and radius on both sides of the cut |
| Mark an impact | Short strokes | On contact, gone before the recovery pose |

Cards with keys to copy: [path-trace.md](path-trace.md), [attention-pulse.md](attention-pulse.md), [impact-marks.md](impact-marks.md). A new technique gets its own card here first: `graphics.items[].technique` must name one.

How things move, for graphics, props and bodies alike: first [poses-and-timing.md](poses-and-timing.md), then [easing.md](easing.md) for the curve.

## Before drawing anything
A thing inside the world is often stronger: a shadow, a swinging cable, one bright colour, a turned head. It needs no compositing and cannot drift. Two versions of the same shot to compare: `../examples/repair/plan.json` and `plan-no-graphics.json`.

## Where a graphic lives
- **Fixed to the screen:** give `xy`. For titles and captions.
- **Fixed to a thing:** give `anchor` and `offset`. The graphic follows that node and keeps its size.
- **Inside the world,** with perspective and things passing in front: not possible in the overlay. Build it in the blockout (`previz-blockout`), or in the film's own scene.

If the anchor leaves the frame or goes behind something, end the graphic before that with `opacity` or `visible`. Nothing hides it by itself.

## Which pass
| Pass | Who sees it | Contains |
|---|---|---|
| `review` | Us | Everything, with names, poses, gaze and frame numbers |
| `conditioning` | The video model | Stand-ins and set. Never labels, circles or marks |
| `composite` | The audience | Exact graphics with transparency, laid over the finished shot once |

Something drawn into conditioning will be painted into the film, in the model's own way. So precise graphics go into composite only, and the prompt does not mention them. The checker enforces both.

After generation the anchor may have moved. Compare the finished shot at the graphic's key frames. If the thing sits elsewhere, move the node in the plan to where it really is and export a new revision; do not nudge the overlay by eye.
