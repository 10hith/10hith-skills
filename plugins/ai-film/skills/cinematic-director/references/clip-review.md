# Review generated shots

Work in the film folder. Point `director` at the active cinematic-director skill, and `desk` at Previz Dashboard. Use a trusted copy of each. Keep the plan and the shot manifest under the same direction folder. Keep source clips, silent guide movies, performance captures and reports in the film. The Mac asset library is for explicitly approved reusable artwork only.

## Bring back a result

Use a unique file for each take. Complete the generator's own result check first. Record the attempt against the exact export. For Muse, verify the bound inputs and output with issue-muse-job. Replace `S01`, `r001` and the filenames below with the actual values.

```sh
m="$PWD/direction/shots/manifest.json"
review="$director/scripts/continuity.py"
python3 -B "$review" attach "$m" S01 out/S01-v1.mp4 --attempt room-S01-v1
python3 -B "$review" view "$m"
"$desk/previz" generated add "$m" --name room --script "$review"
"$desk/previz" generated open room --queue-only
```

A bound guide loads automatically. Otherwise add `--guide direction/shots/S01/r001/conditioning.mp4` only for a matching silent guide. No C++ project is needed. The frame rate and frame count must match the export. For a full extension the result includes the source length. For an addition it contains just the new frames. The guide covers the new frames.

The desk remembers the director script. After replacing the plugin, use `"$desk/previz" generated script "$review"`. If the desk lacks `generated`, use the matching dashboard update before registration. The read-only `view` command still works. Never substitute an automatic C++ edit or treat a comment as approval.

## Inspect and decide

1. Play the shot with sound. Step the frames surrounding each cut. For a full extension inspect both sides of the internal join and compare the returned prefix with the selected source. Flag any drift, skipped or repeated action. For an addition compare the previous ending with the first new frame.
2. Record the observed ending at the last frame. Name each actor in shared fields. Include prop contents and hand, movement direction and speed, and speech in progress. Leave unseen details unknown. Keep the plan intact when the result differs.
3. Use **Flag an issue** for defects. Include frame evidence, the intended local change and what to preserve. A blocking flag drafts a correction and disqualifies this take. A minor flag records evidence. A retake needs a user request, a fresh attempt linked by `retry_of` and a separate spending decision.
4. Only the owner approves. Approval permits reuse of the observed ending. It prepares the immediately following shot if its `hybrid.previous` names this shot. When preparation is blocked, fix the missing inputs and run `cine.py export PLAN --shot NEXT --generator GENERATOR` again. Approval never sends a job, authorizes spending, selects an edit or approves an asset.

## Records and recovery

Each exported revision keeps `continuity.json` with chronological attachments, observations, flags, draft corrections and decisions. Each decision binds the shot, revision, clip SHA-256, zero-based frame and observation revision. A newer observation clears approval. A replacement file requires a new attachment and review. Re-export dependent shots when an earlier approval changes. Keep old files for historical review.

The desk calls `view MANIFEST` and `decide MANIFEST` with JSON on standard input for decisions. An observation supplies the current shot, revision, sha256, observation_revision, frame, action `observe` and observed text fields. The owner action `approve` uses that same identity with the refreshed revision. Action `flag` requires an issue and boolean blocking, with optional preserve text. Reload after any change or stale decision. The server and CLI share the same validation.

For actual production, record the attempt and review through `cine.py` under the project's library policy. Store model version, settings, known cost, negative prompt, timing, pinned input references, performance and media provenance in the local attempt settings or linked handoff. Keep unknowns explicit. Use a new linked attempt for every authorized correction. Retain superseded records. Propose reusable findings to the owner separately.
