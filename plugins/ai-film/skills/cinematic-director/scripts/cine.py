#!/usr/bin/env python3
"""Check, find, ingest, export and render the files of the cinematic-director skill, and look after its library.
Standard library only, except `probe`, which needs Pillow for its picture sheets, and ffmpeg. Run COMMAND --help for details."""
import argparse
import copy
import csv
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile

import assets as al
import catalog as ct
import hybrid as hy
import library as lb
import performance as pf
from library import Refused, check_pattern, check_study, open_library, split_ref
from records import SKILL, Report, doubles, is_type, load, save, shape_ok

DASHBOARD = Path(os.environ.get("PREVIZ_DASHBOARD") or Path.home() / "misc/previz-dashboard").expanduser()
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
CURVES = ("step", "linear", "ease_in", "ease_out", "ease_in_out", "back", "overshoot")
BEYOND = ("back", "overshoot")  # They leave the range between two keys, so only a place or a size may use them.
# Which properties each kind of node can animate, and the type of their values.
PROPERTIES = {
    "proxy": {"xy": "point", "offset": "point", "visible": "bool", "pose": "text", "gaze": "text"},
    "block": {"xy": "point", "offset": "point", "visible": "bool"},
    "polyline": {"trim_end": "number", "opacity": "number", "visible": "bool"},
    "circle": {"xy": "point", "offset": "point", "opacity": "number", "scale": "number", "visible": "bool"},
    "burst": {"xy": "point", "offset": "point", "opacity": "number", "scale": "number", "visible": "bool"},
    "label": {"xy": "point", "offset": "point", "opacity": "number", "visible": "bool"},
}


# ---------- timeline

def ease(curve, u):
    dip = lambda x: x * x * (2.70158 * x - 1.70158)  # A tenth of the way back before it goes.
    return {"linear": u, "ease_in": u * u, "ease_out": 1 - (1 - u) ** 2, "ease_in_out": u * u * (3 - 2 * u), "back": dip(u), "overshoot": 1 - dip(1 - u)}[curve]


def value_at(track, frame):
    keys = track["keys"]
    if frame <= keys[0][0]: return keys[0][1]
    i = max(k for k, key in enumerate(keys) if key[0] <= frame)
    a = keys[i]
    if track["curve"] == "step" or i + 1 == len(keys): return a[1]
    b = keys[i + 1]
    u = ease(track["curve"], (frame - a[0]) / (b[0] - a[0]))
    if isinstance(a[1], list): return [x + (y - x) * u for x, y in zip(a[1], b[1])]
    return a[1] + (b[1] - a[1]) * u


def evaluate(t, node, prop, frame, otherwise=None):
    for track in t["tracks"]:
        if track["target"] == node and track["property"] == prop: return value_at(track, frame)
    return otherwise


def place(t, node, frame):
    n = next(x for x in t["nodes"] if x["id"] == node)
    if "anchor" in n:
        p, d = place(t, n["anchor"], frame), evaluate(t, node, "offset", frame, n.get("offset", [0, 0]))
        return [p[0] + d[0], p[1] + d[1]]
    if "points" in n: return n["points"][-1]
    return evaluate(t, node, "xy", frame, n.get("xy", [.5, .5]))


def shown(t, node, frame):
    """How much of a node can be seen, 0 to 1."""
    n = next((x for x in t["nodes"] if x["id"] == node), None)
    if n is None or not evaluate(t, node, "visible", frame, True): return 0
    if n["type"] == "polyline" and evaluate(t, node, "trim_end", frame, 1) <= 0: return 0
    return evaluate(t, node, "opacity", frame, 1)


def motion_cards():
    """Techniques for graphics. A page without a Node line is advice, not a technique."""
    return sorted(p.stem for p in (SKILL / "motion").glob("*.md") if "- **Node:**" in p.read_text())


def check_timeline(t, r, registry=None):
    if not shape_ok(t, "timeline.schema.json", r): return
    ids = doubles(t["nodes"], "nodes", r)
    nodes = {n["id"]: n for n in t["nodes"]}
    for n in t["nodes"]:
        at = f"nodes[{n['id']}]"
        if "anchor" in n:
            if "xy" in n: r.error(at, "has both xy and anchor. Keep one; use offset with an anchor")
            trail, k = [n["id"]], n["anchor"]
            while k in nodes and k not in trail: trail.append(k); k = nodes[k].get("anchor")
            if k in trail: r.error(at + ".anchor", "goes round in a circle: " + " > ".join(trail + [k]))
            elif k is not None: r.error(at + ".anchor", f"unknown node {k!r}")
        elif n["type"] == "polyline":
            if "points" not in n: r.error(at, "a polyline needs points")
        elif "xy" not in n: r.error(at, "needs xy or anchor")
        if n["type"] in ("circle", "burst") and "radius_px" not in n: r.error(at, f"a {n['type']} needs radius_px")
        if "arc_deg" in n and not 0 < n["arc_deg"][1] - n["arc_deg"][0] <= 360: r.error(at + ".arc_deg", "must go from a smaller to a larger angle, at most 360 degrees apart")
        if n["type"] == "block" and "size" not in n: r.error(at, "a block needs size")
        if n["type"] == "label" and "text" not in n: r.error(at, "a label needs text")
        if "conditioning" in n["passes"]:
            if n["type"] in ("label", "circle", "burst"):
                r.error(at + ".passes", f"a {n['type']} must not enter conditioning; the video model would copy it. Use composite")
            if "composite" in n["passes"] and "combine" not in n:
                r.error(at + ".passes", "is in conditioning and composite, so it would be drawn twice. Remove one, or say why in combine")
        if n["type"] == "proxy" and "composite" in n["passes"]:
            r.error(at + ".passes", "a stand-in belongs in review and conditioning, never in composite")
    seen = set()
    for i, k in enumerate(t["tracks"]):
        at = f"tracks[{i}] {k['target']}.{k['property']}"
        if (k["target"], k["property"]) in seen: r.error(at, "a second track for the same property")
        seen.add((k["target"], k["property"]))
        if k["curve"] not in CURVES:
            r.error(at + ".curve", f"unsupported curve {k['curve']!r}. Use {', '.join(CURVES)}, or write the sampled values as linear keys")
        if k["target"] == "camera":
            r.error(at + ".target", "camera moves cannot be keyed here. Stage them in a blockout; see adapters/previz-dashboard.md"); continue
        if k["target"] not in ids:
            r.error(at + ".target", f"unknown node {k['target']!r}. Nodes: {', '.join(sorted(ids))}"); continue
        kind = PROPERTIES[nodes[k["target"]]["type"]].get(k["property"])
        if not kind:
            r.error(at + ".property", f"a {nodes[k['target']]['type']} supports {', '.join(PROPERTIES[nodes[k['target']]['type']])}"); continue
        if k["property"] == "xy" and "anchor" in nodes[k["target"]]: r.error(at, "the node is anchored; animate offset")
        if kind in ("text", "bool") and k["curve"] != "step" and k["curve"] in CURVES: r.error(at + ".curve", "names and on/off values need step")
        if k["curve"] in BEYOND and k["property"] not in ("xy", "offset", "scale"): r.error(at + ".curve", f"{k['curve']} leaves the range between two keys; use it only for xy, offset or scale")
        last = -1
        for j, (f, v) in enumerate(k["keys"]):
            here = f"{at}.keys[{j}]"
            if not is_type(f, "integer"): r.error(here, f"frame {f!r} must be a whole number"); break
            if not 0 <= f < t["frames"]: r.error(here, f"frame {f} is outside 0-{t['frames'] - 1}")
            if f <= last: r.error(here, f"frame {f} must come after {last}")
            last = f
            good = {"number": is_type(v, "number"), "bool": isinstance(v, bool), "text": isinstance(v, str),
                    "point": isinstance(v, list) and len(v) == 2 and all(is_type(x, "number") for x in v)}[kind]
            if not good: r.error(here, f"value {v!r} must be a {kind}")
            elif k["property"] in ("pose", "gaze") and registry is not None:
                a = registry.get(nodes[k["target"]].get("asset", k["target"]), {})
                if v not in a.get(k["property"] + "s", {}) and not (k["property"] == "gaze" and v in ids):
                    r.error(here, f"unresolved {k['property']} {v!r}: the registry has no such entry")
    if registry is None and any(k["property"] in ("pose", "gaze") for k in t["tracks"]):
        r.warn("tracks", "pose and gaze names were not checked, because a timeline alone has no registry")
    if t["camera"]["mode"] != "locked":
        r.warn("camera.mode", f"{t['camera']['mode']!r} cannot be drawn by the flat blockout. Stage it with the skill previz-blockout")


def has_blockout(shot):
    """Only a shot of a style may do without one."""
    return bool(shot["nodes"]) or "hybrid" not in shot


def timeline_of(plan, shot):
    out = {"version": 1, "shot": shot["id"], "fps": plan["fps"], "frames": shot["frames"], "canvas": plan["canvas"],
           "coordinates": "normalised_top_left_xy_down"}
    out.update({k: copy.deepcopy(shot[k]) for k in ("camera", "nodes", "tracks")})
    return out


# ---------- plan

def state_now(t, target, key, frame):
    here = any(n["id"] == target for n in t["nodes"])
    if key == "visible": return shown(t, target, frame) > 0
    if not here: return None
    if key == "side":
        x = place(t, target, frame)[0]
        return "left" if x < .45 else "right" if x > .55 else "centre"
    return evaluate(t, target, key, frame)


def pinned_before(book, shot_id):
    """Pattern revisions that the current revision of an exported shot was made with."""
    row = (book or {}).get("shots", {}).get(shot_id, {})
    return {split_ref(x)[0]: x for x in row.get("revisions", {}).get(row.get("current"), {}).get("patterns", [])}


def pin(lib, name, before):
    """An exact revision: the one in the plan, else the one the shot already has, else today's."""
    i, n = split_ref(name)
    return name if n else before.get(i) or (lb.ref(lib.cards[i]) if i in lib.cards else None)


def book_beside(plan_path):
    path = Path(plan_path).resolve().parent / "shots" / "manifest.json"
    return load(path) if path.is_file() else None


def check_patterns(p, r, lib, book):
    """A new choice must be a card that is offered now. A pinned one keeps working, with a warning if it was withdrawn."""
    if not any(b["patterns"] for b in p["beats"]): return
    try: lib = lib or open_library()
    except Refused as e: r.error("beats.patterns", str(e)); return
    for b in p["beats"]:
        before = {k: v for s in p["shots"] if b["id"] in s["beats"] for k, v in pinned_before(book, s["id"]).items()}
        for x in b["patterns"]:
            at, i = f"beats[{b['id']}].patterns", split_ref(x)[0]
            card = lib.card(x) if re.fullmatch(r"[A-Za-z][\w.-]*(@[1-9]\d*)?", x) else None
            if not card: r.error(at, f"unknown pattern {x!r}. Look it up with: cine.py find WORDS"); continue
            now, held = lb.state(lib.cards[i]) if i in lib.cards else "unknown", "@" in x or i in before
            if now not in ("active", "candidate"):
                if held: r.warn(at, f"{pin(lib, x, before)} still resolves, but {lb.gone(lib, i)}")
                else: r.error(at, f"{lb.gone(lib, i)} Choose another, or name an old revision such as {lb.ref(lib.cards[i])} on purpose")
            elif now == "candidate": r.warn(at, f"{i} is only a candidate; the owner has not approved it")
            elif held and pin(lib, x, before) != lb.ref(lib.cards[i]) and lb.guidance(lib.card(pin(lib, x, before)) or {}) != lb.guidance(lib.cards[i]):
                r.warn(at, f"{pin(lib, x, before)} has a newer revision @{lb.rev(lib.cards[i])}. See: cine.py replan")


