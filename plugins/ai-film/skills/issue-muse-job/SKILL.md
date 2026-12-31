---
name: issue-muse-job
description: Prepare, check and, after the user's explicit yes, send one picture or video job to Muse through its Main chat, so that every image, blockout video, audio and subtitle file is really attached, the prompt names the same files, and the result is saved and checked on this Mac. Use whenever the user wants to generate something with Muse, asks for a Muse prompt, package or handoff, asks whether a Muse job includes the right references, or wants a finished Muse file checked, even if they only say "send it to Muse".
---

# Issue a Muse job

One job is one generation. A small manifest, `job.json`, lists its files; `scripts/job.py` checks them and writes the message. Never write or edit `muse_message.txt` by hand: it is built from the manifest, so the two cannot disagree.

Muse is an agent that reads this Mac. **Reading a file is not the same as giving it to the generator.** A file under "review for timing" may never reach the model. Everything the model needs is an attachment with a slot (`@Image1`, `@Video1`, `@Audio1`), and the prompt says what to take from each slot.

For Hybrid 3D Realism use the exported job in its original folder. The checks compare the prompt, timing, attachment roles and files with the pinned handoff. They recheck any approved previous ending before writing, verifying or claiming a job. Re-export if the checks fail. Both image and video jobs in this workflow allow one generation. Never retry automatically.

## 1. Choose the inputs

Take them from the version the user selected, never from an older draft.

- [Muse findings](../cinematic-director/adapters/muse.md): limits, leaks and what worked. Read before writing the prompt.
- [Dialogue timing](../cinematic-director/references/dialogue-previz.md): only for speaking scenes.

| Input | Slot | Say in the prompt |
|---|---|---|
| Characters, place, props, expressions | `@Image1`, `@Image2`, ... | What to take from each. Look at every picture: whatever it shows can be copied |
| Blockout, **silent** picture master | `@Video1` | Copy camera, cuts, positions and timing. Never bodies, faces or surfaces |
| Voices ([film-voice](../film-voice/SKILL.md)) | none for Muse Video 2: it had no audio slot on 29 December 2026, and refused a prompt naming `@Audio1` | Words, speaker and times in the prompt. Keep the WAV to compare. If a model with an audio slot appears, use `@Audio1`, as long as the picture |
| SRT | none, timing notes | Its exact words and times also stand in the prompt. No captions on screen |

A blockout video keeps camera moves but its look has leaked into earlier clips. Tell the user this trade-off when attaching it. The other way is one checked still for each shot and no video. Their choice stands.

## 2. Is the scene ready?

A video model makes a weak shot weaker. Before writing the prompt, in the Previz Dashboard's folder (`$PREVIZ_DASHBOARD`, else `~/misc/previz-dashboard`), if the blockout was made there:

```sh
./previz story FILM                    # what is new in each shot, what starts each move, who slips out of frame
./previz ending FILM                   # the ending with and without its last shot. Watch it muted
./previz ending FILM --against v004    # after a change of length: what does the extra time tell us?
```

- A longer reaction needs something happening in it, not a new camera move. Hold the shot that has both sides of the story, and give someone an action the other must answer.
- The prompt asks only for what the previz shows. In Ninja Loan v005 the prompt had "he leans forward" and the previz did not; with "ease in" on top, a push of 11 % came back as 35 to 40 % and never settled.
- Say where every camera move stops. For a locked shot write *Locked camera from first to last frame. No push, zoom or drift.*
- To replace one shot, make only that shot. Use a clean frame of the accepted take, just after its cut, as the first frame.

## 3. Write the manifest and prompt

A shot exported by `cinematic-director` in a style has a checked `job.json` in its revision folder already, and so do its pictures. Go on with step 4. To change it, change the plan.

Otherwise put both in a new folder, `films/NAME/video-model/REVISION/issue/` (pictures: `films/NAME/art/jobs/JOB/`). [A filled example](examples/job.json); it shows every field, but Muse has since refused `@Audio1`. File paths are relative to the manifest.

