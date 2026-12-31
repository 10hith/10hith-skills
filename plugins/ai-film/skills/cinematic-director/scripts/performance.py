#!/usr/bin/env python3
"""Acting, speech and sound on the clock of one shot, taken from the events of the plan. Rules: references/performance.md.
`cine.py` uses validate, export_files and prompt; they only compute. `performance.py check PLAN` tries the numbers with the real ekit."""
import argparse
import difflib
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

# The channel names of ExpressionKit, in its order (Schema/channels-v1.json there). 0 to 1; Left and Right are the actor's own.
CHANNELS = """eyeBlinkLeft eyeBlinkRight eyeLookDownLeft eyeLookDownRight eyeLookInLeft eyeLookInRight eyeLookOutLeft eyeLookOutRight
eyeLookUpLeft eyeLookUpRight eyeSquintLeft eyeSquintRight eyeWideLeft eyeWideRight jawForward jawLeft jawRight jawOpen mouthClose
mouthFunnel mouthPucker mouthLeft mouthRight mouthSmileLeft mouthSmileRight mouthFrownLeft mouthFrownRight mouthDimpleLeft
mouthDimpleRight mouthStretchLeft mouthStretchRight mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper mouthPressLeft
mouthPressRight mouthLowerDownLeft mouthLowerDownRight mouthUpperUpLeft mouthUpperUpRight browDownLeft browDownRight browInnerUp
browOuterUpLeft browOuterUpRight cheekPuff cheekSquintLeft cheekSquintRight noseSneerLeft noseSneerRight tongueOut""".split()
HEAD = ("headYaw", "headPitch", "headRoll")  # Degrees: plus is towards the actor's left, chin up, crown towards the actor's left.
NEW = ("expression", "dialogue", "sound", "end_frame")


# ---------- the plan

def acts(shot): return [e for e in shot["events"] if e["layer"] == "performance"]


def asset_of(plan, shot, who):
    """The registry id behind the name in an event, which may be a stand-in."""
    if who in plan["registry"]: return who
    return next((n.get("asset") for n in shot.get("nodes", []) if n["id"] == who), None)


def face_events(shot):
    """The events with numbers, for each performer."""
    out = {}
    for e in acts(shot):
        if "expression" in e: out.setdefault(e["who"], []).append(e)
    return out


def held_to(e): return e.get("end_frame", e["frame"] + 1) - 1


def expression_faults(values):
    if not isinstance(values, dict) or not values: yield "must be an object with at least one channel"; return
    for name, v in values.items():
        if name not in CHANNELS and name not in HEAD:
            near = difflib.get_close_matches(name, [*CHANNELS, *HEAD], 2)
            yield f"unknown channel {name!r}" + (f"; perhaps {' or '.join(near)}" if near else ""); continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): yield f"{name} must be a finite number, not {v!r}"
        elif name not in HEAD and not 0 <= v <= 1: yield f"{name} = {v} is outside 0 to 1"
    turned = [h for h in HEAD if h in values]
    if turned and len(turned) != 3: yield f"needs all of {', '.join(HEAD)}; found only {', '.join(turned)}"


