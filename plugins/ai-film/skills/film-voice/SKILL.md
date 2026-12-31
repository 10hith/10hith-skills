---
name: film-voice
description: Make a film's voices before its pictures - choose a voice for each character, turn a recorded narration or line into that voice with a voice changer (Applio, free and on this computer, or ElevenLabs), keep every take, and join them into one narration with exact scene and line timings and subtitles that the shot plan and previz are built on. Use whenever the user wants narration, a voiceover, a voice changed, a voice chosen for a character, lines recorded or spoken, or a film timed from its audio, mentions Applio or ElevenLabs, or wants the voices in a finished clip replaced, even if they only say "do the audio".
---

# Film voice

The voice comes before the pictures. Once the script and characters are agreed, the recording decides how long every scene is, and the shots, previz and clips are cut to it.

`script and characters` → **`voices and timing`** → `shots and previz` → `clips` → `edit`

The usual way: somebody reads the script aloud, and the voice changer gives that performance to the character's voice. Pace, pauses and feeling come from the reading, so ask for a good reading rather than a clean voice.

Run commands from the project's main folder. Needs Python 3 and ffmpeg.

```sh
V="<this skill's folder>/scripts/voice.py"; F=films/NAME/audio/voice.json
python3 "$V" applio [WORDS] [--low HZ] [--high HZ]            # Applio's voices, lowest first
python3 "$V" audition RECORDING --voice N --voice N --out DIR  # one reading in several of them
python3 "$V" check $F                    # faults, and which lines have a take
python3 "$V" pauses RECORDING            # where phrases start and end
python3 "$V" change $F RECORDING --who NAME --out FILE.wav     # the reading in NAME's voice
python3 "$V" change $F RECORDING --line ID                     # the same, as a take of one line
python3 "$V" add $F RECORDING --line ID --from 0 --to 4.2      # use a sound as it is
python3 "$V" build $F                    # narration, timing, subtitles
# ElevenLabs only:
python3 "$V" account                     # plan and credits left; free
python3 "$V" voices [WORDS] [--library]  # the account's voices, or the public library; free
python3 "$V" models                      # what changes voices, what speaks; free
python3 "$V" speak $F [--line ID]        # no recording: a model reads the text. COSTS CREDITS
```

## Which voice changer

**Use Applio unless the user asks for ElevenLabs.** Each speaker in the cast has one or the other, and a film may mix them.

| | Applio (`applio`) | ElevenLabs (`voice_id`) |
|---|---|---|
| Cost | Free, no limit | About 1,000 credits a minute |
| Where | On this computer; nothing is sent | The recording goes to ElevenLabs |
| Voices | About 600, by number | The account's, and a large library |
| Rights | Not settled, see below | Paid plans have a commercial licence |

**Say this once per film, before Applio's voices go into a film that is published or earns money:** the engine is MIT, but its base model learned from many collections, some of them licensed for non-commercial use only, and its makers do not promise that the rights are cleared. `applio` lists only voices whose own recordings allow commercial use with credit; `--all` shows the rest. The user decides, and credits the source of the voices used. ElevenLabs on a paid plan is the settled way.

Applio is an app the user installs from applio.org and opens once. If its base model is missing, `applio --download` fetches it, after the user's yes. `APPLIO_APP` and `APPLIO_DATA` point to an install in another place.

## ElevenLabs: credits and the key

- **`change` with an ElevenLabs voice, and `speak` send nothing without `--spend N`.** Run them without it first, show the user the cost, and wait for a yes. `N` is what they agreed to, never more. One yes covers that one command.
- Never try again by yourself after a failure or a take you do not like. After a lost connection the credits may be gone: have the user look at the History page of ElevenLabs.
- The key is read from `ELEVENLABS_API_KEY`, else from Keychain (`elevenlabs-api-key`). Never print it, ask for it in chat, or write it into a file. If it is missing, the script says how the user can store it.

A recording is somebody's voice, with either tool. Use only what the user gave for this film, and never imitate a real person's voice without their consent.

## Steps

### 1. Voices
Copy [examples/voice.json](examples/voice.json) to `films/NAME/audio/voice.json`. Give each speaker in the cast a voice. Two people who talk to each other need clearly different voices. **The user chooses the voices.** Propose two or three and say you have not heard them.

With Applio, let the user hear them: list some in the right range (`--low 180` is mostly women, `--high 140` mostly men; the list does not state it), then `audition` 10 to 15 s of the real reader in three or four. It finds how far the pitch must move and prints the `applio` entry for the cast. **A pitch fits one reader and one voice:** another reader, another `audition`. Keep it the same for the whole film, or the character's voice wanders.

