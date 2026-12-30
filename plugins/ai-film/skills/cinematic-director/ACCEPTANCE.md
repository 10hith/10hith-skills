# Acceptance results, 2026-12-26

From the brief `cinematic-skill-brief.zip`. Repeat with `python3 scripts/test_cine.py` (61 tests, about 17 s).

| Check | Result | Evidence |
|---|---|---|
| Route selection | Pass, by reading | Four routes in `SKILL.md`, each naming its own files; no study is named there (`test_links_and_routes`). Not measured with separate trial conversations |
| Sparse reference | Pass | Study `XIFjLxsyXWU`: approximate times, no shots, camera `unverified`. Firmer claims are refused (`test_sparse_and_blind_sources`) |
| YouTube fallback | Pass | With `captions`, only narrative cues are accepted. Later the same day one live link was studied: study `keyframe-like-a-pro-full` |
| Local video | Pass | `probe` on this workspace's own clip S07-S10: 17.000 s, 408 frames, cuts at 3.0, 8.5 and 11.5 s; sheets looked at. Variable frame rate recognised (`test_probe`) |
| Ingestion twice | Pass | Second run: "Nothing new", files identical (`test_ingest_twice_and_conflicts`, M02) |
| New story | Pass | `examples/repair/plan.json`, from `story.md`; the version without graphics is `plan-no-graphics.json` |
| Timeline | Pass | 96 frames, 24 fps, five nodes, eight tracks (`test_supplied_example`) |
| Negative tests | Pass | Unknown target, duplicate id, key at 96, unsupported curve: each names its field (`test_each_fault_names_its_field`) |
| Graphics | Pass | Trace complete at 24, ring gone at 35, label only in review; also measured in the pictures (`test_export_render_review`) |
| Scrubbing | Pass | Playing, jumping and the Python evaluator agree at 0, 24, 35, 48, 60, 72, 95 and every other key |
| Prompt fidelity | Pass | Locked framing, order of events, no graphic words (`test_prompt`) |
| Continuity | Pass | `repair_05` keeps the hidden plug, gaze and side; a break is reported (`test_continuity`) |
| Editor integration | Pass for locked cameras | Rendered through the Previz Dashboard's own command in a temporary copy. Moving cameras go through the skill `previz-blockout` by hand |

## Library management, from the second specification of the same day

All in `scripts/test_library.py`, on made-up data in temporary folders. The number is in the name of each test.

| Check | Result | What was tried |
|---|---|---|
| M01 | Pass | Old cards, one with an extra field, one disabled, one with an unknown status; migrated twice |
| M02 | Pass | Four forms of one YouTube link; a renamed file; a changed file; overlapping pieces and resuming |
| M03 | Pass | Previews, then playback: the old doubt stays, the shot is corrected, a worse look cannot overwrite it |
| M04 | Pass | Variation, counter-evidence, a near copy under a new name |
| M05 | Pass | Cast, length, camera, graphics, setting, editor, limit; the reason in the manifest |
| M06 | Pass | Two tries, one sent twice, one filled in later |
| M07 | Pass | A corrected review; reviewers who disagree; the owner decides |
| M08 | Pass | Failed, cancelled, unreviewed and unattributed tries blame no card |
| M09 | Pass | The example of the specification, `examples/library/spec-fixture.json` |
| M10 | Pass | A lesson for one model; three failures move a card for that model only |
| M11 | Pass | Withdrawn with a successor, with an old index and with none |
| M12 | Pass | Withdrawn without one; a new import and a good review do not revive it |
| M13 | Pass | Missing, own, circular, unsuitable and dead-end replacements |
| M14 | Pass | Old shot folder byte for byte the same after planning again |
| M15 | Pass | Reactivated; both events kept |
| M16 | Pass | Dry run, stale writer, eight writers at once, a full disk before and after the commit point |
| M17 | Pass | Index deleted twice; an edit by hand |
| M18 | Pass | Backup restored over later work, over a damaged file and from the old layout |
| M19 | Pass | Ten kinds of seeded damage; nothing changed; test data and signed links refused |
| M20 | Pass | Every command in `references/library-commands.md`, output compared |

## Self-improvement, asked for later the same day

| Check | Result | What was tried |
|---|---|---|
| A review cannot skip the step | Pass | `ingest --write` without `abilities` is refused |
| Nothing new is used before a yes | Pass | New patterns and variations are not offered; an ability cannot be marked built |
| The answer is recorded | Pass | Yes, no and no mention in one reply; a no is not asked again; a video cannot approve itself |
| Only what was seen | Pass | A moment outside the reviewed range is refused |
| Backup | Pass | Restoring brings lost entries back and keeps later answers |

Seven faults put into this part on purpose were each found. The whole round was then done once on a real video, see the last section. That the agent really shows the table and waits is an instruction; the script can only refuse to use what has no answer.

## Naming and labelling, asked for later the same day

| Check | Result | What was tried |
|---|---|---|
| Similar words | Pass | "fear" finds a card for dread; an unknown word finds nothing; one word cannot have two meanings |
| Saving | Pass | Similar words become the main word; missing labels, unknown words and poor names are named; an empty group is an answer |
| New words | Pass | Not used by `find` before a yes; after a no taken off the records and not asked again |
| Changing labels | Pass | A card in use and a word in use need the owner's words |
| Browsing | Pass | All kinds together, all words required, moments of a study shown, withdrawn cards not on the shelf |

Eight faults put into this part on purpose were each found. Limit: a word that is neither a label, a similar word nor in the text is not found.

## Learned from the first real video, same day

Five additions from the study `keyframe-like-a-pro-full`, after the owner's "Go with your recommendation".

| Addition | Result | What was tried |
|---|---|---|
| Curves `back` and `overshoot` | Pass | They go a tenth beyond; C++ and Python agree, now also between the keys; refused for `opacity` and `trim_end` |
| Node `burst` | Pass | Rendered and looked at on still frames: there on the frame of contact, only upwards for a landing, gone in time; refused in conditioning |
| Pages on poses, curves and impact marks | Pass for the keys | Every key offered for copying passes the check; a page of advice is not accepted as a technique |
| Planning pose by pose | Written, not measured | Not yet used on a film. No script checks that the held version was looked at |

Nine faults put into this part on purpose were each found, one of them only after the test was mended.

## Which way a body faces, 27 December 2026

After the Panipat film, where fleeing elephants came out facing the guns, and the owner's "I want to update the prompt that goes to the video model".

| Addition | Result | What was tried |
|---|---|---|
| `front_back` in the registry, `facing` in a shot | Pass | Missing facing, an unknown body and a frame outside the shot are refused (`test_facing`) |
| Section WHICH WAY THEY FACE in the prompt | Pass for the text | Exported for two shots of a copy of the Panipat plan and read; plans without two colours give the same prompt as before |

Not done: no generation was made with the new text, so its effect on a video model is not known.

The tests were tried themselves: nine faults put into the code on purpose were each found.

Limits: a recommendation compares words, not meaning. `--approved` records the owner's words but cannot prove them. The lock works for one computer, not for a shared network folder. No audit or backup runs by itself. No real generation has been recorded yet, so all numbers above come from made-up results.

Not done: no generation was sent to a video model, so alignment of graphics on a generated shot is untried. The rendered shots were checked on still frames, not watched in motion.