def validate(plan, shot):
    """Raises ValueError, naming every fault. A plan without the new fields always passes."""
    faults, frames = [], shot["frames"]
    if not any(k in e for e in shot["events"] for k in NEW): return
    for i, e in enumerate(shot["events"]):
        at, used = f"events[{i}]", [k for k in NEW[:3] if k in e]
        if used and e["layer"] != "performance": faults.append(f"{at}: {', '.join(used)} belongs to a performance event, not to a graphic")
        if not 0 <= e["frame"] < frames: faults.append(f"{at}.frame: {e['frame']} is outside 0-{frames - 1}")
        if "end_frame" in e:
            end = e["end_frame"]
            if isinstance(end, bool) or not isinstance(end, int) or not e["frame"] < end <= frames:
                faults.append(f"{at}.end_frame: {end!r} must be a whole number after frame {e['frame']} and at most {frames}, the cut")
        for k in ("dialogue", "sound"):
            if k not in e: continue
            if not isinstance(e[k], str) or not e[k].strip(): faults.append(f"{at}.{k}: must be text")
            elif re.search(r"\{\{|\}\}|[\r\n]", e[k]): faults.append(f"{at}.{k}: must be one line without unfilled {{{{fields}}}}")
        asset = asset_of(plan, shot, e["who"])
        if ("dialogue" in e or "expression" in e) and plan["registry"].get(asset, {}).get("kind") != "character":
            faults.append(f"{at}.who: {e['who']!r} is not a character in the registry")
        if "expression" in e:
            faults += [f"{at}.expression: {x}" for x in expression_faults(e["expression"])]
            if asset not in shot["cast"]: faults.append(f"{at}.expression: {e['who']!r} is not in the cast, so the face is never seen")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", e["who"]): faults.append(f"{at}.who: {e['who']!r} cannot be a file name")
    if faults: raise ValueError("; ".join(faults))      # What follows compares events that are sound in themselves.

    faces = face_events(shot)
    if faces and frames < 2: faults.append("numbers for a face need a shot of at least 2 frames")
    if len({w.casefold() for w in faces}) < len(faces): faults.append("two performers have names that differ only in capitals")
    for who, events in faces.items():
        first = set(events[0]["expression"])
        for a, b in zip(events, events[1:]):
            if b["frame"] <= held_to(a): faults.append(f"{who}: the face of frame {a['frame']} is held to {held_to(a)}, but another starts at {b['frame']}")
            other = first ^ set(b["expression"])
            if other: faults.append(f"{who}: every expression needs the same channels; frame {b['frame']} differs in {', '.join(sorted(other))}")
    spoken = {}
    for e in acts(shot):
        if "dialogue" not in e: continue
        before = spoken.get(e["who"])
        if before and e["frame"] <= held_to(before): faults.append(f"{e['who']}: a second line starts at frame {e['frame']}, before the first one ends")
        spoken[e["who"]] = e
    if faults: raise ValueError("; ".join(faults))


# ---------- the numbers

def micros(plan, frame):
    """The moment a frame starts, in whole microseconds, as ekit keeps it."""
    return math.floor(Fraction(frame) * 1_000_000 / Fraction(*plan["fps"]) + Fraction(1, 2))


def rows_of(shot, events):
    """[(frame, values)] for one face. ekit draws straight lines between rows, and lets a take last one more step than its
    last row, so rows on the last two frames make it end on the cut."""
    columns = [c for c in (*CHANNELS, *HEAD) if c in events[0]["expression"]]
    keys = {}
    for e in events:
        for f in (e["frame"], held_to(e)): keys[f] = [e["expression"][c] for c in columns]
    for f in (0, shot["frames"] - 2, shot["frames"] - 1):
        if f in keys: continue
        a, b = max((k for k in keys if k < f), default=None), min((k for k in keys if k > f), default=None)
        if a is None or b is None: keys[f] = keys[b if a is None else a]
        else: keys[f] = [round(x + (y - x) * (f - a) / (b - a), 6) for x, y in zip(keys[a], keys[b])]
    return [(f, dict(zip(columns, keys[f]))) for f in sorted(keys)]


def looks(v):
    """Where the eyes and the head point, in words, so that a wrong sign is noticed."""
    g = v.get
    side = (g("eyeLookOutLeft", 0) - g("eyeLookInLeft", 0) + g("eyeLookInRight", 0) - g("eyeLookOutRight", 0)) / 2
    up = (g("eyeLookUpLeft", 0) + g("eyeLookUpRight", 0) - g("eyeLookDownLeft", 0) - g("eyeLookDownRight", 0)) / 2
    eyes = [w for x, plus, minus in ((side, "own left", "own right"), (up, "up", "down")) if abs(x) >= .05 for w in [plus if x > 0 else minus]]
    out = ["eyes " + (" and ".join(eyes) or "ahead")] if any(c.startswith("eyeLook") for c in v) else []
    if HEAD[0] in v:
        turn = []
        for h, plus, minus in ((HEAD[0], "to own left", "to own right"), (HEAD[1], "chin up", "chin down"), (HEAD[2], "crown to own left", "crown to own right")):
            if v[h]: turn.append(f"{abs(v[h]):g}° {plus if v[h] > 0 else minus}")
        out.append("head " + (", ".join(turn) or "straight"))
    return "; ".join(out)


# ---------- what the export gets