def plan_lessons(p, lib, generator, shots=None):
    ids = [lib.canonical(split_ref(x)[0]) for b in p["beats"] for x in b["patterns"] if not shots or any(b["id"] in s["beats"] for s in shots)]
    return [lb.lesson_text(x) for x in lb.lessons(lib, ids, generator, p["film"])]


OPPOSITE = {"left": "right", "right": "left", "towards": "away", "away": "towards"}
DEPTH = {"up": "away", "down": "towards"}  # Seen from high up, what is farther away is higher in the picture.


def seen_from(view, a, b):
    """The ways from a to b that this camera can see on the screen. Two for a slanting view."""
    look, way = ([q - p for p, q in zip(*x)] for x in ((view["from"], view["to"]), (a, b)))
    size = (sum(x * x for x in look) * sum(x * x for x in way)) ** .5
    side, depth = (look[0] * way[1] - look[1] * way[0]) / size, (look[0] * way[0] + look[1] * way[1]) / size
    return [name for name, amount in (("right", side), ("left", -side), ("away", depth), ("towards", -depth)) if amount > .3]


def check_map(p, r):
    """Two sides: each move and each shot says where the enemy must be. Warn when those disagree, or turn round without a reason."""
    if "map" not in p:
        for s in p["shots"]:
            if "view" in s or "directions" in s: r.error(f"shots[{s['id']}]", "has view or directions, but the plan has no map")
        return
    first, second = p["map"]["sides"]
    if first["id"] == second["id"] or first["at"] == second["at"]: r.error("map.sides", "the two sides need different names and different places"); return
    side = {}
    for x in (first, second):
        for who in x["who"]:
            if who not in p["registry"]: r.error(f"map.sides[{x['id']}].who", f"{who!r} is not in the registry")
            if who in side: r.error(f"map.sides[{x['id']}].who", f"{who!r} is listed twice")
            side[who] = x["id"]
    moving, line = {}, None  # The last move of each group; the last shot that showed the enemy at the left or right
    for s in p["shots"]:
        at, told = f"shots[{s['id']}]", {c["target"] for c in s["continuity"]["changes"] if c["property"] == "direction"}
        if "directions" not in s and len({side[c] for c in s["cast"] if c in side}) == 2:
            r.warn(at + ".directions", "both sides are in this shot, but nothing says which way they move or fire. Write [] if they do neither")
        if "view" in s and s["view"]["from"] == s["view"]["to"]: r.error(at + ".view", "from and to are the same point"); continue
        fits, seen = seen_from(s["view"], first["at"], second["at"]) if "view" in s else None, {}
        for i, d in enumerate(s.get("directions", [])):
            here, who, does = f"{at}.directions[{i}]", d["who"], d["does"]
            if who not in side: r.error(here + ".who", f"{who!r} belongs to no side of the map"); continue
            if who not in s["cast"]: r.error(here + ".who", f"{who!r} is not in the cast of this shot"); continue
            if does in ("advances", "retreats"):
                if moving.get(who, does) != does and not told & {who, side[who]}:
                    r.warn(here, f"{who} turns round: it {does} now. Show why, and list it in changes with the property 'direction'")
                moving[who] = does
            if does in ("flanks", "holds"): continue
            if "screen" not in d: r.error(here + ".screen", f"{does!r} needs a way on the screen"); continue
            # Turn every statement into the same one: the way from the first side to the second.
            way = DEPTH.get(d["screen"], d["screen"])
            if (does == "retreats") != (side[who] == second["id"]): way = OPPOSITE[way]
            text, enemy = f"{who} {does} {d['screen']}", first["id"] if side[who] == second["id"] else second["id"]
            if fits is not None and way not in fits:
                ways = [OPPOSITE[x] for x in fits] if enemy == first["id"] else fits
                r.warn(here, f"{text}, but from this camera {enemy} is {' and '.join(ways)}. {'It fires' if does == 'fires' else 'It goes'} the wrong way, or the view is wrong")
            elif OPPOSITE[way] in seen: r.warn(here, f"{text}, which cannot be true together with: {seen[OPPOSITE[way]]}. One of them goes the wrong way")
            seen.setdefault(way, text)
        now = [x for x in ("left", "right") if x in seen]
        if len(now) == 1:
            if line and line[1] != now[0] and "camera" not in told:
                r.warn(at + ".directions", f"the sides have changed places on the screen since {line[0]}: {second['id']} was {line[1]} of {first['id']}, now it is {now[0]}. Stay on one side of the line, or list the camera in changes with the property 'direction'")
            line = (s["id"], now[0])


def check_facing(p, r):
    """Two colours on a body only help when the prompt says which way it faces, in every shot."""
    for i, a in p["registry"].items():
        words = a.get("colour_name", "").lower()
        if "front_back" not in a and "front" in words and re.search(r"back|rear|hind", words):
            r.warn(f"registry.{i}", "colour_name names a front and a back. Put them into front_back, so that the prompt explains them")
    for s in p["shots"]:
        at, told = f"shots[{s['id']}].facing", {}
        for n, f in enumerate(s.get("facing", [])):
            if f["who"] not in s["cast"]: r.error(f"{at}[{n}].who", f"{f['who']!r} is not in the cast of this shot")
            if f.get("frame", 0) >= s["frames"]: r.error(f"{at}[{n}].frame", f"{f['frame']} is outside 0-{s['frames'] - 1}")
            told.setdefault(f["who"], []).append(f)
        for c in s["cast"]:
            if "front_back" in p["registry"].get(c, {}) and c not in told: r.error(at, f"{c} has a front and a back colour, but nothing says which way it faces. The video model will guess")
        for who, all_of in told.items():
            frames = [f.get("frame", 0) for f in all_of]
            if frames != sorted(set(frames)): r.error(at, f"{who}: must be in time order, one entry for each frame")
            ways = {DEPTH.get(f["way"], f["way"]) for f in all_of}
            for d in s.get("directions", []):
                if d["who"] == who and d["does"] in ("advances", "retreats") and "screen" in d and ways == {OPPOSITE[DEPTH.get(d["screen"], d["screen"])]}:
                    r.warn(at, f"{who} {d['does']} {d['screen']}, but faces {all_of[0]['way']}. Does it walk backwards?")


def check_plan(p, r, lib=None, book=None):
    if not shape_ok(p, "plan.schema.json", r): return
    scenes = doubles(p["scenes"], "scenes", r)
    beats, shots = doubles(p["beats"], "beats", r), doubles(p["shots"], "shots", r)
    check_patterns(p, r, lib, book)
    check_map(p, r)
    check_facing(p, r)
    for b in p["beats"]:
        if b["scene"] not in scenes: r.error(f"beats[{b['id']}].scene", f"unknown scene {b['scene']!r}")
        for x in b["emotions"]:
            if x not in p["registry"]: r.error(f"beats[{b['id']}].emotions", f"unknown character {x!r}")
        if not any(b["id"] in s["beats"] for s in p["shots"]): r.error(f"beats[{b['id']}]", "no shot shows this beat")
    scene_of = {b["id"]: b["scene"] for b in p["beats"]}
    before = None
    for s in p["shots"]:
        at = f"shots[{s['id']}]"
        for b in s["beats"]:
            if b not in beats: r.error(at + ".beats", f"unknown beat {b!r}")
        try: pf.validate(p, s)
        except ValueError as e: r.error(at, str(e))
        hy.check(p, s, r)
        flat = has_blockout(s)
        sub = Report(); t = timeline_of(p, s)
        if flat: check_timeline(t, sub, p["registry"])
        for e in sub.errors: r.error(at, e)
        for w in sub.warnings: r.warn(at, w)
        if sub.errors: before = None; continue
        last = s["frames"] - 1
        for c in s["cast"]:
            if c not in p["registry"]: r.error(at + ".cast", f"{c!r} is not in the registry")
        for n in s["nodes"]:
            if n["type"] == "proxy" and n.get("asset", n["id"]) not in p["registry"]: r.error(f"{at}.nodes[{n['id']}]", "a stand-in needs a registry entry")
        for n in s["nodes"]:
            for name, pose in p["registry"].get(n.get("asset", n["id"]), {}).get("poses", {}).items():
                used = any(k["target"] == n["id"] and k["property"] == "pose" and any(v == name for _, v in k["keys"]) for k in s["tracks"])
                if used and pose.get("hand") and not any(x["id"] == pose["hand"] for x in s["nodes"]):
                    r.error(f"registry.{n.get('asset', n['id'])}.poses.{name}.hand", f"{pose['hand']!r} is not a node in {s['id']}")
        order = [e["frame"] for e in s["events"]]
        if order != sorted(order): r.error(at + ".events", "must be in time order")
        for i, e in enumerate(s["events"]):
            if e["frame"] > last: r.error(f"{at}.events[{i}].frame", f"{e['frame']} is outside 0-{last}")
            if e["who"] not in p["registry"] and not any(n["id"] == e["who"] for n in s["nodes"]): r.error(f"{at}.events[{i}].who", f"unknown {e['who']!r}")
        if not any(e["layer"] == "performance" for e in s["events"]): r.error(at + ".events", "no performance event, so the prompt would be empty")
        listed = {g["node"] for g in s["graphics"]["items"]}
        for g in s["graphics"]["items"]:
            here = f"{at}.graphics[{g['node']}]"
            node = next((n for n in s["nodes"] if n["id"] == g["node"]), None)
            if not node: r.error(here, "unknown node"); continue
            if g["technique"] not in motion_cards(): r.error(here + ".technique", f"no card motion/{g['technique']}.md. Cards: {', '.join(motion_cards())}")
            if "arrives" in g and shown(t, g["node"], min(g["arrives"] + 1, last)) <= 0: r.error(here + ".arrives", f"nothing can be seen just after frame {g['arrives']}")
            if g["clear_by"] <= last and any(shown(t, g["node"], f) > 0 for f in range(g["clear_by"], last + 1)):
                r.error(here + ".clear_by", f"is still visible at or after frame {g['clear_by']}")
        for n in s["nodes"]:
            if "composite" in n["passes"] and n["id"] not in listed: r.error(f"{at}.nodes[{n['id']}]", "is composited but has no entry in graphics.items, so its purpose is unknown")
        lint_prompt(p, s, at, r)
        for end, frame in (("in", 0), ("out", last)):
            for who, state in s["continuity"][end].items():
                for key, want in state.items():
                    if key not in ("side", "visible", "pose", "gaze") or not flat: continue
                    got = state_now(t, who, key, frame)
                    if got is None: r.warn(f"{at}.continuity.{end}.{who}.{key}", "cannot be checked; nothing in the timeline sets it")
                    elif got != want: r.error(f"{at}.continuity.{end}.{who}.{key}", f"says {want!r} but frame {frame} has {got!r}")
        if before and scene_of.get(before["beats"][-1]) == scene_of.get(s["beats"][0]):
            allowed = {(c["target"], c["property"]) for c in s["continuity"]["changes"]}
            for who, state in before["continuity"]["out"].items():
                for key, was in state.items():
                    now = s["continuity"]["in"].get(who, {}).get(key)
                    if now != was and (who, key) not in allowed:
                        r.error(f"{at}.continuity.in.{who}.{key}", f"{before['id']} ended with {was!r}, this shot starts with {now!r}. Match it, or explain it in changes")
        before = s


