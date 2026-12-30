# Library commands, one example for each

Every line below is run by `scripts/walkthrough.py`, in an empty temporary folder and with made-up data, as part of the tests. The lines under a command are parts of its real output. To see all of it: `python3 scripts/walkthrough.py`.

`cine` stands for `python3 "$SKILL/scripts/cine.py"`, run from the project's main folder, and `$SKILL` for the skill's folder. **Without `--write` nothing is written.** `--by NAME` says who did it.

## Start
A sandbox library accepts made-up data and says so. A real one refuses it. Undo: remove the folder.
```console
$ cine init cinematic-library --sandbox
new library, SANDBOX for test data
$ cine show
patterns: 2 active
```

## 1. Preview what an analysis would add
For a video file, `cine probe CLIP.mp4 -o FOLDER` first makes the picture sheets. Then write the study as a file.
```console
$ cine ingest $SKILL/examples/library/clip-part-1.json
create study made-up-clip: 1 observations
create candidate empty-place
missing ability dust-in-light: Dust drifting in a beam of light
Dry run, nothing written.
NEW empty-place (new pattern)
NEW dust-in-light (missing ability, drawing)
```

## 2. Apply, repeat, resume
Undo: `cine status empty-place obsolete`. A study stays, as evidence.
```console
$ cine ingest $SKILL/examples/library/clip-part-1.json --write
Written.
$ cine ingest $SKILL/examples/library/clip-part-1.json --write
Nothing new.
$ cine show made-up-clip
still open: [[20, 40]]
$ cine ingest $SKILL/examples/library/clip-part-2.json --write
update: observation + acting [19, 24]
$ cine show made-up-clip
still open: [[30, 40]]
```

## 3. Search for a beat, and pin the choice to a shot
`find` alone lists the triggers. With `--plan` and `--beat`, the cast, length and camera come from the plan. Candidates need `--explore`. `export` writes the exact revision into `shots/manifest.json`.
```console
$ cine find
clue, discovery, guilt
$ cine find absence
No pattern fits. Stage it freshly, and mark the idea as unverified.
$ cine find absence --explore
empty-place@1 (observed, candidate)
$ cp $SKILL/examples/repair/plan.json plan.json
$ cine find --plan plan.json --beat b1 --model muse
cue-then-face@1 (authored)
fits: discovery, invisible cause
must keep: The cue is completely gone before the reaction that matters.
$ cine export plan.json --shot repair_04 --generator muse
shots/repair_04/r001
```

## 4. Look at a card
Add `@N` for an old revision.
```console
$ cine show cue-then-face
status today: active, newest revision @1
evidence: none (authored)
outcomes: 0 attempts used it
```

## 5. Record a try, judge it, correct the judgement
From an exported shot folder the record fills itself in. An own file works too, see `examples/library/spec-fixture.json`. Undo: a correction, which is the next `revision` of the same review.
```console
$ cine attempt shots/repair_04/r001 --id try-1 --execution rendered --output clips/try-1.mp4 --write
attempt try-1: rendered
$ cine review $SKILL/examples/library/review-1.json --write
review review-1@1 of try-1: mixed
$ cine check plan.json --generator muse
[model muse] camera_fidelity fail in try-1: The camera drifts to the left
[compositing, not the pattern] graphics_alignment fail in try-1: The ring misses the connector at frame 24 Next: Track the connector
$ cine check plan.json --generator generic
[compositing, not the pattern]
$ cine review $SKILL/examples/library/review-1-corrected.json --write
review review-1@2 of try-1: mixed, replaces @1 in the totals
$ cine find discovery --model muse
record: 1 worked, 0 mixed, 0 failed of 1 judged; does not move its rank
lesson: [compositing, not the pattern]
$ cine show try-1
review review-1@1 by synthetic: mixed
review review-1@2 by synthetic: mixed
```

## 6. Compare results
Choose with a card name, `--model` and `--project`.
```console
$ cine attempt shots/repair_04/r001 --id try-2 --execution failed --write
attempt try-2: failed
$ cine outcomes cue-then-face
2 attempts used it, 1 reviews. Judged for the pattern itself: 1 (1 worked, 0 mixed, 0 failed)
Not counted: 1 failed
cue-then-face@1 | muse | repair: worked: try-1
```

## 7. Change, split and merge cards
A change of established guidance needs the owner's words in `--approved`. Without them it is kept as a proposal. Undo: `cine restore CARD@N`.
```console
$ cine change $SKILL/examples/library/add-variation.json
Let the cause itself twitch once
cue-then-face is pinned in 2 attempts: try-1, try-2
Dry run, nothing written.
$ cine change $SKILL/examples/library/add-variation.json --write
Kept as proposal edit-cue-then-face-1; the cards are unchanged.
$ cine change edit-cue-then-face-1 --write --approved "Yes, add it"
Written.
$ cine show cue-then-face
newest revision @2
$ cine compare cue-then-face proximity-pressure
A hint only: read both cards.
$ cine change $SKILL/examples/library/split.json --write --approved "Yes, split it"
create drawn-cue@1
It was split into drawn-cue, world-cue. Choose by: Can the cause move
$ cine change $SKILL/examples/library/merge.json --write --approved "Yes, merge them"
world-cue@1 becomes another name of drawn-cue
```