**The recording decides the quality.** A quiet room, a hand's length from the microphone, normal loudness, no noise removal. The reader acts the line in their own voice, without imitating a high or low one.

### 2. Lines
One entry for each sentence or phrase, in film order, with the exact words of the agreed script. `scene` is the scene's id in the shot plan. Keep a line under about 80 characters, so that it also fits as a subtitle. Then `check`.

| Field | Meaning |
|---|---|
| `fps` | As in the plan: `[24, 1]` |
| `lead`, `gap`, `tail` | Silence before, between and after the lines, in seconds |
| line `after` | Another silence after this line. Give a reaction its time here |
| line `take` | The take the user chose. Without it, the newest that fits the text is used |
| line `say` | Only for `speak`: other spelling, or directions such as `[softly]` |
| cast `applio` | `voice`, its number, and `pitch`, in whole semitones |
| cast `change` | Only with `voice_id`: `model`, `settings` (`stability`, `similarity_boost`, `style`, `use_speaker_boost`), `remove_background_noise`; with v2 also `accent_strength`, `melody_strength`, `cadence_strength` |
| cast `settings` | Only for `speak` |

The sliders on the website are `settings` from 0 to 1: Stability in the middle is `0.5`. "Voice Changer v1 Multilingual" there is `eleven_multilingual_sts_v2`, an older model that ElevenLabs has marked as deprecated; without `model`, `eleven_voice_changer_v2` is used.

### 3. Takes
One reading of the whole narration sounds more even than many short ones:

1. `change` a short piece first (`--from 0 --to 10`) and let the user hear it. Voice, pitch and settings are decided here.
2. `change` the whole reading with `--who` and `--out`, at most 5 minutes at a time, cut in a pause.
3. `pauses` on the result, then `add` each line with `--from` and `--to` in the middle of the silences. Listen or transcribe (`whisper-cli`, if installed) to be sure which phrase is which line; a phrase count that equals the line count proves nothing.

For separate recordings, `change --line ID` does both at once. Takes get a new number and are never overwritten. A take stops counting when its text or voice changes.

### 4. Timing
`build` trims the silence around each take, joins them and writes a new folder `audio/build/rNNN/`:

| File | For |
|---|---|
| `narration.wav` | The edit. Exactly as long as `frames` |
| `timing.json` | The plan: scenes and lines with their frames |
| `narration.srt` | Subtitles |

Deal with its warnings, and give the user the WAV's full path to hear. **Wait for their yes: everything after this is cut to it.**

### 5. Handing over
- **[cinematic-director](../cinematic-director/SKILL.md):** the shots of a scene add up to that scene's `frames` in `timing.json`. In the plan, a line's event has `frame` = its `start_frame` minus the first film frame of the shot, `end_frame` likewise, and its words in `dialogue`. Narration is heard off screen: leave its speaker out of the shot's `cast`. Cut in the pauses, or on the word that changes something.
- **[issue-muse-job](../issue-muse-job/SKILL.md):** Muse Video 2 took no audio. The narration never goes to it; it sets the length of the shots, and is laid under the clips in the edit.
- **[film-editor](../film-editor/SKILL.md):** the WAV and SRT of the agreed build, by revision.

If a line changes later, `build` again and compare the scenes' frames with the plan before touching any shot. A scene that is now longer than its clip is the user's decision: another take, another silence, or another clip.

## The voices of a finished clip
When a video model made people speak, `change CLIP.mp4 --who NAME --from S --to S --out FILE.wav` gives one speaker's stretch the chosen voice. The words keep their pace, so the lips should still fit; this is not tried yet, so look. Do one speaker at a time, never a stretch where two talk at once. Whatever else is heard there, music or a door, is changed too. Lay the result at the same `--from` in the edit and mute the clip there.

## Known limits
- Applio has no Kannada voices. A voice from another language keeps the words of the reading but may colour the accent: have a native speaker listen. Going from a man to a woman asks more of it than from a woman to a woman.
- Applio changes 5 minutes in about 1 minute on an M5 Mac. "MPS inference failed" in its output is harmless: it goes on with the processor.
- The free plan of ElevenLabs has no commercial licence, and it refuses Voice Library voices through the API on it, although they work on the website. `account` and the dry run say so. Changing the plan is the user's decision.
- Word times come only from `speak`. After `change` and `add` a line has a start and an end, no more.
- `build` does not make the lines equally loud. It warns when one stands out by more than 4 dB.
- Say who has listened. Numbers do not show a wrong word, a strange accent or a dull reading.