# ---------- prompt

def authored(p, s):
    """The parts of the prompt that come from the plan."""
    return [p["look"], s["camera"]["framing"], s["camera"].get("move", ""), s["camera_sees"], *(e["does"] for e in s["events"] if e["layer"] == "performance"),
            *s["constraints"]["fixed"], *s["constraints"]["flexible"], *(p["registry"][c]["description"] for c in s["cast"] if c in p["registry"])]


def lint_prompt(p, s, at, r):
    only_later = {n["id"] for n in s["nodes"] if "conditioning" not in n["passes"]}
    words = only_later | {w for g in s["graphics"]["items"] if g["node"] in only_later for w in g.get("words", [])}
    for part in authored(p, s):
        for w in sorted(words):
            if re.search(rf"\b{re.escape(w)}\b", part, re.I): r.error(at, f"the prompt text {part[:60]!r} names {w!r}, a graphic that is added later")


SEEN = {"left": "faces left: head at the left, rear at the right", "right": "faces right: head at the right, rear at the left",
        "towards": "faces us: we see its front{front}", "away": "faces away from us: we see its back{back}, the head points away from the camera",
        "up": "faces the top of the picture: its back{back} is nearest to us, the head{front} points to the top", "down": "faces the bottom of the picture: its head{front} is nearest to us, its back{back} points to the top",
        "mixed": "faces every way: copy each body from the reference video"}


def facing_of(p, s, second):
    """How to read two colours on one body, and which way each body faces. Empty when no body has two colours and nothing is said."""
    two = [a["front_back"] for c in s["cast"] if (a := p["registry"].get(c, {})).get("front_back")]
    if not two and not s.get("facing"): return []
    out = []
    if two: out.append("Some bodies in the reference video have two colours, to show front and back. Where the back colour is towards the camera, that body is seen FROM BEHIND and faces away from us. Keep the facing of every body exactly; turn none round unless it is written here.")
    for f in s.get("facing", []):
        pair = p["registry"].get(f["who"], {}).get("front_back", {})
        names = {k: f" ({pair[k].upper()})" if pair else "" for k in ("front", "back")}
        out.append(f"{'From ' + second(f['frame']) + ' ' if f.get('frame') else ''}{f['who'].replace('_', ' ').upper()} {SEEN[f['way']].format(**names)}.")
    return out


def colour_key(p, s):
    key = []
    for c in [c for c in s["cast"] if c in p["registry"]]:
        a = p["registry"][c]; two = a.get("front_back")
        if two: key.append(f"{two['front'].upper()} = front and head, {two['back'].upper()} = back and rear of {c.replace('_', ' ').upper()}: {a['description']}")
        elif a.get("colour_name"): key.append(f"{a['colour_name'].upper()} = {a['description']}")
    return key


def guide_key(p, s, what):
    key = colour_key(p, s)
    return [f"{what} uses colours as labels, never the final look:", *key] if key else []


def prompt_of(p, s, generator, got=None):
    """The prompt of a shot. `got` holds the checked inputs of a shot with a style."""
    g = load(SKILL / "adapters" / "generators.json")
    if generator not in g: sys.exit(f"Unknown generator {generator!r}. Known: {', '.join(g)}")
    g, fps = g[generator], Fraction(*p["fps"])
    second = lambda f: f"{float(f / fps):.2f}"
    acts = [e for e in s["events"] if e["layer"] == "performance"]
    lines = []
    for i, e in enumerate(acts):
        end = e.get("end_frame") or next((x["frame"] for x in acts[i + 1:] if x["frame"] > e["frame"]), s["frames"])
        lines.append(f"{second(e['frame'])}-{second(end)} {e['does']}")
    cam = s["camera"]
    camera = f"Locked camera, {cam['framing']}." if cam["mode"] == "locked" else f"{cam['framing'].capitalize()}. Camera: {cam.get('move', cam['mode'])}."
    w, h = p["canvas"]
    k = Fraction(w, h)
    keep = " ".join(x.rstrip(".") + "." for x in s["constraints"]["fixed"])
    free = " ".join(x.rstrip(".") + "." for x in s["constraints"]["flexible"])
    clean = "Leave the image free of text and graphic overlays."
    facing, acting = facing_of(p, s, second), pf.prompt(p, s)
    if got:
        key = guide_key(p, s, "The guide") + facing if any(x["role"] == "guide" for x in got["inputs"]) else []
        try: return hy.prompt(p, s, got, g, lines, camera, acting, key)
        except ValueError as e: raise ValueError(f"{s['id']}: {e}") from None
    if g["style"] == "prose":
        body = [camera, s["camera_sees"], "Follow the reference video for framing, positions and timing.", *facing, *lines, *([acting] if acting else []), "Keep: " + keep, "Free: " + free, p["look"], clean]
        text = "\n".join(x for x in body if x.split(": ", 1)[-1])
    else:
        cast, key = [c for c in s["cast"] if c in p["registry"]], colour_key(p, s)
        silent = "" if any(e.get("dialogue") or e.get("sound") for e in acts) else "Silent "
        images = [f"IMAGE {i} = {p['registry'][c]['description']}" for i, c in enumerate([c for c in cast if p["registry"][c].get("source")], 1)]
        text = "\n".join([
            f"{silent}{k.numerator}:{k.denominator} animated film, {float(fps):g} fps, exactly {second(s['frames'])} seconds. One shot, no cuts.", "",
            "VIDEO 1 is a rough motion guide. Copy its framing, positions, scale and timing. Its colours are labels, never the final look:",
            *key, "GREY = the set.", "Replace every flat shape with finished art. No grey balls, blocks or label colours may remain.", *(["", "WHICH WAY THEY FACE", *facing] if facing else []), *([""] + images if images else []), "",
            "LOOK: " + p["look"], "", f"SHOT | 0.00-{second(s['frames'])}", "Camera sees: " + s["camera_sees"], camera, *lines, *(["", acting] if acting else []), "",
            "KEEP TRUE", keep, *(["FREE", free] if free else []), clean + " No extra cuts, fades or slow motion."])
    limit = g.get("max_chars")
    if limit and len(text) > limit: sys.exit(f"{s['id']}: the prompt has {len(text)} characters, over the {limit} that {generator} takes well. Shorten events or constraints.")
    return text + "\n"


# ---------- looking at footage