| Field | Meaning |
|---|---|
| `title`, `model` | Name of the job; the model asked for |
| `kind` | `Video` or `Image` |
| `size` | `[width, height]` |
| `prompt` | Prompt file, at most 3,500 characters |
| `references` | In order: `slot`, `file`, `role`. May be an empty list |
| `use` | Optional, in a reference: `start`, `end`, `identity`, `guide` and so on. `previous` (the clip to extend) and `motion` (a performance to copy) may have their own length; every other video must match the job frame by frame |
| `extends` | Only for a native extension: `{"slot": "@Video1", "frames": 120, "result": "full"}`. `frames` is the length of the old clip. `full` means the old and new part come back together, `addition` only the new part. The job's own `frames` is the new part |
| `output` | New file; its folder exists. An existing file is never overwritten |
| `frames`, `fps`, `sound` | Video only. `sound` is `native` or `silent` |
| `srt` | Optional. Each cue's `start–end` in seconds (three decimals, en dash) and its words stand on one line of the prompt |
| `previz` | Optional. Name of the blockout project; `check` and `write` then refuse a film whose story checks fail |
| `notes` | Optional lines for the message: colour key and which way bodies face, continuity with an earlier clip |

With `@Video1`, make the job at least 96 frames (4 s at 24 fps): Muse refused a shorter guide. Trim in the edit.

A scene in two parts is two jobs. The second takes the first one's last frame as an image.

## 4. Check

```sh
J="<this skill's folder>/scripts"
python3 "$J/job.py" JOB.json check   # prints the message, writes nothing
python3 "$J/job.py" JOB.json write   # saves muse_message.txt beside it
```

The script checks that files exist and decode, prompt slots equal attachments, frames, length, size, sound tracks, SRT and output path, and refuses camera moves with no end, or a camera and an actor both coming closer. It cannot judge these, so read and look yourself:

- Does each picture match its role, and is it free of things that must not appear?
- Are the picture, sound and SRT from the same cut?
- Does the prompt tell the same events in the same order, with the right person speaking and visible?

Report to the user: the attachments with roles, prompt length, what was checked, and what is not known. Four pictures and one silent video together have worked. A native extension, a closing frame and a motion reference have not been confirmed either. For any other mix, whether Muse accepts it is **not known** until Muse answers; the message tells it to stop and report a slot it cannot attach. Link the prompt and message.

If anything changes after `write`, make a new `issue` folder (`issue-r2`). `verify` refuses changed inputs.

## 5. Send, only after an explicit yes to this job

"Prepare", "package" or "review" is not a yes. Video uses the user's allowance: one generation, no retake unless they ask. Never press **Upgrade**.

The tools are in `scripts/muse/` of this skill (`muse.py`, `usage.sh`, `paste.sh`, `go.sh`, `watch.sh`); `job.py` is in `scripts/`. Run them by full path from the project's folder. They need `agent-desktop` and the Muse app, and take the keyboard for a few seconds.

1. Run `usage.sh` and note the meter.
2. Use the **Main chat**, never a side chat, unless the user says otherwise. Take a snapshot (`python3 muse.py 5000`), press the button named `Main chat`, take another and confirm that chat is open, idle, and its message box is empty.
3. `job.py JOB.json verify`, then `paste.sh MESSAGE`. Look that the whole message is in the box.
4. `job.py JOB.json claim`, then `go.sh MESSAGE` once. `claim` writes `receipt.txt` and can succeed only once, so a job is not paid for twice. If `go.sh` reports `text mismatch, not sent`, fix the box and run `go.sh` again under the same claim. If it is unclear whether it was sent, look in the chat; do not send again.
5. `watch.sh OUTPUT` waits for the file. Muse can look idle while it renders. No file after a few minutes and Muse idle: read the chat, it may be waiting for an answer. If Muse reports a slot it cannot attach, stop and ask the user which input to give up.

## 6. Check the result

`job.py JOB.json result` checks the saved file against the job. Then judge it **in motion**, not from stills: for each shot, compare frames about 4 apart from first to last beside the blockout. How much larger does the face get, does the camera settle, who is still in frame, where do the eyes go? Name what each shot tells the audience; a shot that tells nothing is a fault, however good it looks. Then watch with sound: faces, cuts, camera, exact words, mouth movement, leaked blockout shapes, silence where it was asked. Add to `receipt.txt` the usage before and after, generations made, which slots Muse says it attached, and the differences. Propose a dated finding for `muse.md` only for something seen in the result. It goes into the plugin's source repository, never into an installed copy.

Tell the user honestly what differs. Do not regenerate a video.

After changing `job.py`, run `python3 "$J/test_job.py"`.
