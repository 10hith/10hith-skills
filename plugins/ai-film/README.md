# AI Film

Four skills that take a short film from story to finished cut with an AI video model.

| Skill | What it does |
| --- | --- |
| `cinematic-director` | Studies films, turns a story into beats and a checked shot plan, and writes blockouts and prompts. |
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
| Films with graphics, voice or captions | Node.js, HyperFrames and its skills |
| Measuring camera drift | numpy |

## The library

What `cinematic-director` learns is kept in a folder `cinematic-library` in your project, not in the plugin, so updates never touch it. To share one library between projects, set `CINEMATIC_LIBRARY` to its folder. The skill can make an empty one with `cine.py init`.

Example request: "Use cinematic-director to break this story into shots and write the video prompts."