def probe(video, out, every, span, threshold):
    same = lb.identity({"kind": "file", "locator": str(Path(video).resolve())}, ".") if "://" not in video else lb.identity({"kind": "youtube", "locator": video}, ".")
    if "://" in video:
        sys.exit(f"{same}: links are not downloaded. Say what can be seen of it (playback, previews, stills, captions), or ask for the file")
    from PIL import Image, ImageDraw
    info = json.loads(sp.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", video]))
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if not v: sys.exit("No moving picture in this file")
    raw = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=best_effort_timestamp_time", "-of", "csv=p=0", video], text=True)
    times = [float(x.strip().strip(",")) for x in raw.splitlines() if x.strip().strip(",")]
    gaps = [b - a for a, b in zip(times, times[1:])]
    varies = bool(gaps) and max(gaps) - min(gaps) > .002
    raw = sp.check_output(FF + ["-i", video, "-vf", f"select='gt(scene,{threshold})',metadata=print:file=-", "-an", "-f", "null", "-"], text=True)
    cuts = [{"time_s": float(a), "score": round(float(b), 3)} for a, b in re.findall(r"pts_time:([\d.]+)\s+lavfi\.scene_score=([\d.]+)", raw)]
    a, b = span or (0, times[-1])
    pick, due = set(), a
    for i, t in enumerate(times):
        if a <= t <= b and t >= due - 1e-6: pick.add(i); due = t + every
    for c in cuts:
        i = min(range(len(times)), key=lambda k: abs(times[k] - c["time_s"]))
        if a <= c["time_s"] <= b: pick |= {k for k in (i - 1, i) if k >= 0}
    pick = sorted(pick)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("sheet-*.png"): old.unlink()
    with tempfile.TemporaryDirectory() as tmp:
        for n in range(0, len(pick), 80):   # Long select expressions make ffmpeg slow.
            part = pick[n:n + 80]
            sp.run(FF + ["-i", video, "-vf", "select='" + "+".join(f"eq(n,{i})" for i in part) + "',scale=300:300:force_original_aspect_ratio=decrease",
                         "-fps_mode", "passthrough", f"{tmp}/{n:06d}-%04d.png"], check=True)
        files = sorted(Path(tmp).glob("*.png"))
        w, h = Image.open(files[0]).size
        cols, rows = max(1, 1500 // (w + 4)), 4
        for n in range(0, len(files), cols * rows):
            part = files[n:n + cols * rows]
            sheet = Image.new("RGB", (cols * (w + 4), -(-len(part) // cols) * (h + 20)), "white")
            for k, f in enumerate(part):
                x, y = k % cols * (w + 4), k // cols * (h + 20)
                sheet.paste(Image.open(f), (x, y)); ImageDraw.Draw(sheet).text((x + 2, y + h + 3), f"{times[pick[n + k]]:.3f} s  f{pick[n + k]}", fill="black")
            sheet.save(out / f"sheet-{n // (cols * rows) + 1}.png")
    data = {"file": str(Path(video).resolve()), "identity": same, "duration_s": round(float(info["format"]["duration"]), 3), "width": v["width"], "height": v["height"], "frames": len(times),
            "variable_frame_rate": varies, "average_rate": v["avg_frame_rate"], "timestamps": "pts",
            "audio_track": any(s["codec_type"] == "audio" for s in info["streams"]), "sampled_frames": len(pick), "range_s": [a, b], "candidate_cuts": cuts}
    save(out / "probe.json", data)
    with (out / "times.csv").open("w", newline="") as f: csv.writer(f).writerows([("frame", "time_s"), *enumerate(times)])
    print(json.dumps(data, indent=2)); print("Look at every sheet in", out, "before writing observations. Cuts are candidates until seen.")


# ---------- export and render

def cpp(v):
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return f"{float(v)!r}"
    if isinstance(v, list): return "cine::XY{" + ",".join(cpp(x) for x in v) + "}"
    return "std::string(" + json.dumps(v, ensure_ascii=False) + ")"


def shot_data(t, registry):
    """The timeline as C++ data."""
    hexa = lambda c: "0x" + c[1:]
    out = ['#pragma once', '// Written by cine.py export. Change the plan, not this file.', '#include "timeline.hpp"', "inline cine::Shot shot_data(){", "    cine::Shot s;",
           f"    s.id={cpp(t['shot'])}; s.fps={t['fps'][0]}; s.frames={t['frames']}; s.w={t['canvas'][0]}; s.h={t['canvas'][1]}; s.lens={float(t['camera'].get('lens_mm', 35))};"]
    for n in t["nodes"]:
        bits = " | ".join({"review": "cine::REVIEW", "conditioning": "cine::CONDITIONING", "composite": "cine::COMPOSITE"}[p] for p in n["passes"])
        a = f"    {{cine::Node n; n.id={cpp(n['id'])}; n.type={cpp(n['type'])}; n.asset={cpp(n.get('asset', n['id']))}; n.passes={bits};"
        for k, field in (("xy", "xy"), ("anchor", "anchor"), ("offset", "offset"), ("size", "size"), ("radius_px", "radius"), ("width_px", "width"), ("strokes", "strokes"), ("arc_deg", "arc"), ("text", "text")):
            if k in n: a += f" n.{field}={cpp(n[k])};"
        a += f" n.colour={hexa(n['colour']) if 'colour' in n else '0x8a8a8a' if 'conditioning' in n['passes'] else '0xff7a1a'};"
        if "points" in n: a += " n.points={" + ",".join(cpp(p) for p in n["points"]) + "};"
        out.append(a + " s.nodes.push_back(n);}")
    for k in t["tracks"]:
        out.append(f"    s.tracks.push_back({{{cpp(k['target'])},{cpp(k['property'])},{cpp(k['curve'])},{{" + ",".join(f"{{{f},{cpp(v)}}}" for f, v in k["keys"]) + "}});")
    for name in sorted({n.get("asset", n["id"]) for n in t["nodes"]} & set(registry)):
        a = registry[name]
        line = f"    {{cine::Asset a; a.kind={cpp(a['kind'])}; a.size={cpp(a.get('size', [.08, .08]))};"
        if "colour" in a: line += f" a.colour={hexa(a['colour'])};"
        for k, p in a.get("poses", {}).items():
            line += f" a.poses[{cpp(k)}]={{{cpp(p.get('lean', 0))},{cpp(p.get('height', 1))},{cpp(p.get('shift', [0, 0]))},{cpp(p.get('hand', ''))}}};"
        for k, g in a.get("gazes", {}).items(): line += f" a.gazes[{cpp(k)}]={cpp(g)};"
        out.append(line + f" s.assets[{cpp(name)}]=a;}}")
    return "\n".join(out + ["    return s;", "}"]) + "\n"


def passes_text(s):
    rows = "\n".join(f"| {n['id']} | {n['type']} | {', '.join(n['passes'])} |" for n in s["nodes"])
    notes = "\n".join(f"- **{g['node']}** ({g['technique']}): " + (f"arrives at frame {g['arrives']}, " if "arrives" in g else "") + f"gone by frame {g['clear_by']}. If it cannot be done: {g['fallback']}" for g in s["graphics"]["items"])
    return f"""# Passes of {s['id']}

| Node | Kind | Passes |
|---|---|---|
{rows}

- `conditioning.mp4`: the only picture a video model may get. No marks, labels or graphics.
- `composite.mov`: the graphics alone, with transparency. Lay it over the finished shot once.
- `review.mp4`: for us only. Names, poses, gaze and frame numbers.
- `with-graphics.mp4`: conditioning and composite together, to compare with the plain version.

## Graphics
Purpose: {s['graphics']['purpose']}
{notes or "None in this shot."}

After generation, check that each graphic still sits on its anchor in the finished picture. A generated shot can drift; then move the anchor in the plan to where the object really is and export again.
"""


def adapter_version(generator, styled=False):
    """Changes whenever the model's settings or guide change. What only shots with a style use counts only for them."""
    g = load(SKILL / "adapters" / "generators.json")[generator]
    if not styled: g = {k: v for k, v in g.items() if k in ("style", "max_chars", "guide", "model")}
    return hashlib.sha256((json.dumps(g, sort_keys=True) + (SKILL / g["guide"]).read_text()).encode()).hexdigest()[:8]


def export(plan_path, shot_id, out, generator, flag=None, blockout=False):
    p, r = load(plan_path), Report()
    if generator not in load(SKILL / "adapters" / "generators.json"): sys.exit(f"Unknown generator {generator!r}. Known: {', '.join(load(SKILL / 'adapters' / 'generators.json'))}")
    lib = open_library(flag) if any(b.get("patterns") for b in p.get("beats", [])) else None
    out = out or Path(plan_path).resolve().parent / "shots"
    path = out / "manifest.json"
    book = load(path) if path.exists() else {"film": p.get("film"), "plan": str(Path(plan_path).resolve()), "shots": {}}
    check_plan(p, r, lib, book)
    if not r.show(Path(plan_path).name): sys.exit("Nothing was exported.")
    shots = [s for s in p["shots"] if shot_id in (None, s["id"])]
    if not shots: sys.exit(f"No shot {shot_id!r}. Shots: {', '.join(s['id'] for s in p['shots'])}")
    waiting = []
    for s in shots:
        with tempfile.TemporaryDirectory() as work:
            try: export_shot(p, s, r, lib, book, Path(plan_path).resolve().parent, out, generator, blockout, Path(work))
            except ValueError as e: waiting.append(f"{s['id']}: not exported. {e}")
            else: save(path, book)     # After each one: the next may ask for the ending of this one.
    if waiting: sys.exit("\n".join(waiting))


def export_shot(p, s, r, lib, book, base, out, generator, blockout, work):
    """One revision folder. ValueError when the shot has to wait for something; then nothing is written."""
    t, before, styled, flat = timeline_of(p, s), pinned_before(book, s["id"]), "hybrid" in s, has_blockout(s)
    if blockout and not flat: raise ValueError("it has no nodes to draw a blockout from")
    beats = [{**b, "patterns": [pin(lib, x, before) for x in b["patterns"]]} for b in p["beats"] if b["id"] in s["beats"]]
    pins, advice = sorted({x for b in beats for x in b["patterns"]}), plan_lessons(p, lib, generator, [s]) if lib else []
    for x in advice: print(f"{s['id']} lesson: {x}")
    got, note = None, {k: p[k] for k in ("style", "setting") if k in p}
    if styled and not blockout:
        import continuity     # Only here: it reads what was exported before.
        if "previous" in s["hybrid"] and not (out / "manifest.json").is_file(): raise ValueError(f"Export and review {s['hybrid']['previous']} first")
        got = hy.gather(p, s, base, out, hy.rules_of(generator), work, continuity.approved)
    files = {"shot.json": json.dumps({"shot": s, "registry": p["registry"], "look": p["look"], "beats": beats, **note}, indent=2, ensure_ascii=False) + "\n",
             "timeline.json": json.dumps(t, indent=2, ensure_ascii=False) + "\n"}
    if not blockout: files["prompt.txt"] = prompt_of(p, s, generator, got)
    if flat:
        files.update({"passes.md": passes_text(s), "cpp/shot_data.hpp": shot_data(t, p["registry"]),
                      "cpp/sequence.cpp": '#include "flat_shot.hpp"\n#include "shot_data.hpp"\npv::Sequence pv::makeSequence(){\n'
                                          f'    return cine::flat(shot_data(),{cpp(s["camera_sees"])},{cpp(p["look"])});\n}}\n'})
        for f in ("timeline.hpp", "flat_shot.hpp", "overlay.cpp"): files["cpp/" + f] = (SKILL / "cpp" / f).read_text()
    files.update(pf.export_files(p, s))
    if got:
        rules = hy.rules_of(generator)
        if rules.get("negative") != "no": files["negative.txt"] = hy.avoid(p["style"], ["people", "world", "motion", *(["extension"] if got["previous"] else []), "frame"])
        files["handoff.json"] = json.dumps(hy.handoff(p, s, got, generator), indent=2, ensure_ascii=False) + "\n"
    # Files made in the work folder get their final place after the revision is known.
    mark = hashlib.sha256(json.dumps([generator, files], sort_keys=True).replace(json.dumps(str(work.resolve()))[1:-1], "").encode()).hexdigest()[:16]
    row = book["shots"].get(s["id"], {"revisions": {}})
    # A blockout drawn later must not take the place of the revision whose clip is under review.
    current = lambda rev: row if blockout and row.get("current") and not row["revisions"][row["current"]].get("blockout") else row.update(current=rev)
    same = next((k for k, x in row["revisions"].items() if x["hash"] == mark), None)
    if same: current(same); print(f"{s['id']}: unchanged, {same}"); return
    rev = f"r{len(row['revisions']) + 1:03d}"
    folder = out / s["id"] / rev
    files["validation.json"] = json.dumps({"plan": {"errors": [], "warnings": [w for w in r.warnings if f"shots[{s['id']}]" in w or not w.startswith("shots[")]}}, indent=2, ensure_ascii=False) + "\n"
    if styled:
        made = [Path(x["path"]) for x in (got or {"inputs": []})["inputs"] if work.resolve() in Path(x["path"]).parents]
        for x in (got or {"inputs": []})["inputs"]:
            if Path(x["path"]) in made: x["path"] = str(folder.resolve() / Path(x["path"]).name)
        if got: files["handoff.json"] = json.dumps(hy.handoff(p, s, got, generator), indent=2, ensure_ascii=False) + "\n"
        job = hy.video_job(p, s, got, rules, folder.resolve(), "performance/dialogue.srt" if "performance/dialogue.srt" in files else None) if got and "job" in rules else None
        hy.publish(folder.resolve(), files, job, made)
    else:
        job = None
        for name, text in files.items(): (folder / name).parent.mkdir(parents=True, exist_ok=True); (folder / name).write_text(text)
    outputs = {n: {"state": "exported"} for n in ("shot.json", "timeline.json", "prompt.txt", "passes.md", "validation.json", "handoff.json") if n in files}
    if flat: outputs["cpp/"] = {"state": "exported"}
    if job: outputs["job.json"] = {"state": "exported"}
    if any(n.startswith("performance/") for n in files): outputs["performance/"] = {"state": "exported"}
    later = () if not flat else ("conditioning.mp4", "composite.mov", "review.mp4", "with-graphics.mp4") if s["camera"]["mode"] == "locked" else ("composite.mov",)
    outputs.update({n: {"state": "planned"} for n in later})
    if not blockout: outputs["generated video"] = {"state": "planned"}
    row["revisions"][rev] = {"hash": mark, "generator": generator, "adapter_version": adapter_version(generator, styled), "fps": p["fps"], "patterns": pins,
                             "why": {b["id"]: b["pattern_reason"] for b in beats}, "lessons": advice, "outputs": outputs, "reviews": [], **({"blockout": True} if blockout else {})}
    book["shots"][s["id"]] = row; current(rev)
    print(f"{s['id']}: {folder}")
    if got:
        print(f"    route {s['hybrid']['route']}: {s['hybrid']['why']}")
        for x in got["inputs"]: print(f"    {x.get('slot', 'timing only')}: {x['role']} {x['path']}")
        for x in got["unknown"]: print(f"    not known: {x}")
        print("    Prepared only. Nothing was sent.")


def seek_check(exe, t):
    """Playing through, jumping about, and the Python evaluator must agree."""
    # At the keys all curves agree, so also look a third of the way between them.
    between = {a[0] + (b[0] - a[0]) // 3 for x in t["tracks"] for a, b in zip(x["keys"], x["keys"][1:])}
    want = sorted({0, t["frames"] - 1, t["frames"] // 2} | {k[0] for x in t["tracks"] for k in x["keys"]} | between)
    ask = lambda frames: [x.split("\t") for x in sp.check_output([exe, "dump", ",".join(map(str, frames))], text=True).splitlines()]
    played = {(a, b): c for a, b, c in ask(range(t["frames"])) if int(a) in want}
    jumped = {(a, b): c for f in reversed(want) for a, b, c in ask([f])}
    faults = [f"{k}: played {played[k]}, jumped {jumped.get(k)}" for k in played if played[k] != jumped.get(k)]
    for k in t["tracks"]:
        for f in want:
            v, c = value_at(k, f), played[str(f), f"{k['target']}.{k['property']}"]
            if isinstance(v, bool): ok = c == str(v).lower()
            elif isinstance(v, str): ok = c == v
            else: ok = all(abs(float(x) - y) < 1e-6 for x, y in zip(c.split(","), v if isinstance(v, list) else [v]))
            if not ok: faults.append(f"frame {f} {k['target']}.{k['property']}: C++ {c}, Python {v}")
    return {"frames": want, "tracks": len(t["tracks"]), "faults": faults}


def locate(folder):
    folder = Path(folder).resolve()
    path = folder.parent.parent / "manifest.json"
    if not (folder / "timeline.json").is_file() or not path.is_file(): sys.exit(f"{folder} is not a revision made by cine.py export")
    book = load(path)
    return folder, path, book, book["shots"][folder.parent.name]["revisions"][folder.name]


def render(folder, size, dashboard):
    folder, path, book, row = locate(folder)
    t, code = load(folder / "timeline.json"), folder / "cpp"
    if not code.is_dir(): sys.exit(f"{folder} has no blockout: the shot has no nodes")
    w, h = size or t["canvas"]
    rate = f"{t['fps'][0]}/{t['fps'][1]}"
    if t["fps"][1] != 1: sys.exit("The dashboard needs a whole number of frames per second")
    flat = t["camera"]["mode"] == "locked"
    with tempfile.TemporaryDirectory(prefix="cine-") as tmp:
        tmp = Path(tmp); exe = tmp / "overlay"
        sp.run(["clang++", "-std=c++17", "-O2", "-I", code, code / "overlay.cpp", "-framework", "CoreGraphics", "-framework", "CoreText", "-framework", "CoreFoundation", "-o", exe], check=True)
        seek = seek_check(exe, t)

        def overlay(kind, args):
            with sp.Popen([exe, kind, str(w), str(h)], stdout=sp.PIPE) as c:
                sp.run(FF + ["-f", "rawvideo", "-pixel_format", "rgba", "-video_size", f"{w}x{h}", "-framerate", rate, "-i", "pipe:0", *args], stdin=c.stdout, check=True)
                c.stdout.close()
            if c.returncode: sys.exit("The overlay program failed")
        overlay("composite", ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", folder / "composite.mov"])
        made = ["composite.mov"]
        if flat:
            if not (dashboard / "previz").is_file(): sys.exit(f"No Previz Dashboard at {dashboard}. The composite was made; the blockout was not.")
            # The dashboard's own command, run in a throw-away copy so that nothing is added to the real one.
            desk = tmp / "desk"; desk.mkdir()
            shutil.copy2(dashboard / "previz", desk); shutil.copytree(dashboard / "engine", desk / "engine")
            scene = desk / "projects" / "shot"; scene.mkdir(parents=True)
            for f in ("sequence.cpp", "timeline.hpp", "flat_shot.hpp", "shot_data.hpp"): shutil.copy(code / f, scene)
            sp.run([sys.executable, desk / "previz", "render", "shot", "--size", f"{w}x{h}"], check=True, stdout=sp.DEVNULL)
            shutil.copy(desk / "renders" / "shot" / "v001" / "reference.mp4", folder / "conditioning.mp4")
            code264 = ["-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
            for kind, name in (("review", "review.mp4"), ("composite", "with-graphics.mp4")):
                overlay(kind, ["-i", folder / "conditioning.mp4", "-filter_complex", "[1][0]overlay=format=auto", *code264, folder / name])
            made += ["conditioning.mp4", "review.mp4", "with-graphics.mp4"]
    count = {n: int(sp.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "default=nk=1:nw=1", folder / n], text=True).split()[0]) for n in made}
    wrong = {k: v for k, v in count.items() if v != t["frames"]}
    save(folder / "validation.json", {**load(folder / "validation.json"), "seek": seek, "frame_counts": count, "size": [w, h]})
    if seek["faults"] or wrong: sys.exit(f"Check failed: {seek['faults']} {wrong}")
    for n in made: row["outputs"][n] = {"state": "rendered"}
    save(path, book)
    print(f"{folder}: {', '.join(made)}; {t['frames']} frames each; {seek['tracks']} tracks agree at frames {seek['frames']}")
    if not flat: print("The camera moves, so only the graphics were drawn. Stage the shot with the skill previz-blockout.")


def review(folder, file):
    folder, path, book, row = locate(folder)
    data, r = load(file), Report()
    if shape_ok(data, "review.schema.json", r):
        if data["shot"] != folder.parent.name: r.error("review.shot", f"is {data['shot']!r}, the folder is {folder.parent.name!r}")
        if data["revision"] != folder.name: r.error("review.revision", f"is {data['revision']!r}, the folder is {folder.name!r}")
    if not r.show("review"): sys.exit(1)
    if data not in row["reviews"]: row["reviews"].append(data)
    for x in row["outputs"].values():
        if x["state"] == "rendered": x["state"] = "reviewed"
    save(path, book)


def check(path, flag=None, generator=None):
    r, data = Report(), load(path)
    if not isinstance(data, dict): sys.exit("Expected a JSON object")
    if "study" in data:
        r = lb.ingest(open_library(flag), data)[0]
    elif "shots" in data and "registry" in data:
        lib = open_library(flag) if any(b.get("patterns") for b in data.get("beats", [])) else None
        check_plan(data, r, lib, book_beside(path))
        if lib and not r.errors:
            for x in plan_lessons(data, lib, generator): print("lesson ", x)
    elif "nodes" in data: check_timeline(data, r)
    elif "observations" in data: check_study(data, r)
    elif "lacks" in data: lb.check_ability(open_library(flag), data, r)
    elif "triggers" in data: check_pattern(data, r, open_library(flag).studies)
    elif "attempt_id" in data: r = lb.record_attempt(open_library(flag), data)[0]
    elif "action" in data: shape_ok(data, "change.schema.json", r)
    elif "attempt" in data: r = lb.record_review(open_library(flag), data)[0]
    elif "findings" in data: shape_ok(data, "review.schema.json", r)
    else: sys.exit("Not a plan, timeline, study, pattern, ability, ingest bundle, attempt, change or review")
    return r.show(Path(path).name)


# ---------- the library

def beat_query(path, beat, words):
    """What a beat of a plan asks for: its words, and the limits of the shot that shows it."""
    p = load(path); b = next((x for x in p["beats"] if x["id"] == beat), None)
    if not b: sys.exit(f"No beat {beat!r}. Beats: {', '.join(x['id'] for x in p['beats'])}")
    q, shot = {"project": p["film"]}, next((s for s in p["shots"] if beat in s["beats"]), None)
    said = [b["objective"], b["obstacle"], b["information_change"], b["audience"], *(y for x in b["emotions"].values() for y in x)]
    if shot:
        q.update(cast=sum(p["registry"].get(c, {}).get("kind") == "character" for c in shot["cast"]), seconds=float(shot["frames"] / Fraction(*p["fps"])), camera=shot["camera"]["mode"])
    return words or b.get("needs") or sorted({w for x in said for w in lb.words_of(x)}), q


def show_find(x):
    if x["note"]: print("warning", x["note"])
    for t in x["direct"]: print(t)
    for c in x["chosen"]:
        n = c["outcomes"]
        print(f"{c['ref']} ({c['origin']}{', candidate' if c['status'] == 'candidate' else ''})  {c['path']}\n    {c['summary']}\n    fits: {', '.join(c['why'])}\n    must keep: {c['keep']}")
        if c["variation"]: print(f"    try: {c['variation']}")
        if n: print(f"    record: {n['worked']} worked, {n['mixed']} mixed, {n['failed']} failed of {n['counted']} judged" + (f"; moves its rank by {c['record']:+g}" if c["record"] else "; does not move its rank"))
        if c["challenged"]: print("    challenged: see `against` and `conflicts` in the card")
        if c["related"]: print(f"    related: {', '.join(c['related'])}")
    for t in x["left_out"]: print("left out:", t)
    for t in x["lessons"]: print("lesson:", lb.lesson_text(t))
    if not x["chosen"]: print("No pattern fits. Stage it freshly, and mark the idea as unverified. Known triggers:", ", ".join(x["known"][:40]))


def show_waiting(lib, study=None):
    """What to ask the owner, in words that can be passed on."""
    rows = lb.waiting(lib, study)
    for x in rows: print(f"NEW {x['id']} ({x['kind']})\n    what: {x['what']}\n    seen: {x['seen']}\n    would go into: {x['where']}")
    asks = [(i, x) for i, x in lib.heads("proposals").items() if x["state"] == "open"] if not study else []
    for i, x in asks: print(f"CHANGE {i}: {x['change']['why']}\n    answer with: cine.py change {i} --write --approved \"THEIR WORDS\"")
    if rows: print("Nothing above is in use. Show it to the owner, ask, then: cine.py decide --yes ID ... --no ID ... --write --approved \"THEIR WORDS\"")
    elif not asks: print("Nothing waits for the owner.")


def show_abilities(lib):
    """What the skill can do, read from the code itself, and what it cannot do yet."""
    print("can draw: " + "; ".join(f"{k} ({', '.join(v)})" for k, v in PROPERTIES.items()) + f"\ncurves: {', '.join(CURVES)}\nmotion cards: {', '.join(motion_cards())}")
    for name, text in (("proposed", "missing, waiting for the owner"), ("approved", "missing, approved, to be built"), ("built", "built"), ("declined", "declined, do not ask again")):
        some = [a for a in lib.abilities.values() if a["state"] == name]
        if some: print(f"{text}:")
        for a in some: print(f"  {a['id']} ({a['kind']}, {a['proposal']['size']}): {a['title']}. Studies: {len({e['source'] for e in a['seen']} & set(lib.studies))}")


def show_catalog(lib, asked, kind, cast):
    if asked or cast is not None:
        rows = ct.look(lib, asked, kind, cast)
        for x in rows:
            print(f"{x['kind']} {x['id']}{' (' + x['status'] + ')' if x['status'] else ''}: {x['about']}\n    found by: {', '.join(x['why']) or f'cast {cast}'}\n    labels: {x['labels']}")
            for m in x["moments"]: print(f"    {m}")
        print(f"{len(rows)} found." if rows else "Nothing in the catalog has all of this. Words: cine.py words"); return
    under, casts, thin, bare = ct.shelves(lib)
    show_one = lambda v: ", ".join(i + {"patterns": "", "studies": " (study)", "abilities": " (missing ability)"}[k] for k, i in v if kind in (None, k))
    for g, b in under.items():
        print(f"{g}:")
        for w, v in b.items():
            if show_one(v): print(f"  {w}: {show_one(v)}")
    print("cast:")
    for n, v in sorted(casts.items()):
        if show_one(v): print(f"  {n}: {show_one(v)}")
    print("thin, no active pattern:")
    for g, v in thin.items(): print(f"  {g}: {', '.join(v) or 'none'}")
    for k, i, lack in bare: print(f"not fully catalogued: {ct.KINDS[k]} {i}: {'; '.join(lack)}")


def show_words(lib):
    for g, b in ct.words(lib)["groups"].items():
        print(f"{g}: {b['about']}")
        for w, e in b["words"].items(): print(f"  {w}" + (f" (also {', '.join(e['also'])})" if e.get("also") else "") + (f" [{e['state']}]" if "state" in e else ""))


def show(lib, what):
    """Everything about one thing: a library, a pattern (with @N an old revision), study, attempt, review, or an exported shot."""
    if what is None:
        n = {k: sum(lb.state(c) == k for c in lib.cards.values()) for k in (*lb.STATES, "unknown")}
        print(f"{lib.root}{'  SANDBOX: test data only' if lib.sandbox else ''}\nstate {lib.token}, layout {lib.config.get('format', 1)}\npatterns: {', '.join(f'{v} {k}' for k, v in n.items() if v) or 'none'}\n"
              f"studies: {len(lib.studies)}, attempts: {len(lib.attempts)}, reviews: {len(lib.heads('reviews'))}, missing abilities: {sum(a['state'] in ('proposed', 'approved') for a in lib.abilities.values())}\n"
              f"waiting for the owner: {len(lb.waiting(lib))} (cine.py waiting)")
        for i, x in lib.heads("proposals").items():
            if x["state"] == "open": print(f"open proposal {i}: {x['change']['why']}")
        return
    if (Path(what) / "shot.json").is_file(): return show_shot(lib, Path(what))
    i, n = split_ref(what)
    if i in lib.cards:
        c, head = lib.card(what), lib.cards[i]
        if not c: sys.exit(f"No revision {n} of {i}. Kept: {', '.join(map(str, lib.past('patterns', i)))}")
        print(f"{lb.ref(c)}: {c['summary']}\nstatus today: {lb.state(head)}, newest revision @{lb.rev(head)}")
        if lb.state(head) not in ("active", "candidate"): print(lb.gone(lib, i))
        print("\n".join(f"{k}: {c[k] if isinstance(c[k], str) else json.dumps(c[k], ensure_ascii=False)}" for k in (*lb.GUIDANCE[1:], "conflicts", "related") if c.get(k)))
        print("labels:", ct.text_labels(lib, "patterns", c))
        print("evidence:" + ("" if c["evidence"] else f" none ({c['origin']})"))
        for e in c["evidence"]: print(f"  {e['source']} {e['range_s']} s, {e['mode']}" + (", AGAINST" if e.get("supports") == "against" else "") + (f": {e['note']}" if e.get("note") else ""))
        total, rows = lb.summary(lib, lib.canonical(i))
        print_total(total); print_rows(rows)
        for x in lb.lessons(lib, [lib.canonical(i)], limit=99): print("lesson:", lb.lesson_text(x))
        print("history:")
        for e in head.get("lifecycle", []): print(f"  {e['at']} {e['by']}: {e.get('from', 'new')} > {e['to']}: {e['why']}")
        for line in lib.files.get("changes.jsonl", "").splitlines():
            e = json.loads(line); hit = [a for a in e["affected"] if a.startswith(f"pattern:{i}@")]
            if hit: print(f"  {e['at']} {e['by']} {e['action']} {', '.join(hit)}: {e['why']}. Undo: {e['recover']}")
    elif i in lib.studies:
        s = lib.studies[i]; seen, left, end = lb.coverage(s)
        print(f"study {i}@{lb.rev(s)}: {s['source']['locator']} ({lb.who(s, lib.project)})")
        print(f"title: {s['source'].get('title', 'none')}\nlabels: {ct.text_labels(lib, 'studies', s)}")
        for v in lb.viewings(s): print(f"  {v['id']}: {v['access']['mode']}, times {v['access']['timestamps']}, {sum(o.get('viewing', 'v1') == v['id'] for o in s['observations'])} observations")
        print(f"reviewed: {seen}\nstill open: {left or 'nothing'}" + ("" if end else ", and the length is unknown"))
        for x in s.get("superseded", []): print(f"corrected by {x['by_viewing']}: {x['part']} {x['record'].get('id')}")
        print("patterns:", ", ".join(k for k, c in lib.cards.items() if any(e["source"] == i for e in c["evidence"])) or "none")
    elif i in lib.abilities: print(json.dumps(lib.past("abilities", i).get(n) if n else lib.abilities[i], indent=2, ensure_ascii=False))
    elif i in lib.attempts:
        x = lb.results(lib)[i]; print(json.dumps(x["attempt"], indent=2, ensure_ascii=False)); print(f"effective verdict: {x['verdict']}" + (f"; not counted: {x['skip']}" if x["skip"] else ""))
        for f in x["findings"]: print(f"  {f['dimension']}: {f['result']}, {f['scope']}{' ' + f['pattern_ref'] if f.get('pattern_ref') else ''} ({f['review']}, {f['by']}): {f.get('observed', '')}")
        for v in sorted((v for v in lib.heads("reviews").values() if v["attempt"] == i), key=lambda v: (v["id"], v["revision"])): print(f"review {v['id']}@{v['revision']} by {v['reviewer']}: {v['verdict']}")
    elif any(v["id"] == i for v in lib.heads("reviews").values()):
        print(json.dumps([v for v in lib.heads("reviews").values() if v["id"] == i and n in (None, v["revision"])], indent=2, ensure_ascii=False))
    else: sys.exit(f"Nothing here is called {what!r}")


def show_shot(lib, folder):
    folder, _, book, row = locate(folder)
    print(f"{book['film']}/{folder.parent.name}@{int(folder.name[1:])}: made for {row['generator']}, adapter {row.get('adapter_version', 'unknown')}")
    for x in row.get("patterns", []):
        i, c = split_ref(x)[0], lib.card(x)
        print(f"  {x}: {c['summary'] if c else 'MISSING from the library'}")
        if c and lb.state(lib.cards[i]) != "active": print(f"    today: {lb.gone(lib, i) if lb.state(lib.cards[i]) != 'candidate' else 'candidate'}")
        elif c and lb.rev(lib.cards[i]) != lb.rev(c): print(f"    today: @{lb.rev(lib.cards[i])}")
    for x in row.get("lessons", []): print("  lesson at the time:", x)
    for k, a in lib.attempts.items():
        if a["shot_ref"] == f"{book['film']}/{folder.parent.name}@{int(folder.name[1:])}": print(f"  attempt {k}: {a['execution']}, {lb.results(lib)[k]['verdict']}")


def print_total(t):
    out = ", ".join(f"{v} {k}" for k, v in t["excluded"].items())
    print(f"outcomes: {t['used']} attempts used it, {t['reviews']} reviews. Judged for the pattern itself: {t['counted']} ({t['worked']} worked, {t['mixed']} mixed, {t['failed']} failed). "
          f"Nothing said about it: {t['unattributed']}. Disputed: {t['disputed']}. Not counted: {out or 'none'}")


def print_rows(rows):
    for (p, model, project), x in sorted(rows.items()): print(f"  {p} | {model} | {project}: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(x.items())))


def outcomes(lib, card, model, project):
    res = {k: x for k, x in lb.results(lib).items() if (not model or lb.same_model(x["attempt"], model)) and (not project or x["attempt"]["shot_ref"].split("/")[0] == project)}
    if lib.sandbox: print("SANDBOX: test data only")
    for i in [lib.canonical(card)] if card else [k for k in lib.cards if lib.canonical(k) == k]:
        total, rows = lb.summary(lib, i, res)
        if total["used"] or card: print(i); print_total(total); print_rows(rows)
    for x in lb.recurring(lib, res): print("comes back:", x)
    if not res: print("No attempts recorded" + (" for this choice" if model or project else "") + ".")


def attempt_of(folder, i, execution, output, version):
    """An attempt record from an exported shot, with everything that is known and nothing that is not."""
    folder, _, book, row = locate(folder)
    g, name = load(SKILL / "adapters" / "generators.json")[row["generator"]], f"{book['film']}/{folder.parent.name}@{int(folder.name[1:])}"
    mark = lambda f: f"{name}/{f} sha256:{hashlib.sha256((folder / f).read_bytes()).hexdigest()[:16]}"
    t = load(folder / "timeline.json")
    out = {"version": 1, "attempt_id": i, "shot_ref": name, "patterns": row.get("patterns", []), "stage": "generated", **({"prompt_ref": mark("prompt.txt")} if (folder / "prompt.txt").is_file() else {}), "seconds": t["frames"] * t["fps"][1] / t["fps"][0], "execution": execution,
           "generator": {"model": g.get("model", row["generator"]), "adapter": row["generator"], "adapter_version": row.get("adapter_version", "unknown"), **({"version": version} if version else {})}}
    if (folder / "conditioning.mp4").is_file(): out["conditioning_ref"] = mark("conditioning.mp4")
    if output: out["output_ref"] = output
    return out


def done(lib, o, action, why, **more):
    """Write, or say what would be written."""
    if o.expect and o.expect != lib.token: raise Refused(f"The library is in state {lib.token}, not {o.expect}. Look again before writing")
    lib.validate()
    if not o.write: print(f"Dry run, nothing written. Add --write to keep this (--expect {lib.token} makes sure it is still the same library).")
    else: print("Written." if lib.commit(action, why, o.by, **more) else "Nothing new.")


def apply_change(o, d, flag):
    lib = open_library(flag); name = None
    if "change" in d: name, d = d["id"], d["change"]
    log, established = lb.change(lib, d, o.by)
    for x in log: print(x)
    if log == ["unchanged"]: return
    if o.write and established and not o.approved:
        lib = open_library(flag)
        if name: raise Refused("This proposal still needs the owner's yes: --approved \"THEIR WORDS\"")
        for k in ("card", "keep", "drop"):
            if k in d: d = {**d, k: lb.ref(lib.cards[split_ref(d[k])[0]])}
        base = f"{d['action']}-{split_ref(d.get('card') or d['keep'])[0]}"; name = next(x for n in range(1, 999) if (x := f"{base}-{n}") not in lib.heads("proposals"))
        lib.put(f"proposals/{name}.json", {"id": name, "state": "open", "change": d}); lib.commit("propose", d["why"], o.by)
        print(f"Kept as proposal {name}; the cards are unchanged. This changes established guidance, so it needs the owner's yes:\n    cine.py change {name} --write --approved \"THEIR WORDS\""); return
    if name: lib.put(f"proposals/{name}.json", {**lib.data[f"proposals/{name}.json"], "state": "applied"})
    done(lib, o, d["action"], d["why"], approved=o.approved)


def replan(path, shot_id, take, write, flag):
    """Compare the pinned revisions of a shot with today's library. With write, change the plan; export then makes a new shot revision."""
    p, lib, book = load(path), open_library(flag), book_beside(path)
    s = next((x for x in p["shots"] if x["id"] == shot_id), None)
    if not s: sys.exit(f"No shot {shot_id!r}. Shots: {', '.join(x['id'] for x in p['shots'])}")
    before, changed = pinned_before(book, shot_id), False
    for b in p["beats"]:
        if b["id"] not in s["beats"]: continue
        for n, x in enumerate(b["patterns"]):
            i, was = split_ref(x)[0], pin(lib, x, before); chain, to = lib.successor(i)
            if not was or not lib.card(was): print(f"{b['id']}: {x} is not in the library. Choose with: cine.py find"); continue
            if not to: print(f"{b['id']}: {was} stays. {lb.gone(lib, i)}" if lb.state(lib.cards[i]) != "candidate" else f"{b['id']}: {was} is a candidate"); continue
            _, q = beat_query(path, b["id"], ["x"]); row = next(r for r in lb.index_rows(lib) if r["id"] == to); no = lb.unmet(row, q)
            new = lb.ref(lib.cards[to])
            if new == was: print(f"{b['id']}: {was} is current"); b["patterns"][n] = was; continue
            print(f"{b['id']}: {was} > {new}")
            a, c = lib.card(was), lib.cards[to]
            for k in lb.GUIDANCE:
                if a.get(k) != c.get(k): print(f"    {k}: {json.dumps(a.get(k), ensure_ascii=False)} > {json.dumps(c.get(k), ensure_ascii=False)}")
            if no: print(f"    does not fit this shot: {', '.join(no)}. Left alone"); continue
            if to != lib.canonical(i) and not take: print("    this is another pattern. Add --take-successor to use it"); continue
            b["patterns"][n] = new; changed = True
            also = [x["id"] for x in p["shots"] if b["id"] in x["beats"] and x["id"] != shot_id]
            if also: print(f"    the beat is also shown by {', '.join(also)}")
    if not changed: print("Nothing to replan."); return
    if not write: print("Dry run. Add --write to change the plan."); return
    save(Path(path), p); print(f"Plan changed. The old shot revision stays. Next: cine.py export {path} --shot {shot_id}")


def styled(o, flag):
    """The commands of styles/: assets, pictures and starting frames. They prepare files; nothing is sent."""
    if o.do == "asset":
        if o.action == "find":
            rows = al.find(o.what, o.kind)
            for a in rows: print(f"{a['id']}@{a['revision']} ({a['kind']}{', of ' + a['of'] if 'of' in a else ''}) {a['name']}: {a['about']}")
            print(f"{len(rows)} in {al.root()}")
        elif len(o.what) != 1: sys.exit("Give one ID@N or one draft file")
        elif o.action == "show": print(json.dumps(al.resolve(o.what[0]), indent=2, ensure_ascii=False))
        elif o.action == "check":
            d, files, old, notes = al.check(o.what[0])
            for x in notes: print("note:", x)
            print(f"{d['id']}: ready to be shown to the owner, {len(files)} pictures" + (f", after @{old['revision']}" if old else ""))
        else:
            a, notes = al.approve(o.what[0], o.approved, o.write)
            for x in notes: print("note:", x)
            print(f"{a['id']}@{a['revision']}" + (" is in the library. Older revisions stay as they are." if o.write else ": dry run, nothing written. Add --write"))
        return
    if o.do == "picture" and not o.request: print("\n".join(f"{k}: fill in {', '.join(hy.fields(k)) or 'nothing'}" for k in hy.tasks())); return
    if o.do == "picture":
        if not o.o: sys.exit("Say where: -o FOLDER, which must be new")
        note = hy.picture(o.request, o.o, o.generator)
    if o.do == "correct": print(hy.correction(o.kind, dict(x.split("=", 1) for x in o.values if "=" in x), o.keep)); return
    if o.do in ("composite", "frame"):
        if o.do == "frame" and not o.look: print("Look at the picture and answer each with \"yes\" or \"not needed: WHY\":\n" + json.dumps(hy.LOOK, indent=2)); return
        p, r = load(o.plan), Report(); check_plan(p, r, open_library(flag) if any(b.get("patterns") for b in p.get("beats", [])) else None, book_beside(o.plan))
        s = next((x for x in p.get("shots", []) if x["id"] == o.shot), None)
        if not s or "hybrid" not in s: sys.exit(f"No shot {o.shot!r} with hybrid in this plan")
        mine = [e for e in r.errors if not e.startswith("shots[") or e.startswith(f"shots[{o.shot}]")]
        if mine: sys.exit("\n".join(mine))
        if o.do == "composite": note = hy.composite(o.plan, p, s, o.kind, o.o, o.generator)
        else:
            if not o.file: sys.exit("Give the picture")
            row = hy.approve_frame(o.plan, p, s, o.kind, o.file, load(o.look), o.approved, o.write)
            print(f"{s['id']} {o.kind}: {row['file']}" + (" approved" if o.write else ": dry run, nothing written. Add --write")); return
    print(o.o.resolve())
    for x in note["inputs"]: print(f"    {x['slot']}: {x['role']} {x['path']}")
    for x in note["unknown"]: print(f"    not known: {x}")
    print("    Prepared only. Nothing was sent.")


def main():
    top = argparse.ArgumentParser(description=__doc__)
    top.add_argument("--library", metavar="FOLDER", help="default: $CINEMATIC_LIBRARY, then the nearest folder cinematic-library")
    sub = top.add_subparsers(dest="do", required=True)
    new = lambda name, text: sub.add_parser(name, help=text)
    def writes(a):
        a.add_argument("--write", action="store_true", help="really do it; without this it is a dry run"); a.add_argument("--by", default="agent", help="who does this"); a.add_argument("--expect", metavar="STATE", help="refuse if the library is in another state")
    a = new("check", "check any file of this skill"); a.add_argument("files", nargs="+"); a.add_argument("--generator", help="also show lessons about this video model")
    a = new("find", "patterns for a feeling, a need or a beat of a plan"); a.add_argument("words", nargs="*"); a.add_argument("--plan"); a.add_argument("--beat")
    a.add_argument("--cast", type=int); a.add_argument("--seconds", type=float); a.add_argument("--camera"); a.add_argument("--graphics", choices=["none", "optional", "required"]); a.add_argument("--setting")
    a.add_argument("--editor", choices=["previz-dashboard"], help="leave out cards this editor cannot stage"); a.add_argument("--prefer", nargs="+", default=[], help="wishes, not limits")
    a.add_argument("--model", help="the video model, for its lessons and results"); a.add_argument("--project"); a.add_argument("--explore", action="store_true", help="also offer candidates"); a.add_argument("--limit", type=int); a.add_argument("--json", action="store_true")
    a = new("probe", "measure a video and make labelled picture sheets")
    a.add_argument("video"); a.add_argument("-o", type=Path, required=True); a.add_argument("--every", type=float, default=.5, help="seconds between samples")
    a.add_argument("--range", type=float, nargs=2); a.add_argument("--threshold", type=float, default=.1, help="how big a change counts as a possible cut")
    a = new("ingest", "add a study and its patterns"); a.add_argument("bundle"); writes(a)
    a = new("waiting", "new things that wait for the owner's yes or no"); a.add_argument("study", nargs="?", help="only what came from this study")
    a = new("decide", "record the owner's answer"); a.add_argument("--yes", nargs="+", default=[], metavar="ID"); a.add_argument("--no", nargs="+", default=[], metavar="ID"); a.add_argument("--approved", metavar="WORDS", help="what the owner said"); writes(a)
    a = new("catalog", "browse everything by label; with words, all kinds of records that have them"); a.add_argument("words", nargs="*"); a.add_argument("--kind", choices=list(ct.KINDS)); a.add_argument("--cast", type=int)
    a = new("words", "the agreed words; with GROUP WORD, propose one"); a.add_argument("group", nargs="?", choices=ct.GROUPS); a.add_argument("word", nargs="?"); a.add_argument("--also", nargs="+", default=[], help="similar words"); a.add_argument("--drop", action="store_true", help="take the word out"); a.add_argument("--approved", metavar="WORDS", help="what the owner said"); writes(a)
    a = new("label", "set labels: ID feeling=dread,worry setting=forest cast=2, or a FILE with many"); a.add_argument("what"); a.add_argument("labels", nargs="*"); a.add_argument("--title", help="for a study"); a.add_argument("--approved", metavar="WORDS"); writes(a)
    a = new("abilities", "what this skill can draw, and the list of what it cannot do yet; FILE adds one"); a.add_argument("file", nargs="?"); writes(a)
    a = new("built", "mark an approved ability as built"); a.add_argument("ability"); a.add_argument("files", nargs="+", help="the files that do it, from the skill's folder"); writes(a)
    a = new("show", "one pattern, study, ability, attempt, review or exported shot; without a name, the library"); a.add_argument("what", nargs="?")
    a = new("compare", "how alike two patterns are"); a.add_argument("a"); a.add_argument("b")
    a = new("attempt", "record one try at a shot, from a file or an exported shot folder"); a.add_argument("source"); a.add_argument("--id"); a.add_argument("--execution", default="planned", choices=["planned", "rendered", "failed", "cancelled"]); a.add_argument("--output"); a.add_argument("--model-version"); writes(a)
    a = new("review", "FILE: judge an attempt, or correct a judgement. FOLDER FILE: findings on an exported blockout"); a.add_argument("paths", nargs="+"); writes(a)
    a = new("outcomes", "compare results across attempts, revisions and models"); a.add_argument("card", nargs="?"); a.add_argument("--model"); a.add_argument("--project")
    a = new("change", "edit, merge, split or restore cards from a change file or a kept proposal"); a.add_argument("file"); a.add_argument("--approved", metavar="WORDS", help="what the owner said"); writes(a)
    a = new("status", "make a card active, candidate, deprecated or obsolete"); a.add_argument("card"); a.add_argument("to", choices=lb.STATES); a.add_argument("--why", required=True); a.add_argument("--replaced-by"); a.add_argument("--why-it-fits"); a.add_argument("--approved", metavar="WORDS"); writes(a)
    a = new("replan", "compare the pinned patterns of a shot with today's, and move the plan to them"); a.add_argument("plan"); a.add_argument("--shot", required=True); a.add_argument("--take-successor", action="store_true"); a.add_argument("--write", action="store_true")
    a = new("restore", "CARD@N, or a backup zip"); a.add_argument("what"); a.add_argument("--why", required=True); a.add_argument("--approved", metavar="WORDS"); writes(a)
    a = new("backup", "zip the library and read it back"); a.add_argument("--to", type=Path)
    a = new("init", "make a new library"); a.add_argument("folder", type=Path); a.add_argument("--empty", action="store_true", help="without the starter cards"); a.add_argument("--sandbox", action="store_true", help="for test data")
    a = new("migrate", "bring a library to the present layout, here or as a copy in a new folder"); a.add_argument("--to", type=Path); writes(a)
    a = new("audit", "look for damage; changes nothing"); a.add_argument("--json", action="store_true")
    new("index", "take in edits made by hand, then write the index again")
    a = new("eval", "values of a timeline at frames"); a.add_argument("timeline"); a.add_argument("frames", help="such as 0,24,95")
    a = new("export", "plan to one folder per shot revision"); a.add_argument("plan"); a.add_argument("--shot"); a.add_argument("-o", type=Path, help="default: shots/ beside the plan")
    a.add_argument("--generator", default="generic"); a.add_argument("--blockout", action="store_true", help="only what is needed to draw the guide, before a prompt and inputs exist")
    a = new("asset", "the personal library of approved actors, outfits, places and props"); a.add_argument("action", choices=["find", "show", "check", "approve"]); a.add_argument("what", nargs="*", help="words, ID@N or a draft file")
    a.add_argument("--kind", choices=al.KINDS); a.add_argument("--approved", metavar="WORDS", help="what the owner said"); a.add_argument("--write", action="store_true", help="really do it; without this it is a dry run")
    a = new("picture", "prepare one picture job from a request file; without a file, the tasks"); a.add_argument("request", nargs="?"); a.add_argument("-o", type=Path, help="a new folder"); a.add_argument("--generator", default="generic")
    a = new("composite", "prepare the picture a shot starts or ends on"); a.add_argument("plan"); a.add_argument("--shot", required=True); a.add_argument("--as", dest="kind", choices=["start", "end"], default="start"); a.add_argument("-o", type=Path, required=True, help="a new folder"); a.add_argument("--generator", default="generic")
    a = new("frame", "approve one exact picture as the start or end of a shot"); a.add_argument("plan"); a.add_argument("file", nargs="?"); a.add_argument("--shot"); a.add_argument("--as", dest="kind", choices=["start", "end"], default="start")
    a.add_argument("--look", help="JSON file with an answer to every point; without it, the points are listed"); a.add_argument("--approved", metavar="WORDS", help="what the owner said"); a.add_argument("--write", action="store_true", help="really do it; without this it is a dry run")
    a = new("correct", "words for one focused repair"); a.add_argument("kind"); a.add_argument("--keep", required=True, help="everything that must stay"); a.add_argument("values", nargs="*", metavar="FIELD=TEXT")
    a = new("render", "draw the passes of one exported revision"); a.add_argument("folder"); a.add_argument("--size", help="WIDTHxHEIGHT"); a.add_argument("--dashboard", type=Path, default=DASHBOARD)
    o = top.parse_args(); flag = o.library
    if o.do == "check": sys.exit(0 if all([check(f, flag, o.generator) for f in o.files]) else 1)
    if o.do == "find":
        words, q = beat_query(o.plan, o.beat, o.words) if o.plan and o.beat else (o.words, {})
        if not words: print("Triggers of the patterns on offer:", ", ".join(lb.find(open_library(flag), ["-"])["known"])); return
        q.update({k: v for k in ("cast", "seconds", "camera", "graphics", "setting", "model", "project") if (v := getattr(o, k)) is not None})
        if o.editor:
            able = load(SKILL / "adapters" / f"{o.editor}.json"); q["editor"] = able["supported"]["node_types"] + able["supported"]["properties"] + able["drawn_by_overlay_instead"]["node_types"] + able["drawn_by_overlay_instead"]["properties"]
        x = lb.find(open_library(flag), words, o.limit, o.prefer, explore=o.explore, **q)
        print(json.dumps(x, indent=2, ensure_ascii=False)) if o.json else show_find(x)
    if o.do == "probe": probe(o.video, o.o, o.every, o.range, o.threshold)
    if o.do == "ingest":
        lib, data = open_library(flag), load(o.bundle)
        if "abilities" not in data:
            text = "abilities: missing. Compare every technique that was seen with `cine.py abilities`, and list what this skill cannot do. If there is nothing, say so with an empty list"
            if o.write: raise Refused(text)
            print("warning", text)
        r, log, same = lb.ingest(lib, data)
        for x in log: print(x)
        print(f"unchanged: {same} records")
        if not r.show("ingest"): sys.exit(1)
        mine = next(i for i, s in lib.studies.items() if lb.who(s, lib.project) == lb.who(data["study"], lib.project))
        if not lib.changed(): print("Nothing new.")
        else: done(lib, o, "ingest", f"study {mine}")
        show_waiting(lib, mine)
    if o.do == "catalog": show_catalog(open_library(flag), o.words, o.kind, o.cast)
    if o.do == "words" and not o.word: show_words(open_library(flag))
    if o.do == "label" or (o.do == "words" and o.word):
        lib, r, log = open_library(flag), Report(), []
        if o.do == "words" and o.drop: ct.decide_word(lib, o.word, False, log); ask = not o.approved
        elif o.do == "words": ask = not ct.add_word(lib, o.group, o.word, o.also, "owner" if o.approved else o.by, log, bool(o.approved))
        else:
            if any("=" not in x for x in o.labels): sys.exit("Give labels as GROUP=WORD,WORD")
            pairs = {g: int(v) if g == "cast" and v.isdigit() else [w.strip() for w in v.split(",") if w.strip()] for g, v in (x.split("=", 1) for x in o.labels)}
            wanted = load(o.what) if Path(o.what).is_file() else {o.what: {**({"labels": pairs} if pairs else {}), **({"title": o.title} if o.title else {})}}
            ask = ct.relabel(lib, wanted, r, log) and not o.approved
        for x in log: print(x)
        if r.errors: r.show(o.do); sys.exit(1)
        if o.write and ask: raise Refused("This changes what an active card or an agreed word means. It needs the owner's yes: --approved \"THEIR WORDS\"")
        if not lib.changed(): print("Nothing new.") if not ask else None
        else: done(lib, o, o.do, f"{o.do} {o.what if o.do == 'label' else o.word}", **({"approved": o.approved} if o.approved else {}))
    if o.do == "waiting": show_waiting(open_library(flag), o.study)
    if o.do == "abilities" and not o.file: show_abilities(open_library(flag))
    if o.do in ("decide", "built") or (o.do == "abilities" and o.file):
        lib, r = open_library(flag), Report()
        if o.do == "decide":
            if not o.yes + o.no: sys.exit("Give --yes ID ... or --no ID ...")
            if o.write and not o.approved: raise Refused("This is the owner's decision: --approved \"THEIR WORDS\"")
            log = lb.decide(lib, o.yes, o.no, o.approved or "not decided yet", o.by)
        elif o.do == "built": log = lb.built(lib, o.ability, o.files, o.by)
        else:
            log, data = [], load(o.file)
            for x in data if isinstance(data, list) else [data]: lb.note_ability(lib, x, r, log)
        for x in log: print(x)
        if r.errors: r.show(o.do); sys.exit(1)
        if not lib.changed(): print("Nothing new.")
        else: done(lib, o, o.do, "; ".join(log), **({"approved": o.approved} if o.do == "decide" else {}))
    if o.do == "show": show(open_library(flag), o.what)
    if o.do == "compare":
        lib = open_library(flag); a, b = (lib.card(x) or sys.exit(f"No pattern {x!r}") for x in (o.a, o.b))
        print(json.dumps(lb.likeness(a, b))); print("Shares of words and equal steps, 0 to 1. A hint only: read both cards. Do they cause the same change by the same means?")
        for k in ("change", "sequence", "invariant", "requires"): print(f"{k}:\n  {a['id']}: {json.dumps(a[k], ensure_ascii=False)}\n  {b['id']}: {json.dumps(b[k], ensure_ascii=False)}")
    if o.do == "attempt" or (o.do == "review" and len(o.paths) == 1):
        lib = open_library(flag)
        if o.do == "review": r, log = lb.record_review(lib, load(o.paths[0]))
        elif Path(o.source).is_dir(): r, log = lb.record_attempt(lib, attempt_of(o.source, o.id or sys.exit("Give the attempt an --id"), o.execution, o.output, o.model_version))
        else: r, log = lb.record_attempt(lib, load(o.source))
        for x in log: print(x)
        if not r.show(o.do): sys.exit(1)
        if not lib.changed(): print("Nothing new.")
        else: done(lib, o, o.do, "; ".join(log))
    elif o.do == "review": review(*o.paths[:2])
    if o.do == "outcomes": outcomes(open_library(flag), o.card, o.model, o.project)
    if o.do == "change":
        lib = open_library(flag); apply_change(o, lib.heads("proposals").get(o.file) or load(o.file), flag)
    if o.do == "status": apply_change(o, {"version": 1, "action": "status", "card": o.card, "status": o.to, "why": o.why, **({"replaced_by": o.replaced_by} if o.replaced_by else {}), **({"why_it_fits": o.why_it_fits} if o.why_it_fits else {})}, flag)
    if o.do == "restore":
        if not Path(o.what).is_file():
            i, n = split_ref(o.what)
            if not n: sys.exit("Give CARD@N or a backup file")
            apply_change(o, {"version": 1, "action": "restore", "card": i, "to": n, "why": o.why}, flag)
        else:
            lib = open_library(flag); log = lb.go_back(lib, lb.unpack(o.what), o.why, o.by)
            for x in log: print(x)
            if not log: print("The library already matches this backup.")
            else:
                if o.write and not o.approved: raise Refused("Restoring a backup changes established guidance. It needs the owner's yes: --approved \"THEIR WORDS\"")
                if o.write: print(f"The present state was kept in {lb.pack(lib)}")
                done(lib, o, "restore", o.why, approved=o.approved, recover="restore the backup made just before")
    if o.do == "replan": replan(o.plan, o.shot, o.take_successor, o.write, flag)
    if o.do == "backup": print(lb.pack(open_library(flag), o.to))
    if o.do == "init": print(f"{lb.init(o.folder, o.sandbox, not o.empty)[0].root}: new library" + (", SANDBOX for test data" if o.sandbox else ""))
    if o.do == "migrate":
        lib = open_library(flag)
        if o.to:
            log = lb.upgrade(lb.Library(lib.root), o.by)
            for x in log: print(x)
            if not o.write: print(f"Dry run. Would write a copy to {o.to.resolve()}; {lib.root} stays as it is.")
            else:
                if o.to.exists() and any(o.to.iterdir()): raise Refused(f"{o.to} is not empty")
                made = lb.create(o.to.resolve(), lib.base, False, o.by, "migrate", f"copied from {lib.root}")[0]; print(f"Written to {made.root}. {lib.root} was not changed.")
        else:
            log = lb.upgrade(lib, o.by)
            for x in log: print(x)
            if not lib.changed(): print("Nothing to migrate.")
            else:
                if o.write: print(f"Backup: {lb.pack(lib)}")
                done(lib, o, "migrate", "layout 2", recover="restore the backup made just before")
    if o.do == "audit":
        lib = open_library(flag); rows = lb.audit(lib)
        if o.json: print(json.dumps(rows, indent=2, ensure_ascii=False))
        else:
            for x in rows: print(f"{x['severity']:8}{', '.join(x['ids'])}: {x['what']}\n        remedy: {x['fix']}{' (safe to do alone)' if x['automatic'] else ''}")
            print(f"audit of {lib.root}: " + ", ".join(f"{sum(x['severity'] == s for x in rows)} {s}" for s in ("error", "warning", "info")) + ". Nothing was changed. No audit is scheduled.")
        sys.exit(1 if any(x["severity"] == "error" for x in rows) else 0)
    if o.do == "index":
        lib = open_library(flag)
        if not lib.migrated: raise Refused("This library has the old layout. Run: cine.py migrate")
        for x in lb.adopt(lib): print(x)
        if not lib.commit("index", "edits made by hand", "unknown"): lib.write_index()
        print(f"index written: {sum(1 for _ in lb.index_rows(lib))} patterns")
    if o.do == "eval":
        t = load(o.timeline); r = Report(); check_timeline(t, r)
        if r.errors: r.show(o.timeline); sys.exit(1)
        for f in map(int, o.frames.split(",")): print(f, json.dumps({f"{k['target']}.{k['property']}": value_at(k, f) for k in t["tracks"]}))
    if o.do == "export": export(o.plan, o.shot, o.o, o.generator, flag, o.blockout)
    if o.do in ("asset", "picture", "composite", "frame", "correct"): styled(o, flag)
    if o.do == "render": render(o.folder, tuple(map(int, o.size.split("x"))) if o.size else None, o.dashboard)


if __name__ == "__main__":
    try: main()
    except Refused as e: sys.exit(f"Refused: {e}")
    except ValueError as e: sys.exit(f"cine.py: {e}")
    except sp.CalledProcessError as e: sys.exit(f"cine.py: {Path(str(e.cmd[0])).name} failed, see above")
    except FileNotFoundError as e: sys.exit(f"cine.py: {e}")
