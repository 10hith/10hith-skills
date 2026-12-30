# Muse Video, and Muse for pictures

For speaking scenes, use [dialogue and reaction timing](../references/dialogue-previz.md) to match the acting, voice track and subtitles to the selected cut.

The model used for `films/king-cobra-ants` (nine scenes, one take each, and a new version of scene 6, all on 26 December 2026). `cine.py export PLAN --generator muse` writes the prompt in the form that worked. Findings below come from that film's `video-model/REVIEWS.md` and `RUN_LOG.md`; they are one film's experience, not a specification. Paths that begin with `films/` name the project where something was learned; they may not exist in yours.

**Never send anything by yourself.** Each generation uses the user's allowance. Prepare the files with [issue-muse-job](../../issue-muse-job/SKILL.md), then ask.

| What happened | So |
|---|---|
| Prompts over 4,000 characters are refused; one of 3,761 was cut short because Muse adds its own text | The exporter stops at 3,500 |
| Clips of up to about 10 s were made; 17 s was made in two halves joined at a cut | Split long scenes at an existing cut |
| Colours and shapes of the blockout came through: grey ball trees, a turquoise chest | Keep the colour key in the prompt; set pieces in plain dark greys; check every shot for leaks |
| Cuts inside a take came up to 7 frames late, once 4 frames early | One shot for each generation when a cut must be exact. A join of two parts is exact |
| A key shot made alone, with a still camera and clear poses in the blockout, kept all its beats in order and close to their frames (S14, second version) | Give the most important shot of a scene its own generation, a locked camera and one clear pose for each beat |
| Crowds came out as a handful | Do not let a story point depend on number |
| A frame with grey light, used as a reference, made the next scene grey | Use a finished frame for one thing only, and pick it for its light |
| Everything in a reference picture was copied, also what the text ruled out: a big leaf, a gold mark on a chest, the leaves in front | Clean the picture first: crop it or choose another frame. Words do not remove what a picture shows. Look at every picture for things that must not be in the shot |
| Two parts made separately showed the same place with the tree on the other side and another light | Give the second part the last frame of the first as an image, always when both show the same place |
| With the blockout video as input, Muse copied its dolls, blocky walls and ball trees, whatever the text said. Twelve shots made from one still picture each, with no blockout video, had natural people and followed their beats; the camera held still in nine (Foot-Wash, 28 December 2026) | When the look matters more than exact movement: make a still picture of each shot first (blockout frame as rough layout, character sheets, place picture), check it, then start the clip from it. One shot for each clip, two clips in a message. Builders: `films/the-foot-wash/video-model/build_keyframes.py`, `build_clips.py` |
| Close-ups crept in 6 to 8 % although the prompt said locked camera; wide shots did not move | Measure with `film-review`'s `scripts/drift.py` (needs numpy); take the creep out in the edit |
| Framing came out closer than the blockout | Leave room around anything that must stay in frame |
| Elephants that flee in the blockout (rump colour towards us) came out facing us. The colour key named the rump colour but no text said which way they face, and a reference frame showed them facing us (Panipat, 27 December 2026) | Give the body `front_back` in the registry and `facing` in every shot: `export` then writes what the two colours mean and which side the camera sees, and `check` refuses a plan without it. A prompt written by hand needs the same section, WHICH WAY THEY FACE. Use no reference picture that shows it facing the other way. In the review, compare the facing of every body with the blockout |
| Muse Video 2 had no slot for audio: four pictures and a silent blockout video were attached, the WAV could not be. A prompt that still named `@Audio1` was refused; without it, all three lines came out word for word within about 0.2 s of the times written in the prompt (Ninja Loan, 29 December 2026) | Leave rough voices out of the attachments and the prompt. Write words, speaker and times in the prompt; keep the WAV for comparison |
| The same take, with the blockout attached and "copy ONLY camera, never the bodies" plus photographic sheets of every person and the place, showed no blockout shapes in the stills, and kept the whip pan and framing. Unlike Foot-Wash above | Worth attaching when the camera work matters and photographic sheets exist. Still look for leaks |
| A reference video of 81 frames was refused: the least is 96 | Make a guide at least 4 s long at 24 fps; hold its last frame if the shot is shorter, and trim the result |
| A locked 4 s shot started from a clean frame of the earlier take, with no blockout: framing, faces and light matched, and a hand lifted a glass cleanly | The best way so far to replace one shot of a finished take |
| A line in a new clip came late, with a gap after its first word | Ask for the whole length, keep the tail, and lay the better reading from another take under it where the lips allow |
| "Ease in" and "he leans forward" in one shot: an 11 % push in the blockout, which had no lean, came back as 35 to 40 % and never settled. It read as an aimless zoom | One move at most, with its stopping point in words. Lock the camera for a reaction. Ask only for what the blockout shows |
| Its cuts came 2 frames late, then 8 and 11 frames early; the picture was 1280x720 scaled up to 1920x1080 | Do not count on exact cuts inside a take, or on real 1080p detail |
| Props vanished or came back between scenes | List them under `constraints.fixed` in every shot |

