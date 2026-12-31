---
name: cinematic-director
description: Direct animated shots with intent and learn from films - study a YouTube link or video file into honest evidence and reusable staging patterns, turn a story into scenes, emotional beats and a checked shot plan, decide whether motion graphics help and time them, and compile the plan into a C++ blockout, a clean reference for a video model, its prompt and a separate graphics layer. Use this whenever the user shares a film, clip or YouTube link to learn from or analyse, asks how a scene is staged, wants a story broken into beats and shots, wants stronger staging, camera, attention, suspense or emotion in a shot, wants a trace, pulse, callout or other motion graphic in a shot, or wants a reference video and prompt for a video model, or asks for Hybrid 3D Realism (stylised 3D people in a photographic world) and its reusable actors and places, even if they do not say "direct". For only a moving blockout from a ready shot list use previz-blockout; for building the finished film use painted-set-film.
---

# Cinematic director

A story becomes scenes, beats and shots. A shot exists because something changes in it, and everything else (camera, pose, graphic, prompt) follows from that change. One checked file, the plan, holds these decisions; the blockout, prompt and graphics are written from it, so they cannot disagree.

Run commands from the **project's** main folder, so that its library is found, with `S` set to the full path of the `scripts` folder inside this skill's folder. Paths in these documents such as `../examples/` are inside this skill. Needs Python 3 and ffmpeg; drawing blockouts also needs clang++ and the Previz Dashboard.

## Pick a route, and read only its files

| The user says | Read | Give |
|---|---|---|
| "Analyse this clip", "What can we learn from this YouTube video?", "How is this scene staged?" | [prompts/analyse-video.md](prompts/analyse-video.md), and [references/contracts.md](references/contracts.md) when writing the study | What was really seen, beat map, shot evidence, new or extended patterns, and **the question which new things to accept** |
| "Stage a conversation", "Add rough dialogue", "Time the reaction" | [references/dialogue-previz.md](references/dialogue-previz.md), then the relevant adapter | Listener beats, rough voice timing, picture review and a version-matched audio or SRT handoff |
| "Direct this story", "Break this fable into shots", "Make this moment more tense" | [prompts/direct-story.md](prompts/direct-story.md), then `cine.py find` | Beats, shots, continuity, assumptions |
| "Use Hybrid 3D Realism", "Create a recurring actor or place", "Put her on this sofa", "Extend the approved clip" | [references/hybrid-3d-realism.md](references/hybrid-3d-realism.md); with speech or a changing face also [references/performance.md](references/performance.md) | Approved assets, a starting picture, and a checked job for each shot |
| "Show the fault running along the wire", "Do we need a graphic here?" | [motion/guide.md](motion/guide.md) and one card | Purpose, timing, pass and fallback, or a reason for none |
| "Make the blockout", "Write the prompt for the video model", "Is this shot right?" | [references/compile-and-review.md](references/compile-and-review.md), then the guide for the target in `adapters/` | Passes, prompt, checks, findings |
| "What do we have about lighting?", "Name this", "Label this", "Sort the library" | [CATALOG.md](CATALOG.md) | What was found, or the proposed names and labels |
| "Add this to the library", "What did we learn from that take?", "What can this skill not do yet?", "Retire this pattern", "Clean up" | [KNOWLEDGE-MANAGEMENT.md](KNOWLEDGE-MANAGEMENT.md), then one section of [references/library-commands.md](references/library-commands.md) | A list of proposed changes, then the changes that are allowed |

Do not open the studies or the example by default. Look up patterns with `find`; open one to three cards; open a study only to check its evidence.

What was learned is not in this folder. It is in the library, a folder `cinematic-library` in the project, which stays when this skill is replaced. `cine.py show` says where it is.

## Commands

