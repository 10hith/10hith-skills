# Compile and review

**Plan many times, generate once.** Steps 1 to 6 are repeated until nothing is left to change. Steps 7 to 9 happen once.

1. `cine.py check PLAN`. A plan with a `style` goes on with [hybrid-3d-realism.md](hybrid-3d-realism.md).
2. `cine.py export PLAN [--shot ID] [--generator generic|muse]`. Read `prompt.txt` as if you knew nothing else: does it tell the same events in the same order?
3. Locked camera: `cine.py render shots/ID/rNNN --size 960x540` (a few seconds). Moving camera: see [../adapters/previz-dashboard.md](../adapters/previz-dashboard.md).
   **An action is rendered twice: held, then moving.** First with `step` on everything that moves: can the action be followed, and is the rhythm right? Change poses and frames until it is. Then choose the curves and render again.
4. Look at frames of `review.mp4`, `conditioning.mp4` and `with-graphics.mp4`: the first, the last, and every key frame. A clean run proves nothing about the picture. In the worked example the checks passed while the robot's glance could not be told from its working gaze.
   ```sh
   ffmpeg -v error -i review.mp4 -vf "select='eq(n,0)+eq(n,24)+eq(n,72)',scale=480:-1,tile=3x1" -fps_mode vfr -frames:v 1 look.png
   ```
5. Ask:
   - Do the key poses alone, side by side, tell the action? Does anything move without weight? See [../motion/poses-and-timing.md](../motion/poses-and-timing.md).
   - Does every body face the way `facing` says, in the blockout and in every reference picture? A picture with the body the other way round wins over the words: crop it or take another.
   - Does the eye go where the beat's `attention` says, in that order?
   - Is each graphic gone before the reaction it prepares?
   - Is the shot clearer with the graphic than without? If not, remove it.
   - Do things stay in the hand that holds them? Does the last pose read without sound?
   - Is `conditioning.mp4` free of names, marks and graphics?
6. Write the findings as a review file and record it with `cine.py review shots/ID/rNNN FILE`. `rerun` names the stage to go back to. Findings on a rendered blockout do not count for the generated film; review that separately.
7. Show the user the final blockout and the prompt. Go on only when no open question is left that a generation would have to answer. **Sending to a video model costs money or allowance: always ask first.**
8. Generate once. Compare with the blockout at the same frames, first which way every body faces, crowds and views from above too; check that the anchors still fit, then lay `composite.mov` over it once.
9. Record it with `cine.py attempt` and judge it once with `cine.py review FILE`. Tell the user in a few lines what worked and what is off, and stop. No second take, no list of fixes to try, unless they ask. The lessons serve the next shot: [Evolution](../KNOWLEDGE-MANAGEMENT.md#evolution). `check --generator NAME` and `export` then show the lessons that apply to the next shot.

Before the generation, this is where a fault is mended. Afterwards it is only noted there, for the next film:

| What is wrong | Belongs to |
|---|---|
| A pose is missed or cannot be read | The plan's events and poses, or [acting-over-time.md](acting-over-time.md) |
| The camera drifts | The conditioning video first, then the model's guide |
| A graphic sits beside its anchor | Compositing: move the node to where the thing really is. This needs no new generation |
| It is clear what happens but not why | Directing: the beat and its pattern |
| Unsure | Write the cause as a guess. Do not generate to find out |

`shots/manifest.json` says for every output whether it is `planned`, `exported`, `rendered` or `reviewed`. Do not call something done that stands lower in that list.