## The message and sending

Use [issue-muse-job](../../issue-muse-job/SKILL.md) for every job, video or picture. It checks the files, writes the message with full save paths (user, 28 December 2026: every message asks Muse to save on this Mac), sends in Main chat after the user's yes, and checks the result. Do not fill in a message by hand.

- **The blockout colours are labels, not the look.** Put the colour key in the job's `notes`, and in the prompt: COLOUR = THING. Two colours on one body: COLOUR = its front, COLOUR = its back.
- Two parts are two jobs. Give the second the last frame of the first, then join with a hard cut. Without it, place and light change at the join.
- Choose the first clip of a film with care: later scenes take their look from it.
- Older messages in `films/king-cobra-ants/video-model/` ask for silent vertical video. Do not copy them for a film with speech or another shape.

## Pictures: places, objects, character sheets

First used for `films/the-foot-wash/art/` on 27 December 2026. Official guides, read that day: [prompting](https://dev.meta.ai/docs/skills/image-generation.md), [a consistent series](https://dev.meta.ai/docs/cookbook/anchored-image-series.md).

**Pictures may be made more than once** (user, 27 December 2026: "It can regenerate images/picture more than once if it differs"). Muse compares each picture with its prompt and makes it again if something that matters differs. This is for pictures only. A video clip is still made once, and still needs the user's yes.

| What happened | So |
|---|---|
| Muse stops after four pictures for one message | Two pictures in a message, so that there is room to make them again |
| 1920x1080 is offered; a picture takes 10 to 20 s | Ask for that size |
| A first picture, handed on as `@Image1`, kept a hall the same from night to sunrise, and a gate from sunrise to noon | Make the anchors first: one place, one face. Then hand them on, and say what to take from them and what not |
| Asking for pores and "everything on him is real" gave a face like a photograph, although the text also said "designed" | Put the design of the face first: large eyes, few broad planes, smooth skin, solid shapes for hair. Never ask for skin detail. Say real only about cloth and places |
| The opposite went too far: "eyes a third larger, hands slightly large, exaggerate" gave cartoon people, and the video made them more so. The user wants natural proportions, a face with little fine detail, and a body and clothes like real life (28 December 2026) | For grown-up human stories give a picture with the right balance as the first reference (`films/the-foot-wash/art/refs/look_balance.png`), ask for normal size of nose, eyes, hands and feet, and say only that the face is not too detailed |
| Video copied the puppets' stick limbs, wedge feet and bead scarves from the blockout | Say in the prompt: copy ONLY camera, positions, movement and timing, NEVER the bodies |
| Two men in a shot got the same face | Put the picture of the one who must differ first, and describe his age and skin in the text |
| A reference sheet hands on its face with its clothes | Crop the head off when only the clothes are wanted |
| Straight apostrophes become curly ones in the message box, and `go.sh` then refuses to send | Write curly ones in the message |

- Places without people, characters on a plain grey ground: the official advice, and it keeps things from leaking into other pictures.
- A job with `kind` `Image` already tells Muse to compare, try up to three times and keep the others as `_try1`, `_try2`.
- A filled example: `films/the-foot-wash/art/messages/`; all texts are in `art/build.py`.