## 8. Withdraw a card and bring it back
Undo either step with the other one.
```console
$ cine restore cue-then-face@2 --why "The split was only an example" --write --approved "Yes"
with the content and status of @2 (active)
$ cine status cue-then-face obsolete --why "Too close to drawn-cue" --replaced-by drawn-cue --write --approved "Yes"
cue-then-face@4 > @5: active > obsolete
Current card: cue-then-face > drawn-cue@2
$ cine find discovery
drawn-cue@2 (authored)
$ cine status drawn-cue obsolete --why "Example without a successor" --write --approved "Yes"
drawn-cue is obsolete: Example without a successor. It has no replacement.
cue-then-face led to drawn-cue and now has no replacement
$ cine find discovery
No pattern fits.
```

## 9. Open an old shot, and plan it again
The old revision never changes. `replan` compares first. With `--write` it changes the plan, and `export` makes the next shot revision. Undo: put the old name, such as `cue-then-face@1`, back into the plan.
```console
$ cine show shots/repair_04/r001
cue-then-face@1: A drawn cue leads the eye to a cause
today: cue-then-face is obsolete
$ cine status cue-then-face active --why "Wanted again" --write --approved "Yes"
obsolete > active
$ cine replan plan.json --shot repair_04
b1: cue-then-face@1 > cue-then-face@6
$ cine replan plan.json --shot repair_04 --write
Plan changed. The old shot revision stays.
$ cine export plan.json --shot repair_04 --generator muse
shots/repair_04/r002
$ cine show shots/repair_04/r001
cue-then-face@1: A drawn cue leads the eye to a cause
```

## 10. Upkeep
`audit` only looks. `index` also gives edits made by hand a revision. `restore ZIP` first keeps the present state as another backup, and leaves later attempts, reviews and history alone.
```console
$ cine audit
0 error
Nothing was changed. No audit is scheduled.
$ cine index
index written: 5 patterns
$ cine migrate
Nothing to migrate.
$ cine backup --to safe
.zip
$ cine status proximity-pressure obsolete --why "Example" --write --approved "Yes"
active > obsolete
$ cine restore safe/*.zip --why "Go back" --write --approved "Yes"
proximity-pressure@2 > @3 with the content of @1
$ cine find awkwardness
proximity-pressure@3 (observed)
```

## 11. New things: ask the owner, record the answer
`waiting` lists what was found and is not in use yet: new patterns, new variations, missing abilities. `decide` records the answer; a no is kept, so that it is not asked again. `built` is for later, when the work is done and tested. `cine abilities FILE` adds one without a video. Undo: `decide` again for an ability, `cine status` for a card.
```console
$ cine waiting made-up-clip
NEW empty-place (new pattern)
seen: made-up-clip 4-12 s
would go into: library, patterns/empty-place.json
NEW dust-in-light (missing ability, drawing)
would go into: skill, cpp/timeline.hpp, cpp/overlay.cpp, motion/drifting-specks.md
$ cine decide --yes empty-place --no dust-in-light --write --approved "Use the pattern, skip the dust"
candidate > active
dust-in-light: declined
$ cine waiting made-up-clip
Nothing waits for the owner.
$ cine find absence
empty-place@
$ cine decide --yes dust-in-light --write --approved "Build it after all"
Next: build it in cpp/timeline.hpp
$ cine built dust-in-light cpp/timeline.hpp cpp/overlay.cpp --write
dust-in-light: built in cpp/timeline.hpp, cpp/overlay.cpp
$ cine abilities
can draw: proxy
dust-in-light (drawing, medium)
```

## 12. Browse, label, and look after the words
The rules are in [../CATALOG.md](../CATALOG.md). `catalog` alone shows everything by label. With words it finds records of every kind that have all of them; for a study it also shows the moments. Undo a label with another `label`, a word with `--drop`.
```console
$ cine catalog
absence: empty-place, made-up-clip (study)
thin, no active pattern:
not fully catalogued
$ cine catalog anxiety house
study made-up-clip: Made-up example, not a real video
found by: worry (for anxiety), indoors (for house)
$ cine catalog blocking --kind studies
4-12 s blocking: A chair stands empty
$ cine label proximity-pressure technique=staging,acting
now: feeling: awkwardness, intimidation; moment: intrusion, threat; technique: blocking, acting; cast: 2
Dry run, nothing written.
$ cine label proximity-pressure technique=staging,acting --write --approved "Yes"
Written.
$ cine words feeling boredom --also tedium --write
new word, waits for the owner: feeling boredom (also tedium)
$ cine decide --yes word:boredom --write --approved "Yes"
word boredom: in the list
$ cine words
boredom (also tedium)
```