def seconds(plan, frame): return f"{float(Fraction(frame) / Fraction(*plan['fps'])):.2f}"
def span(plan, e): return seconds(plan, e["frame"]) + (f"-{seconds(plan, e['end_frame'])}" if "end_frame" in e else "")
def name(who): return who.replace("_", " ").upper()
def cell(text): return re.sub(r"\s+", " ", str(text)).replace("|", "\\|")


def srt_time(us):
    ms = (us + 500) // 1000
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def export_files(plan, shot):
    """{file name: text}. Empty for a plan without the new fields, so its export stays as it was."""
    validate(plan, shot)
    faces, lines = face_events(shot), [e for e in acts(shot) if "dialogue" in e]
    if not faces and not lines and not any("sound" in e for e in acts(shot)): return {}
    out, table = {}, []
    for e in acts(shot):
        v = e.get("expression", {})
        frames = f"{e['frame']}-{held_to(e)}" if held_to(e) > e["frame"] else str(e["frame"])
        values = ", ".join(f"{c} {v[c]:g}" for c in (*CHANNELS, *HEAD) if v.get(c)) or ("all 0" if v else "")
        table.append(f"| {' | '.join(map(cell, (frames, span(plan, e), e['who'], e['does'], e.get('dialogue', ''), e.get('sound', ''), looks(v), values)))} |")
    notes = []
    for who, events in faces.items():
        rows = rows_of(shot, events)
        out[f"performance/{who}.keyframes.json"] = "[\n" + ",\n".join(json.dumps({"time": micros(plan, f) / 1e6, **v}) for f, v in rows) + "\n]\n"
        given = {f for e in events for f in (e["frame"], held_to(e))}
        added = [str(f) for f, _ in rows if f not in given]
        notes.append(f"- `{who}.keyframes.json`: {len(rows)} rows, {len(events[0]['expression'])} channels." +
                     (f" Rows added at frame {', '.join(added)}, so that the take starts with the shot and ends on the cut." if added else ""))
    if lines and all("end_frame" in e for e in lines):
        out["performance/dialogue.srt"] = "\n".join(f"{i}\n{srt_time(micros(plan, e['frame']))} --> {srt_time(micros(plan, e['end_frame']))}\n{e['dialogue']}\n" for i, e in enumerate(lines, 1))
    text = [f"# Performance of {shot['id']}", "", f"{shot['frames']} frames at {float(Fraction(*plan['fps'])):g} fps, {seconds(plan, shot['frames'])} s. Words and numbers come from the same events of the plan.", "",
            "| Frames | Seconds | Who | What we see | Says | Sound | Eyes and head | Values |", "|---|---|---|---|---|---|---|---|", *table]
    if faces:
        text += ["", "The values are authored intent, not a measurement. They have not been tried with ExpressionKit here: `performance.py check PLAN` does that. "
                 "They are for people and tools to inspect; no video model is claimed to follow them.", "",
                 "Weights go from 0 to 1, head angles are degrees, and left and right are the actor's own. Channels that are 0 are left out of the table. "
                 "Between two rows the face changes in a straight line.", "", *notes]
    if lines and "performance/dialogue.srt" not in out: text += ["", "No subtitle file: a line has no `end_frame`."]
    out["performance/performance.md"] = "\n".join(text) + "\n"
    return out


def speech_span(plan, event):
    # Use the exact millisecond ticks written to the SRT and checked by issue-muse-job.
    if "end_frame" not in event:
        return "from " + span(plan, event)
    return "–".join(f"{(micros(plan, event[k]) + 500) // 1000 / 1000:.3f}" for k in ("frame", "end_frame"))


def prompt(plan, shot):
    """What the model must be told besides the prose of the events. Without channel values: a video model is not known to read them."""
    validate(plan, shot)
    out, lines = [], [e for e in acts(shot) if "dialogue" in e]
    for who, events in face_events(shot).items():
        held = [f"{seconds(plan, e['frame'])}-{seconds(plan, e['end_frame'])}" for e in events if held_to(e) > e["frame"]]
        if held: out.append(f"FACE of {name(who)}: hold the expression at {', '.join(held)}; change gradually in between, without returning to neutral.")
    if lines:
        out.append("SPEECH, word for word:")
        for e in lines:
            off = "" if asset_of(plan, shot, e["who"]) in shot["cast"] else ", off screen,"
            out.append(f"{speech_span(plan, e)} {name(e['who'])}{off} says: \"{e['dialogue']}\"")
        out.append("Only the named speaker's mouth forms the words. Everyone else listens, breathes and reacts silently.")
    sounds = [f"{span(plan, e)} {e['sound'].rstrip('.')}" for e in acts(shot) if "sound" in e]
    if sounds: out.append("SOUND: " + "; ".join(sounds) + ".")
    return "\n".join(out)