```sh
S="<this skill's folder>/scripts"
python3 "$S/cine.py" find guilt discovery --cast 1     # up to three patterns, with their record and lessons
python3 "$S/cine.py" find --plan PLAN.json --beat b1 --model muse  # with the limits of that beat; find alone lists triggers
python3 "$S/cine.py" probe CLIP.mp4 -o FOLDER          # times, possible cuts, picture sheets
python3 "$S/cine.py" ingest FILE.json [--write]        # dry run without --write
python3 "$S/cine.py" abilities                         # what this skill can draw, and what it cannot do yet
python3 "$S/cine.py" catalog light forest              # everything with these labels, of every kind; alone, the whole catalog
python3 "$S/cine.py" waiting                           # new things that need the user's yes; decide records the answer
python3 "$S/cine.py" check FILE.json                   # any file of this skill; a plan also gets its lessons
python3 "$S/cine.py" export PLAN.json --generator muse # one folder per shot revision
python3 "$S/cine.py" asset find WORDS                  # approved actors, outfits, places; picture, composite, frame: see the style
python3 "$S/cine.py" render shots/ID/r001 --size 960x540
python3 "$S/cine.py" review shots/ID/r001 REVIEW.json  # findings on the blockout
python3 "$S/cine.py" attempt shots/ID/r001 --id NAME   # a try with a video model; then review FILE.json judges it
python3 "$S/test_cine.py"                              # after changing this skill; also test_hybrid.py
```

## Which skill does what

`film-voice`, `film-editor`, `film-review` and `issue-muse-job` come in the same plugin. The others may be missing: check the list of available skills, and say so if a needed one is not there.

This skill decides **what the audience should see and feel, and when**. Others make it. Hand over the plan, with its shot ids and frame counts unchanged.

| Need | Skill |
|---|---|
| Narration and character voices, and how long each scene lasts because of them. Before the shots | [film-voice](../film-voice/SKILL.md) |
| A blockout with moving cameras, walking and a live page for the user's comments | `previz-blockout` |
| The whole film: clips, motion-graphics pieces between them, voiceover, music and captions on one timeline | [film-editor](../film-editor/SKILL.md), its `references/hyperframes.md` |
| The finished film with modelled characters on painted backgrounds | `painted-set-film`, if the project has it: the plan fills its step 1 |
| A feeling that builds, glances, a face that thinks | This skill: [references/acting-over-time.md](references/acting-over-time.md). For a modelled 3D character, also `character-acting`, if the project has it |
| Walking, reaching, holding, weight of a modelled 3D character | `character-movement`, if the project has it |
| Finding what is wrong in a finished clip or film | [film-review](../film-review/SKILL.md) |
| Handing a finished prompt and its references to Muse, sending, checking the file that comes back | [issue-muse-job](../issue-muse-job/SKILL.md) |
| A character that does not exist yet | First look for a character library in the project. For a video model, a picture sheet is enough ([adapters/muse.md](adapters/muse.md)); for a 3D model, `character-from-reference`, if the project has it |

## Rules

- **Plan many times, generate once.** Change the plan and the blockout as often as needed; that is cheap. Then one generation for each shot, and it stands. Do not correct, retry or offer another take. Note what is off for the next film. Only the user can ask for a new take. This is about video; pictures may be made again until they fit ([adapters/muse.md](adapters/muse.md)).
- **Say how you know.** Seen, interpreted and invented are three different things. No exact times from samples, no camera moves from captions.
- **After every video, ask.** Say what is new, propose where it would go, and wait for the user's yes. Step 5 of [prompts/analyse-video.md](prompts/analyse-video.md). Nothing new is used or built before that.
- **Change the plan, never what was written from it.**
- **No graphic is the normal case.** A graphic is gone before the reaction it prepares, and never enters conditioning or the prompt.
- **Never edit an installed copy of this skill.** An update replaces it. Change the `ai-film` plugin in its source repository; what was learned about films goes into the project's library.
- **Before changing this skill or its library,** read who may change what in [KNOWLEDGE-MANAGEMENT.md](KNOWLEDGE-MANAGEMENT.md#governance).
- **Film work stays in the film's folder** (`films/NAME/direction/`). The library holds what is useful for other films.
- The project's `CLAUDE.md` and the film's `FILM_PLAN.md` decide story, approvals, tools and spending. Never send a paid generation or publish without the user's yes.
- Look at the frames before calling a shot good, and say what you did not check.
