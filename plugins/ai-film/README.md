# AI Film

Five skills that take a short film from story to finished cut with an AI video model.

| Skill | What it does |
| --- | --- |
| `cinematic-director` | Studies films, turns a story into beats and a checked shot plan, and writes blockouts and prompts. |
| `film-voice` | Turns recorded lines into each character's voice, with Applio (free, on your Mac) or ElevenLabs, and times the scenes from them. |
| `issue-muse-job` | Checks and packages one Muse picture or video job, and sends it only after an explicit yes. |
| `film-review` | Reviews clips against the plan, with frame numbers. |
| `film-editor` | Keeps the storyboard, cut list, clip versions and subtitles, and joins the film. |

Install using the [marketplace instructions](../../README.md#install).

## Needs

Python 3 and ffmpeg for everything. The rest is only for some jobs:

| For | Needs |
| --- | --- |
| Drawing blockouts | clang++ and the Previz Dashboard, a separate local tool that is not included. Set `PREVIZ_DASHBOARD` to its folder; the default is `~/misc/previz-dashboard`. |
| Sending to Muse | macOS, the Muse app and `agent-desktop` |
| Changing voices | The [Applio](https://applio.org) app, opened once. Its base voice model is partly trained on non-commercial recordings: read the skill before publishing |
| Changing or making voices with ElevenLabs instead | An account and API key, kept in `ELEVENLABS_API_KEY` or in Keychain as `elevenlabs-api-key` |
| Films with graphics, voice or captions | Node.js, HyperFrames and its skills |
| Measuring camera drift | numpy |

## The library

What `cinematic-director` learns is kept in a folder `cinematic-library` in your project, not in the plugin, so updates never touch it. To share one library between projects, set `CINEMATIC_LIBRARY` to its folder. The skill can make an empty one with `cine.py init`.

Example request: "Use cinematic-director to break this story into shots and write the video prompts."

## Hybrid 3D Realism

Ask cinematic-director to “Create this scene using Hybrid 3D Realism.” The style keeps stylised human actors in a photographic world. Place and language come from the story. Bengaluru with Kannada is an optional preset.

Keep approved, versioned art in a personal library (`AI_FILM_ASSETS`). Keep the take, exact input versions, acting data, reviews and approvals with the film. ExpressionKit's `ekit` validates authored controls locally. Set `EKIT` to its executable when needed. Use the [clip review workflow](skills/cinematic-director/references/clip-review.md) with a Previz Dashboard that supports `previz generated`. The plugin does not ship the dashboard, media or a library of people.

An ending approval allows local preparation of a continuation. Every paid job needs its own explicit go-ahead. A blocking defect produces a correction draft only.