# ---------- the real ekit

def find_ekit(given=None):
    if given or os.environ.get("EKIT"): return shutil.which(str(Path(given or os.environ["EKIT"]).expanduser()))
    return shutil.which("ekit") or shutil.which(str(Path.home() / ".local/bin/ekit"))


def try_ekit(plan, shot, ekit):
    """Imports and inspects every performer in a temporary folder. Returns {who: {take, inspect}}; ValueError when something differs."""
    files, out = export_files(plan, shot), {}
    with tempfile.TemporaryDirectory() as folder:
        def call(*args):
            r = sp.run([ekit, *args, "--json"], cwd=folder, capture_output=True, text=True, timeout=60)
            if r.returncode: raise ValueError(f"{who}: ekit {args[0]} failed ({r.returncode}): {r.stderr.strip()}")
            return json.loads(r.stdout)
        for i, (who, events) in enumerate(face_events(shot).items()):
            source, made = f"{i}.keyframes.json", f"{i}.ekit.json"
            Path(folder, source).write_text(files[f"performance/{who}.keyframes.json"])
            call("import", source, "-o", made, "--format", "keyframes")
            seen, take, rows = call("inspect", made), json.loads(Path(folder, made).read_text()), rows_of(shot, events)
            if take["source"]["engine"] != "synthetic": raise ValueError(f"{who}: ekit does not mark the take as synthetic")
            if len(take["samples"]) != len(rows): raise ValueError(f"{who}: {len(rows)} rows became {len(take['samples'])} samples")
            for (frame, want), sample in zip(rows, take["samples"]):
                got = dict(zip(take["channels"], sample["weights"]))
                if "headDeg" in sample: got.update({h: sample["headDeg"][h[4:].lower()] for h in HEAD})
                if sample["tUs"] != micros(plan, frame): raise ValueError(f"{who}: frame {frame} is at {sample['tUs']} us, not {micros(plan, frame)}")
                if got.keys() != want.keys() or any(abs(got[c] - want[c]) > 1e-6 for c in want): raise ValueError(f"{who}: other values at frame {frame}")
            if abs(seen["durationUs"] - micros(plan, shot["frames"])) > 2:   # Three rounded moments make up the difference.
                raise ValueError(f"{who}: the take ends at {seen['durationUs']} us, the shot at {micros(plan, shot['frames'])}")
            out[who] = {"take": take, "inspect": seen}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check", help="import and inspect the numbers with ekit, in a temporary folder. Exit 1: faulty, 3: ekit is missing")
    c.add_argument("plan", type=Path); c.add_argument("shot", nargs="?"); c.add_argument("--ekit", help="default: $EKIT, then ekit on the PATH, then ~/.local/bin/ekit")
    a = ap.parse_args()
    plan = json.loads(a.plan.read_text())
    shots = [s for s in plan["shots"] if a.shot in (None, s["id"])]
    if not shots: sys.exit(f"No shot {a.shot!r}")
    ekit, bad, missing = find_ekit(a.ekit), False, False
    for s in shots:
        try:
            validate(plan, s)
            if not face_events(s): print(f"{s['id']}: no numbers for a face"); continue
            if not ekit: missing = True; print(f"{s['id']}: UNVALIDATED, ekit was not found. The words can still be used."); continue
            for who, x in try_ekit(plan, s, ekit).items():
                print(f"{s['id']} {who}: valid, {len(x['take']['samples'])} rows, {len(x['take']['channels'])} channels, {x['inspect']['durationSeconds']:.3f} s, authored")
        except (ValueError, OSError, sp.TimeoutExpired) as e: bad = True; print(f"{s['id']}: {e}", file=sys.stderr)
    sys.exit(1 if bad else 3 if missing else 0)


if __name__ == "__main__": main()
