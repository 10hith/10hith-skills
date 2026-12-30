# Naming and labelling

Read this when saving a study, a pattern or a missing ability, and when browsing the library. How things are added, merged and withdrawn: [KNOWLEDGE-MANAGEMENT.md](KNOWLEDGE-MANAGEMENT.md).

A label answers one question: **under which word would somebody look for this a year from now?**

## Where things go
| Thing | Place |
|---|---|
| What was seen in one video | `studies/` in the library |
| A reusable way to stage a moment | `patterns/` in the library |
| Something this skill cannot do | `abilities/` in the library |
| One try with a video model, and what we think of it | `attempts/`, `reviews/` in the library. Found by film, model and pattern: `cine.py outcomes` |
| The agreed words | `words.json` in the library |
| Plan, shots, blockouts, prompts of a film | `films/NAME/direction/` |
| Picture sheets of a video, files waiting to be ingested | A work folder, never the library |

## Names
A name never changes and is never used again, so take care once.

| For | Rule | Good | Bad |
|---|---|---|---|
| Study | Title, then the part. Small words with `-`; shot numbers as they are. The video's code or file stays inside the study | `king-cobra-ants-S07-S10` | `XIFjLxsyXWU`, `video2` |
| Pattern | What it **does**, two to five words. No character, film or feeling | `effect-before-source` | `scary-snake`, `dread-2` |
| Missing ability | The technique, as a maker would call it | `motion-trails` | `improve-graphics` |
| Attempt | Shot and number | `s07-try-2` | `final-new` |

Every study also has a readable `source.title`. An older name that breaks a rule stays: other records point to it.

## Labels
| Group | Question | Pattern | Study | Missing ability |
|---|---|---|---|---|
| `feeling` | What does the character or the audience feel? | in `triggers` | `labels` | if it matters |
| `moment` | What happens, or what does the audience learn? | in `triggers` | `labels` | if it matters |
| `technique` | Which part of film-making does the work? | `labels` | read from its topics | `labels` |
| `setting` | Where does it take place? | only if it needs that place | `labels` | no |
| `cast` | How many characters? | `cast_min` | `labels`: the most in one picture. A crowd that acts as one counts as one | no |

```json
"labels": {"feeling": ["dread"], "moment": ["reveal"], "setting": ["forest"], "cast": 2}
```

- Usually one to three words in a group. A label for everything finds nothing.
- Label what the record is **about**, not everything in it.
- Label only what was seen. An empty list means "looked, nothing fits"; a missing group means "not done yet".
- `setting` is where it was seen. If a pattern **only works** there, that is a limit: `limits.setting`.

## The word list
`cine.py words` shows it. Each main word has similar words: whoever searches for "fear" finds "dread". `find` and `catalog` both use it, and saving turns a similar word into the main one.

1. Look for the word first. Is it there under another name? Use that.
2. Nearly the same, and a director would stage it the same way: a similar word. It needs the user's yes: `cine.py words GROUP WORD --also ... --approved`.
3. Something else: a new word. Use it in the labels, and say what is similar in the ingest file: `"words": {"feeling": {"boredom": ["tedium"]}}`. It waits under NEW with everything else and is not used by `find` before a yes. After a no it is taken off again.

A word belongs to one group only and has one meaning. Taking one out: `words GROUP WORD --drop`.

## Finding things
| Question | Command |
|---|---|
| Which pattern for this beat? | `cine.py find`: only patterns in use, ranked, with the limits of the beat |
| What is there about lighting on a ship? | `cine.py catalog light ship`: patterns, studies with their moments, and missing abilities that have **all** the words |
| Only studies, or only with two characters? | `--kind studies`, `--cast 2` |
| What is there at all, and where is it thin? | `cine.py catalog` |

"In the text" means that the word stands in the record but is not a label. If that was a good find, propose the label. Words are matched, not meanings: what is neither a label, a similar word nor in the text is not found.

Thin places are a hint about which film to study next, not a list to be filled.

## Checks
- `ingest` warns of missing labels, unknown words and poor names. It still saves: a study with a gap is better than none. Close the gaps before showing the user what is new.
- `cine.py audit` lists everything that is not fully catalogued.
- `cine.py label` sets the groups that are given and leaves the others. It takes one id, or a file with many. Changing a pattern in use needs the user's yes.
