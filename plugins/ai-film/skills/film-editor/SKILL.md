---
name: film-editor
description: Organise a film's working files and editing decisions - the storyboard, a versioned cut list (timeline) of clips with exact frames, which version of each clip is selected, subtitle files, and a log of artefacts. Use whenever the user wants to stitch clips on a timeline, plan or change a cut, create or update a storyboard, keep track of takes and versions, write or fix subtitles, or tidy a film's out/ and direction/ folders, even if they do not say "edit". Also use to put clips together with motion graphics, titles, maps, voiceover, music or captions, and to start, open or stop the HyperFrames editor for a film. Joins plain clips with ffmpeg, mixed films with HyperFrames, never NodeTool.
---

# Film editor

The editor's job is to keep one true answer to "what is the film right now?": which clips, which version of each, in what order, cut where, with which words on screen. Everything is written as small text files in the film's folder, so it can be read, compared and kept in git.

**No NodeTool** (user decision, 2026-12-26). ffmpeg (already installed) and ordinary local tools are fine. Look at video and pictures with your own ability; use ffmpeg for the mechanical parts (probing, joining, trimming, frame grabs). Ask before installing anything new.

**A film that mixes clips with motion graphics, voice, music or captions is edited in HyperFrames** (user decision, 2026-12-27). Read [references/hyperframes.md](references/hyperframes.md); `scripts/edit.sh` makes, opens and stops the editor. Job 2 (timeline) and "Joining" below are then done there.

## Folder for one film

Work inside `films/NAME/`. Create only what is needed.

```
direction/storyboard.md      story as shots: one block per shot (template: storyboard.md)
direction/timeline.json      the cut list (template: timeline.json)
direction/subtitles/         NAME.vN.srt, one file per version
direction/reviews/           written by film-review; never edit them here
SHORT-edit/                  the HyperFrames edit, if the film has one
out/                         finished clips, named NAME_SCENE_vN.ext. Never overwritten
ARTEFACTS.md                 one line per file that matters (below)
```

A film that already has a plan (`direction/plan.json`, `FILM_PLAN.md`, `pack/story/shots.json`) keeps it. The storyboard and timeline are written *from* it and say which file they came from. Do not change a plan or its frame counts to suit the timeline.

## Jobs

### 1. Storyboard
One block per shot: id, planned frames and seconds, "camera sees", what changes in the shot, who is in it, the line or subtitle, the picture source (sheet, blockout frame, generated frame, or "none yet"). Copy from the plan; mark what is invented. Do not draw anything unless asked; point to existing sheets and frames. Update by adding a dated note, not by silently rewriting.

### 2. Timeline (cut list)

For [reviewed Hybrid 3D shots](../cinematic-director/references/clip-review.md), run `python3 -B "$director/scripts/continuity.py" cut direction/shots/manifest.json` from the film. This prints candidate ranges with inclusive out frames. Keep the original approved source, then use only the added frames of a returned full extension. An addition alone starts at frame zero. Check the actual join for repeats, gaps and audio overlap. Compare both totals, preserve the supplied fps ratio, and take the user's selection before writing a timeline. A changed decision or hash requires rechecking the cut.

`timeline.json` lists clips in order. Each entry says: the file, the in-frame and out-frame used from it, its frame count, the start frame in the film, the version, and why. Cuts are whole frames at the film's fps.

- Frames, not seconds, are the truth. Seconds are written beside them for people.
- Start frames are computed, never guessed: each start = previous start + previous length. Check that the total equals the plan's total and say so if it does not.
- Trim by choosing in/out frames. Do not change a clip's speed unless the user says so.
- Every clip in the timeline must exist on disk. Check by listing the folder.
- Note which clips are silent. Sound is another list, `audio`, in the same file.
- A new version of the timeline gets a new number (`"version": 2`) and a `changed` note; keep the old file as `timeline.v1.json`.
- Choosing between two takes of a scene is the user's decision. Record the choice and who made it; do not make it quietly. The default is whichever `FILM_PLAN.md`, `RUN_LOG.md` or `REVIEWS.md` already say is selected.

### 3. Subtitles
Write standard SRT (`1`, `00:00:01,000 --> 00:00:03,500`, text, blank line). Source of the words, in order: the film's script, the spoken audio you have listened to, then the user. Say which. Times come from the timeline's frames at the film's fps, not from guesses; no line longer than two lines of about 40 characters; at least about 1 second on screen; never overlapping. A silent film gets no subtitle file unless the user wants one. Check the file by re-reading it against the timeline: every line inside the film's length, in order, no gaps in numbering.

### 4. Artefact log
`ARTEFACTS.md` has one line per file that matters: path, what it is, version, status (`selected`, `superseded`, `draft`, `rejected`), made from what (plan, blockout, model, date). Superseded files stay; never delete or overwrite a clip. Update the log whenever a file is added or the selected version changes.

### 5. Revision from a review
Given a `film-review` report, list only the findings that need an editorial change (a re-cut, a different take, a trim, subtitle fix). For each: the timeline change in frames, or "needs a new generation, ask the user". Then propose the new timeline version and wait for the user's yes before saving it.

## Joining (making one video from the timeline)

Build it from `timeline.json` with ffmpeg: trim each clip by its `in`/`out` frames (re-encode, since stream copy cuts only on keyframes), keep speed unchanged, join with hard cuts unless the timeline says otherwise, add the audio list and burn nothing in unless asked. Write to a new file `out/NAME_<scope>_vN.mp4`, never over an existing one. Match the film's fps and size and add `-an` for silent films. Afterwards check frame count, size and fps against the timeline, look at the frames either side of every cut, then run `film-review`; a clean exit proves nothing. Subtitles go in as a separate `.srt` or a separate burned-in copy, not the master.

## Rules

- Never overwrite a clip, a plan or an earlier timeline. New file, new version number.
- The film's own rules decide story, approvals and spending (`CLAUDE.md`, `FILM_PLAN.md`). No paid generation, no publishing, without the user's yes.
- Do not choose the film's final look, music or voice. Ask.
- Say what you checked (files exist, frames add up) and what you did not (picture, sound).

## Related skills

`hyperframes`, `hyperframes-cli`, `hyperframes-registry`, `media-use` (installed for this user: how HyperFrames works), [film-voice](../film-voice/SKILL.md) (narration and voices, with timings and subtitles), `film-review` (find the gaps), `cinematic-director` (story to shots, plans, blockouts), `previz-blockout` (blockout clips), `painted-set-film`, if the project has it (3D characters on painted backgrounds).
