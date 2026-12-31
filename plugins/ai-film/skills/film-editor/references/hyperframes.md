# The whole film in HyperFrames

For a film that mixes clips with motion graphics, voiceover, music or captions (user decision, 2026-12-27). A film that is only clips in a row can still be joined with ffmpeg.

| Tool | Its job |
|---|---|
| Previz Dashboard (`previz-blockout`) | Plan one animated shot |
| Video model (`cinematic-director`) | Turn the approved blockout into a clip |
| HyperFrames | Put clips, graphics, voice and captions on one timeline; preview; export |

If the project has a finished edit (`films/*/*-edit/`), look at it first.

## Where the knowledge is
HyperFrames' own skills are installed for this user in `~/.claude/skills/`: `hyperframes` (how a page must be written; read its Contract before writing one), `hyperframes-cli` (commands), `hyperframes-registry` (ready-made effects), `media-use` (voice, music, sound). They win on how HyperFrames works. This file and the project's `CLAUDE.md` win on approvals, spending, privacy and folders.

## Commands
From the project's main folder. `edit.sh` uses the copy of HyperFrames already on this Mac and turns its usage reports off.

```sh
E="<film-editor skill's folder>/scripts/edit.sh"
"$E" new films/NAME/SHORT-edit portrait        # an empty edit
"$E" clip films/NAME/out/CLIP_v1.mp4 films/NAME/SHORT-edit part-1
"$E" open films/NAME/SHORT-edit                # prints the Studio address; give the user that one, with its #project/ part
"$E" check films/NAME/SHORT-edit
"$E" look films/NAME/SHORT-edit 1.5,20,59.9 OUTFOLDER
"$E" stop films/NAME/SHORT-edit
"$E" render films/NAME/SHORT-edit films/NAME/out/NAME_FILM_v2.mp4   # after the user's yes
```

The folder's name is the title in the editor, so do not call it just `edit`. After a restart of the Mac the address is dead: `open` again.

## Steps
1. **Voice first.** The approved script and its recording set the length of every piece: use the agreed `audio/build/rNNN/` from [film-voice](../../film-voice/SKILL.md). Without them, lengths are a guess; say so.
2. **Lay out the pieces** in `index.html`: one `<video>` for each clip, one file in `compositions/` for each graphic. Put `data-fps` of the clips on the root (24 for Muse clips; HyperFrames assumes 30). Starts and lengths are whole frames written in seconds: at 24 fps, multiples of 1/24.
3. **Blockouts as stand-ins.** Where a clip is not made yet, export the blockout and put it there with `clip`. The user can judge the whole film before anything is generated. This also tells how long each clip has to be.
4. **Graphics.** Only where something is explained better than a shot can. Take colours and meaning from the film (in Panipat red dots are Lodi, teal ones Babur). Words shown on screen are facts to be checked like any other.
5. **Check and look:** `check`, then stills with `look` at the first and last frame of every piece and at the middle of every move. Say that stills are not the same as watching it play.
6. **Show the user** the Studio address and stop there. They can move and trim pieces themselves, or click one and say what to change: `hyperframes preview --context --json --context-fields selection` tells which one.
7. **Swap in finished clips:** `clip` under a new name, change `src`, keep start and length. The earlier file stays.
8. **Render** only after the user's yes, to a new version in `out/`. Check frame count and the frames on both sides of every cut, then `film-review`.

## One truth
For a film edited here, `index.html` is the cut list. The user may have changed it in the editor, so read it again before every change and build on what is there. Do not also keep a `direction/timeline.json`; if there is one, note in it that the edit has taken over. Clips in `assets/` are copies; the originals stay in `out/`.

## Not without a yes
Signing in, `publish`, cloud rendering, and voices, music or avatars from a paid or online service: these send the film or its words away, and some cost money.

## Seen so far
- 2026-12-27, HyperFrames 0.9.47: clips need a keyframe at least every second or they freeze while scrubbing. `clip` puts one every 12 frames.
- A drawing on `<canvas>` follows the timeline when it is drawn only from `tl.time()` in the timeline's `onUpdate`.
- The page loads GSAP, and the check loads fonts, from the internet the first time.
- `check` warns about words near the edges, where phone apps lay their buttons. Ask where the film will be shown before moving them.
