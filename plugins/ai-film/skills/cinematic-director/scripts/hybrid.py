"""The style hybrid-3d-realism: pictures, starting frames, inputs, prompts and checked local jobs.
Everything here prepares files. Nothing sends, spends or uses the network. Problems are raised as ValueError."""
from datetime import datetime, timezone
from fractions import Fraction
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import tempfile

import assets as al
from assets import digest, require
from records import SKILL, save

STYLES = SKILL / "styles"
JOB = SKILL.parent / "issue-muse-job" / "scripts" / "job.py"
# Each route: what it needs, and what else it can use.
ROUTES = {"image": (["start"], []), "start-end": (["start", "end"], []), "extend": (["previous", "result"], []), "still": (["previous"], []), "references": ([], []),
          "guided": (["guide"], ["start"]), "motion": (["motion"], ["start"]), "combined": ([], ["start", "end", "guide", "motion", "result"])}
FILES = ("start", "end", "guide", "motion")
KIND = {"start": "Image", "end": "Image", "identity": "Image", "wardrobe": "Image", "location": "Image", "prop": "Image", "reference": "Image", "guide": "Video", "motion": "Video", "previous": "Video", "audio": "Audio"}
INSTEAD = {"audio": "write words, speaker and times in the events, and keep the recording as timing only", "previous": 'choose the route "still", which starts a new clip from the approved last frame',
           "guide": 'choose the route "image" and describe the movement', "motion": "stage the movement as a blockout and use the route guided", "end": 'choose the route "image" and write the end state in words'}
# What a person must have looked at before a frame may start or end a shot.
LOOK = {"moment": "the action has not begun (an end frame: it has just finished)", "identity": "every face, body and outfit is the approved one", "place": "layout is the approved one: not mirrored, nothing added", "eyelines": "everybody looks where the plan says",
        "scale": "people, furniture and props have the right size to each other", "contact": "weight, balance and hands are believable", "reach": "what will be used can be reached", "route": "there is room for the movement and for people who enter",
        "camera": "the camera can make its move", "emotion": "the first feeling is right", "style": "people are stylised, the world is a photograph"}
ANIMATED = re.compile(r"\b(?:animat\w*|cartoon\w*|cgi|stylis\w*|styliz\w*|anime|pixar|3d render\w*|illustrat\w*)\b", re.I)
WRONG_WORLD = re.compile(r"\b(?:cartoon\w*|anime|animated|painted|illustrated|stylis\w+|styliz\w+)(?: \w+)? (?:background|world|environment|room|city|street|kitchen|house|set|props?)\b", re.I)
WRONG_PEOPLE = re.compile(r"\b(?:photo-?real\w*|live-action|real) (?:human |indian )?(?:actors?|humans?|people|person|faces?|skin|man|men|woman|women)\b", re.I)
OVERLAY = re.compile(r"\b(?:subtitles?|captions?|title cards?|lower thirds?|text overlays?|on-screen text|logos?|watermarks?)\b", re.I)
NOT = re.compile(r"\b(?:no|not|never|without|don.t|nor)\b", re.I)


def said(rule, text): return next((m[0] for x in re.split(r"(?<=[.!?;])\s+|\n", text) if (m := rule.search(x)) and not NOT.search(x)), None)
def called(i): return i.replace("_", " ").replace("-", " ").upper()
def sentence(x): return x.strip().rstrip(".") + "." if x.strip() else ""
def capital(x): x = sentence(x); return x[:1].upper() + x[1:]


# ---------- templates

def fill(name, values, limit=None, detail=True):
    """A template with every field filled. Paragraphs marked ~ are detail: left out for a short prompt, or from the end until it fits."""
    path = STYLES / f"{name}.txt"; text = path.read_text()
    need = set(re.findall(r"\{\{(\w+)\}\}", text)); lost = sorted(need - set(values))
    require(not lost, f"{name}: fill in {', '.join(lost)}")
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m[1]]).strip(), text)
    require("{{" not in text and "}}" not in text, f"{name}: an unfilled field is left in the text")
    parts = [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip() not in ("", "~")]
    def whole(some):
        head = lambda x: re.fullmatch(r"~? ?[A-Z][A-Z ,&-]+", x)
        some = [x for i, x in enumerate(some) if not (head(x) and (i + 1 == len(some) or head(some[i + 1])))]
        return "\n\n".join(x.removeprefix("~").strip() for x in some) + "\n"
    if not detail: parts = [x for x in parts if not x.startswith("~")]
    while limit and len(whole(parts)) > limit:
        k = next((i for i in range(len(parts) - 1, -1, -1) if parts[i].startswith("~")), None)
        require(k is not None, f"{name}: the prompt has {len(whole(parts))} characters, over the limit of {limit}. Shorten events, descriptions or constraints")
        parts.pop(k)
    return whole(parts)


def correction(kind, values, keep):
    """A focused repair in words. It changes one thing and names what stays."""
    known = sorted(p.stem for p in (STYLES / "hybrid-3d-realism/correct").glob("*.txt")); require(kind in known, f"Unknown correction {kind!r}. Known: {', '.join(known)}")
    return fill(f"hybrid-3d-realism/correct/{kind}", {**values, "preserve": "Preserve: " + sentence(keep)})


# ---------- checks that need only the plan

def check(p, s, r):
    at, h = f"shots[{s['id']}]", s.get("hybrid")
    if not p.get("style"):
        if h: r.error(at + ".hybrid", 'needs "style": "hybrid-3d-realism" in the plan')
        return
    if not h: return r.error(at, "a plan with a style needs hybrid in every shot, with at least a route and why")
    if "setting" not in p: r.error("setting", "say the place and the language of the story. Neither is guessed")
    at += ".hybrid"; route = h["route"]; need, may = ROUTES[route]
    for k in need:
        if k not in h: r.error(f"{at}.{k}", f"the route {route} needs it" + (". Render the blockout first: cine.py export PLAN --shot ID --blockout" if k == "guide" else ' : "full" if the model returns the whole clip, "addition" if only the new part' if k == "result" else ""))
    for k in (*FILES, "result"):
        if k in h and k not in need + may: r.error(f"{at}.{k}", f"the route {route} does not use it. Remove it or choose another route")
    native = "result" in h
    if route == "combined" and sum(k in h for k in (*FILES, "result", "audio")) < 2: r.error(at, "combined needs at least two of start, end, guide, motion, audio, or previous with result")
    if native and "previous" not in h: r.error(at + ".result", "only for a clip that continues a previous shot")
    if native and "start" in h: r.error(at + ".start", "the shot already begins on the previous clip. Two beginnings contradict each other")
    if "guide" in h and "motion" in h: r.error(at + ".motion", "a guide and a motion reference both say how to move. Keep one")
    order = [x["id"] for x in p["shots"]]
    if "previous" in h and (h["previous"] not in order or order.index(h["previous"]) >= order.index(s["id"])): r.error(at + ".previous", f"{h['previous']!r} is not an earlier shot")
    for c in {*s["cast"], *h.get("introduce", []), *filter(None, [h.get("place")])}:
        if c not in p["registry"]: r.error(at, f"{c!r} is not in the registry")
        elif "approved" not in p["registry"][c] and p["registry"][c]["kind"] != "prop": r.error(f"registry.{c}.approved", "name the approved asset, such as arun@1. See: cine.py asset find")
    if h.get("place") and p["registry"].get(h["place"], {}).get("kind") not in ("set", None): r.error(at + ".place", "must be a set")
    if "place" not in h and not {"start", "result"} & set(h) and route != "still": r.error(at + ".place", "nothing shows where this happens. Name the set")
    for who in {**h.get("opening", {}).get("cast", {}), **h.get("closing", {}).get("cast", {}), **h.get("wardrobe", {})}:
        if who not in s["cast"]: r.error(at, f"{who!r} is not in the cast of this shot")
    for i, e in enumerate(s["events"]):
        if e.get("dialogue") and not p.get("setting", {}).get("language"): r.error("setting.language", "needed for the dialogue"); break
        w = e["layer"] == "performance" and said(OVERLAY, e["does"])
        if w: r.error(f"{at[:-7]}.events[{i}]", f"asks for {w!r} in the picture. Text is added in the edit")
    if h.get("sound") == "silent" and any(e.get("dialogue") or e.get("sound") for e in s["events"]): r.error(at + ".sound", "is silent, but the events have speech or sound")
    for x in h.get("add", []):
        if not (STYLES / p["style"] / "add" / f"{x['use']}.txt").is_file(): r.error(at + ".add", f"unknown {x['use']!r}. Known: {', '.join(sorted(q.stem for q in (STYLES / p['style'] / 'add').glob('*.txt')))}")
    cast = [p["registry"][c]["description"] for c in s["cast"] if c in p["registry"] and p["registry"][c]["kind"] == "character"]
    for text in (p["look"], s["camera_sees"], *(e["does"] for e in s["events"]), *s["constraints"]["fixed"], *s["constraints"]["flexible"], *cast):
        for rule, why in ((WRONG_WORLD, "but the world is a photograph in this style"), (WRONG_PEOPLE, "but people are stylised in this style")):
            if w := said(rule, text): r.error(at[:-7], f"{text[:60]!r} says {w!r}, {why}")
    for k, v in {**h.get("opening", {}), **h.get("closing", {})}.items():
        if "{{" in json.dumps(v): r.error(f"{at}.{k}", "an unfilled field is left")


# ---------- files and their facts

def media(path):
    """What a clip or recording really is, from its own data."""
    try: d = json.loads(sp.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_streams", "-of", "json", str(path)], stderr=sp.DEVNULL))["streams"]
    except sp.CalledProcessError: raise ValueError(f"{Path(path).name}: not a readable media file") from None
    v = [x for x in d if x["codec_type"] == "video" and not x["disposition"]["attached_pic"]]; a = [x for x in d if x["codec_type"] == "audio"]
    out = {"audio": bool(a), "seconds": float(a[0].get("duration", 0)) if a else 0}
    if v:
        q = Fraction(v[0]["avg_frame_rate"]) if v[0]["avg_frame_rate"] != "0/0" else Fraction(0)
        out.update(frames=int(v[0].get("nb_frames", 1)), fps=[q.numerator, q.denominator], size=[v[0]["width"], v[0]["height"]])
    return out


def rules_of(generator):
    g = json.loads((SKILL / "adapters" / "generators.json").read_text()); require(generator in g, f"Unknown generator {generator!r}. Known: {', '.join(g)}")
    return g[generator]


def add(inputs, role, path, **more):
    path = Path(path).resolve(); require(path.is_file() and path.stat().st_size, f"The {role} file is missing: {path.name}")
    if any(x["path"] == str(path) for x in inputs): raise ValueError(f"{path.name} has two jobs. Give each input its own file")
    inputs.append({"role": role, "path": str(path), "sha256": digest(path), **{k: v for k, v in more.items() if v is not None}})


def cast_assets(p, s):
    """The pinned assets of everybody and everything in the shot. All must be there, approved and unchanged."""
    h, out = s["hybrid"], {}
    for c in dict.fromkeys([*s["cast"], *filter(None, [h.get("place")]), *h.get("introduce", [])]):
        a = p["registry"][c]
        if "approved" not in a: continue
        main = al.resolve(a["approved"]); kind = {"character": "character", "set": "location", "prop": "prop"}[a["kind"]]
        require(main["kind"] == kind, f"{c}: {a['approved']} is a {main['kind']}, not a {kind}")
        out[c] = {"asset": main}
        wear = h.get("wardrobe", {}).get(c, a.get("wardrobe"))
        if wear:
            w = al.resolve(wear); require(w["kind"] == "wardrobe", f"{c}: {wear} is not an outfit")
            require(w["of"].split("@")[0] == main["id"], f"{c}: {wear} is an outfit of {w['of']}")
            require(al.same_face(al.resolve(w["of"]), main), f"{c}: {wear} was made for {w['of']}, whose identity picture differs from {a['approved']}. Approve the outfit again for this one")
            out[c]["wardrobe"] = w
    return out


def pins_of(cast): return {c: {k: f"{a['id']}@{a['revision']}" for k, a in x.items()} for c, x in cast.items()}


def references(inputs, p, s, cast, who):
    """Pictures of these people, places and props. Each says whom it shows."""
    h = s["hybrid"]
    for c in who:
        if c not in cast: continue
        a = cast[c]["asset"]; name = f"{a['id']}@{a['revision']}"
        role = {"character": "identity", "location": "location", "prop": "prop"}[a["kind"]]
        views = al.views(a)
        if c == h.get("place") and h.get("place_view"):
            views = [v for v in a["views"] if h["place_view"] in v.get("shows", [])]; require(views, f"{name} has no picture that shows {h['place_view']!r}")
        add(inputs, role, views[0]["path"], who=c, asset=name)
        if "wardrobe" in cast[c]: w = cast[c]["wardrobe"]; add(inputs, "wardrobe", al.views(w)[0]["path"], who=c, asset=f"{w['id']}@{w['revision']}")


def slots(inputs, rules):
    """Give every input that the model must receive a slot. Refuse what it cannot take; name what is not known."""
    n, unknown = {}, []
    for x in inputs:
        if x["role"] == "timing": continue
        able = rules.get("inputs", {}).get(x["role"], "unknown")
        require(able != "no", f"This model has no slot for {x['role']} ({Path(x['path']).name}). Instead: {INSTEAD.get(x['role'], 'leave it out')}")
        if able != "yes": unknown.append(f"whether the model takes a file as {x['role']}")
        k = KIND[x["role"]]; n[k] = n.get(k, 0) + 1; x["slot"] = f"@{k}{n[k]}"
    most = rules.get("known_together", {})
    if any(v > most.get(k, 0) for k, v in n.items()): unknown.append("whether it takes " + " and ".join(f"{v} {k.lower()}{'s' if v > 1 else ''}" for k, v in n.items()) + " together")
    return list(dict.fromkeys(unknown))


def approve_frame(plan_path, p, s, kind, file, look, words, write):
    """Record the owner's yes to one exact starting or closing picture."""
    require(words and words.strip(), 'This needs the owner\'s yes: --approved "THEIR WORDS"')
    base = Path(plan_path).resolve().parent; file = Path(file).resolve(); require(file.is_file() and file.suffix.lower() in al.PICTURES, f"{file.name} is not a picture")
    require(isinstance(look, dict) and not set(look) - set(LOOK), f"Unknown points: {', '.join(sorted(set(look) - set(LOOK)))}")
    for k, ask in LOOK.items():
        v = str(look.get(k, "")); require(v == "yes" or v.startswith("not needed: "), f'{k}: is it true that {ask}? Look at the picture and answer "yes" or "not needed: WHY". It says {v or "nothing"!r}, so the frame cannot be approved')
    size = media(file)["size"]; w, h = p["canvas"]; require(abs(size[0] * h - size[1] * w) <= max(w, h), f"{file.name} is {size[0]}x{size[1]}, another shape than {w}x{h}")
    row = {"file": os.path.relpath(file, base), "sha256": digest(file), "assets": pins_of(cast_assets(p, s)), "look": look, "approved": {"words": words.strip(), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}}
    if write:
        path = base / "frames.json"; book = json.loads(path.read_text()) if path.is_file() else {"version": 1, "frames": {}, "earlier": []}
        old = book["frames"].get(f"{s['id']}/{kind}")
        if old and old["sha256"] != row["sha256"]: book["earlier"].append({"for": f"{s['id']}/{kind}", **old})
        book["frames"][f"{s['id']}/{kind}"] = row; save(path, book)
    return row


def approved_frame(base, s, kind, pins):
    file = (base / s["hybrid"][kind]).resolve(); require(file.is_file(), f"The {kind} frame is missing: {s['hybrid'][kind]}")
    path = base / "frames.json"; row = (json.loads(path.read_text())["frames"] if path.is_file() else {}).get(f"{s['id']}/{kind}")
    require(row, f"The {kind} frame is not approved yet. Look at it, then: cine.py frame PLAN --shot {s['id']} --as {kind} FILE")
    require(row["sha256"] == digest(file), f"The {kind} frame is not the approved picture. Approve this one, or name the approved one: {row['file']}")
    for c, x in row["assets"].items(): require(pins.get(c, x) == x, f"The {kind} frame was approved with {', '.join(x.values())} for {c}; the plan now has {', '.join(pins.get(c, x).values())}. Make and approve a new frame")
    return file


# ---------- one shot: inputs, prompt, handoff, job

def gather(p, s, base, out, rules, work, approved):
    """Everything the shot is made from, checked. `approved` gives the accepted ending of another shot; `work` is for files made here."""
    h, base, fps = s["hybrid"], Path(base), Fraction(*p["fps"]); route, inputs, size, source = h["route"], [], p["canvas"], 0
    cast = cast_assets(p, s); pins = pins_of(cast)
    before = json.loads(json.dumps(approved(out, h["previous"]))) if "previous" in h else None
    if before:
        clip = Path(before["clip"]); require(clip.is_file() and digest(clip) == before["sha256"], f"The approved clip of {before['shot']} is missing or was replaced. Review it again")
        m = media(clip); require(m.get("frames") == before["frames"] and m.get("fps") == list(before["fps"]), f"The clip of {before['shot']} has {m.get('frames')} frames at {m.get('fps')}; its approval says {before['frames']} at {before['fps']}")
    if "start" in h: add(inputs, "start", approved_frame(base, s, "start", pins))
    if route == "still":
        still = Path(work) / "start.png"
        sp.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(clip), "-vf", f"select=eq(n\\,{before['frame']})", "-frames:v", "1", "-map_metadata", "-1", "-fflags", "+bitexact", str(still)], check=True)
        add(inputs, "start", still, of=f"{before['shot']}/{before['revision']} frame {before['frame']}")
    if "end" in h: add(inputs, "end", approved_frame(base, s, "end", pins))
    placed = "start" in h or route == "still" or "result" in h
    references(inputs, p, s, cast, h.get("introduce", []) if placed else list(cast))
    if "result" in h:
        a, b = m["size"], p["canvas"]; require(abs(a[0] * b[1] - a[1] * b[0]) <= max(b), f"The clip of {before['shot']} is {a[0]}x{a[1]}, another shape than {b[0]}x{b[1]}")
        require(Fraction(*m["fps"]) == fps, f"The clip of {before['shot']} runs at {m['fps'][0]}/{m['fps'][1]} fps, the plan at {fps}. An extension keeps the rate of its source: plan it at that rate")
        add(inputs, "previous", clip, shot=before["shot"], frames=m["frames"], fps=m["fps"], audio=m["audio"]); size, source = a, m["frames"]
    if "guide" in h:
        g = (base / h["guide"]).resolve(); require(g.is_file(), f"The guide is missing: {h['guide']}")
        require(g.name not in ("review.mp4", "with-graphics.mp4", "composite.mov"), f"{g.name} carries marks or graphics. Use conditioning.mp4")
        m = media(g); require(not m["audio"], "The guide has sound. Use the silent picture")
        require(m.get("frames") == s["frames"] and m["fps"] == [fps.numerator, fps.denominator], f"The guide has {m.get('frames')} frames at {m.get('fps')}; the shot has {s['frames']} at {p['fps']}. They must be the same")
        least = rules.get("min_guide_frames", 0); require(m["frames"] >= least, f"The guide has {m['frames']} frames; this model takes no fewer than {least}. Hold its last pose longer and trim the result")
        add(inputs, "guide", g, frames=m["frames"], fps=m["fps"])
    if "motion" in h: f = base / h["motion"]; require(f.is_file(), f"The motion reference is missing: {h['motion']}"); m = media(f); require("fps" in m, "The motion reference has no picture"); add(inputs, "motion", f, frames=m["frames"], fps=m["fps"], audio=m["audio"])
    if "audio" in h:
        f = base / h["audio"]; require(f.is_file(), f"The recording is missing: {h['audio']}"); m = media(f)
        require(m["audio"] and "fps" not in m and abs(m["seconds"] - s["frames"] / fps) <= 1 / fps, f"The recording lasts {m['seconds']:.3f} s, the shot {float(s['frames'] / fps):.3f} s. Make them equal"); add(inputs, "audio", f)
    if "timing" in h: add(inputs, "timing", base / h["timing"])
    unknown = slots(inputs, rules)
    most = rules.get("known_seconds")
    if most and s["frames"] / fps > most: unknown.append(f"whether it makes {float(s['frames'] / fps):g} s at once; {most} s has worked")
    return {"inputs": inputs, "pins": pins, "previous": before, "size": size, "source_frames": source, "result_mode": h.get("result") or ("addition" if route == "still" else "full"), "unknown": unknown, "cast": cast}


def list_inputs(inputs, plain):
    """One line for each slot: what it is and what to take from it."""
    name = lambda x: re.sub(r"@(\D+)(\d+)", r"\1 \2", x["slot"]) if plain else x["slot"]
    face = {x.get("who"): name(x) for x in inputs if x["role"] == "identity"}
    text = {"start": "the opening frame: people, place, light and composition", "end": "the closing frame", "identity": "{who}: face, hair, skin and body. Not its pose, expression or light", "wardrobe": "the clothes of {who}, and only the clothes",
            "location": "the place, empty: architecture, furniture, materials and light", "prop": "{who}: shape, material and size", "guide": "a silent block animation. Copy camera, positions, movement and timing, never its bodies, colours or surfaces",
            "motion": "a performance. Copy body movement only", "previous": "the finished shot before this one", "audio": "the voice. Follow its words and timing", "reference": "{note}"}
    out = []
    for x in inputs:
        if "slot" not in x: continue
        line = text[x["role"]].format(who=called(x.get("who", "")), note=x.get("note", ""))
        if x["role"] == "wardrobe" and x["who"] in face: line += f". The face comes from {face[x['who']]}"
        out.append(f"{name(x)}: {sentence(line)}")
    return "\n".join(out)


def people(block, cast=None, inputs=(), plain=False):
    """How everybody stands in a single picture."""
    out = []
    for c, x in block.get("cast", {}).items():
        slot = [re.sub(r"@(\D+)(\d+)", r"\1 \2", i["slot"]) if plain else i["slot"] for i in inputs if i.get("who") == c and "slot" in i]
        out.append(f"{called(c)}" + (f" ({', '.join(slot)})" if slot else "") + ": " + " ".join(sentence(f"{k.capitalize()}: {x[k]}") for k in ("position", "posture", "expression", "gaze", "hands") if x.get(k)))
    return "\n".join(out + [capital(block[k]) for k in ("between", "props") if block.get(k)])


def prompt(p, s, got, rules, lines, camera, acting="", key=()):
    """The words for one shot, from the same plan and the same inputs as the handoff."""
    h, style, plain, fps = s["hybrid"], p["style"], rules["style"] == "prose", Fraction(*p["fps"])
    placed = {x["role"] for x in got["inputs"]} & {"start", "previous"}
    seen = {k: v for k, v in (got["previous"] or {}).get("observed", {}).items() if v.strip().lower() != "unknown"}
    state = ""
    if got["previous"]: state = "STARTING STATE\n\nThis is how the shot before really ended. It overrides every other description of the start.\n" + "\n".join(f"- {k}: {v}" for k, v in seen.items()) if seen else ""
    result = {"full": "Return the whole video: the supplied part unchanged, then the new part.", "addition": "Return only the new part, without the supplied one."}.get(h.get("result"), "")
    place = p["setting"]["place"]; where = p["registry"][h["place"]]["description"] if h.get("place") else ""
    fixed, free = ("\n".join(f"- {sentence(x)}" for x in s["constraints"][k]) for k in ("fixed", "flexible"))
    end = h.get("end_state") or "; ".join(f"{who.replace('_', ' ')} " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in x.items()) for who, x in s["continuity"]["out"].items() if x)
    words = [fill(f"{style}/dialogue", {"language": p["setting"].get("language", "")}, detail=h.get("detail") == "full")] if any(e.get("dialogue") for e in s["events"]) else []
    more = [fill(f"{style}/add/{x['use']}", x.get("values", {}), detail=h.get("detail") == "full") for x in h.get("add", [])]
    clock = "Times are seconds from the start of the new part.\n" if h.get("result") else ""
    return fill(f"{style}/video/{h['route']}", {
        "duration": f"{float(s['frames'] / fps):g}", "inputs": "INPUTS\n\n" + list_inputs(got["inputs"], plain), "state": state, "result": result, "key": "\n".join(key),
        "style": "" if placed else fill(f"{style}/style", {"place": place}, detail=h.get("detail") == "full") + f"\n\nPLACE\n\n{capital(where)} {sentence(place)}\n\nLOOK\n\n{p['look']}",
        "opening": "" if placed or got["previous"] or not h.get("opening") else "OPENING\n\n" + people(h["opening"], inputs=got["inputs"], plain=plain),
        "action": clock + "\n".join(lines), "performance": acting, "add": "\n\n".join(words + more), "camera": camera + ("" if placed else f"\nCamera sees: {s['camera_sees']}"), "keep": ("KEEP TRUE\n\n" + fixed if fixed else "") + (f"\n\nFREE\n\n{free}" if free else ""),
        "end": f"END STATE\n\n{sentence(end)}" if end else "", "clean": "One shot, no cuts. Leave the image free of text and graphic overlays."}, rules.get("max_chars"), h.get("detail") == "full")


def avoid(style, tasks):
    d = json.loads((STYLES / style / "style.json").read_text())["avoid"]; return ", ".join(x for t in tasks for x in d[t]) + "\n"


def handoff(p, s, got, generator):
    out = {"version": 1, "film": p["film"], "shot": s["id"], "style": p["style"], "generator": generator, "route": s["hybrid"]["route"], "why": s["hybrid"]["why"], "inputs": got["inputs"], "assets": got["pins"], "result_mode": got["result_mode"],
           "source_frames": got["source_frames"], "requested_frames": s["frames"], "fps": p["fps"], "size": got["size"], "unknown": got["unknown"], "state": "prepared, not sent"}
    if got["previous"]: out["previous"] = got["previous"]
    return out


def video_job(p, s, got, rules, folder, srt=None):
    fps, sound = Fraction(*p["fps"]), s["hybrid"].get("sound") or ("native" if any(e.get("dialogue") or e.get("sound") for e in s["events"]) else "silent")
    job = {"title": f"{p['title']} {s['id']} {folder.name}", "model": rules["job"]["video"], "kind": "Video", "size": got["size"], "frames": s["frames"], "fps": fps.numerator if fps.denominator == 1 else str(fps), "sound": sound, "prompt": "prompt.txt",
           "references": job_refs(got["inputs"], folder), "notes": ["Not known: " + "; ".join(got["unknown"]) + "."] if got["unknown"] else [], "output": "take01.mp4"}
    if "result" in s["hybrid"]:
        x = next(x for x in got["inputs"] if x["role"] == "previous"); job["extends"] = {"slot": x["slot"], "frames": x["frames"], "result": s["hybrid"]["result"]}
    srt = next((x["path"] for x in got["inputs"] if x["role"] == "timing"), srt)
    if srt: job["srt"] = srt
    return job


def job_refs(inputs, folder):
    lines = dict(x.split(": ", 1) for x in list_inputs(inputs, False).splitlines())
    return [{"slot": x["slot"], "file": x["path"] if Path(x["path"]).parent != folder else Path(x["path"]).name, "role": lines[x["slot"]], "use": x["role"]} for x in inputs if "slot" in x]


def check_job(path):
    """Run the Muse skill's own check. It reads files and prints a message; it cannot send."""
    spec = importlib.util.spec_from_file_location("muse_job", JOB); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    try: return m.prepare(Path(path))
    except (KeyError, IndexError, TypeError, AttributeError, OSError, ArithmeticError, sp.CalledProcessError) as e: raise ValueError(f"The job does not pass its check: {e}") from None


def publish(folder, files, job=None, extra=()):
    """Write a folder completely or not at all. The job is checked before anybody can see it."""
    folder = Path(folder); require(not folder.exists(), f"{folder} exists already"); folder.parent.mkdir(parents=True, exist_ok=True)
    new = Path(tempfile.mkdtemp(prefix=".new-", dir=folder.parent))
    try:
        for f in extra: shutil.copyfile(f, new / Path(f).name)
        for name, text in files.items():
            to = new / name; require(new in to.resolve().parents or new.resolve() in to.resolve().parents, f"Unexpected file name {name!r}"); to.parent.mkdir(parents=True, exist_ok=True); to.write_text(text)
        if job:
            job["handoff_sha256"] = digest(new / "handoff.json")
            job["prompt_sha256"] = digest(new / "prompt.txt")
            if job.get("srt"):
                job["srt_sha256"] = digest(new / job["srt"])
            save(new / "job.json", job)
            check_job(new / "job.json")
        new.chmod(0o755); os.rename(new, folder)
    except BaseException: shutil.rmtree(new, ignore_errors=True); raise


# ---------- pictures

TASKS = {"character": (None, "people"), "turnaround": ("character", "people"), "face": ("character", "people"), "expression": ("character", "people"), "wardrobe": ("character", "people"), "location": (None, "world"), "angle": ("location", "world")}


def tasks(): return {**TASKS, **{f"bengaluru/{p.stem}": (None, "world") for p in sorted((STYLES / "hybrid-3d-realism/bengaluru").glob("*.txt"))}}


def fields(task):
    """What the user has to say for a task. The rest is filled in."""
    return sorted(set(re.findall(r"\{\{(\w+)\}\}", (STYLES / f"hybrid-3d-realism/{task}.txt").read_text())) - {"views", "layout"})


def picture(path, folder, generator):
    """Prepare one picture job from a request file."""
    path = Path(path).resolve(); q = json.loads(path.read_text()); rules = rules_of(generator); known = tasks(); allowed = {"version", "task", "values", "references", "views", "size", "output"}
    require(isinstance(q, dict) and q.get("version") == 1 and q.get("task") in known, f"A request needs version 1 and a task: {', '.join(known)}"); require(not set(q) - allowed, f"Unknown fields: {', '.join(sorted(set(q) - allowed))}")
    task, values, inputs = q["task"], dict(q.get("values", {})), []; of, group = known[task]; name = f"hybrid-3d-realism/{task}"; first = None
    for x in q.get("references", []):
        if "asset" in x:
            a = al.resolve(x["asset"]); first = first or a; role = {"character": "identity", "location": "location", "prop": "prop", "wardrobe": "wardrobe"}[a["kind"]]
            require(group == "people" or a["kind"] in ("location", "prop"), f"{x['asset']}: keep people out of the picture of an empty place")
            for v in [v for v in a["views"] if v["role"] == x["view"]] if "view" in x else al.views(a)[:1]: add(inputs, role, v["path"], who=a["id"], asset=x["asset"])
        else: require(x.get("role", "").strip(), "Say in role what to take from the picture"); add(inputs, "reference", path.parent / x["file"], note=x["role"])
    require(not of or (first and first["kind"] == of), f"The task {task} needs an approved {of} as its first reference, such as {{\"asset\": \"arun@1\"}}" if of == "character" else f"The task {task} needs the approved place as its first reference")
    if group == "world":
        for k, v in values.items():
            w = ANIMATED.search(str(v)); require(not w, f"values.{k} says {w and w[0]!r}. The picture of a place is a photograph; the people are added later")
    if task in al.VIEWS:
        views = q.get("views") or al.VIEWS[task]; odd = [v for v in views if v not in al.VIEWS[task]]; require(not odd, f"Unknown views: {', '.join(odd)}. Known: {', '.join(al.VIEWS[task])}")
        values["views"] = ", ".join(views) + "." if task == "wardrobe" else "\n".join(f"{i}. {v[0].upper() + v[1:]}." for i, v in enumerate(views, 1))
    if task == "angle": values["layout"] = layout(first["facts"])
    size = q.get("size", [1920, 1080]); unknown = slots(inputs, rules)
    return make_picture(folder, generator, rules, task, name, values, inputs, unknown, size, q.get("output", f"{task.replace('/', '-')}.png"), group)


def layout(facts):
    out = [f"- {r['id'].replace('-', ' ')}" + (f", leads to {', '.join(x.replace('-', ' ') for x in r['connects'])}" if r.get("connects") else "") for r in facts.get("rooms", [])]
    return "\n".join(out + [f"- {f['id'].replace('-', ' ')} in the {f['room'].replace('-', ' ')}, {f['at'][0]:.0%} from the left wall, {f['at'][1]:.0%} from the far wall" for f in facts.get("fixtures", [])]) or "- as in the reference"


def make_picture(folder, generator, rules, task, name, values, inputs, unknown, size, output, group, more=""):
    plain, limit = rules["style"] == "prose", rules.get("max_chars"); head = "INPUTS\n" + list_inputs(inputs, plain) + "\n\n" if inputs and "{{inputs}}" not in (STYLES / f"{name}.txt").read_text() else ""
    text = head + fill(name, values, limit and limit - len(head) - len(more)) + more; folder = Path(folder).resolve()
    note = {"version": 1, "kind": "picture", "task": task, "generator": generator, "inputs": inputs, "size": size, "unknown": unknown, "state": "prepared, not sent"}
    files = {"prompt.txt": text, "handoff.json": json.dumps(note, indent=2, ensure_ascii=False) + "\n"}
    if rules.get("negative") != "no": files["negative.txt"] = avoid("hybrid-3d-realism", [group, "frame"])
    job = {"title": f"{task} picture", "model": rules["job"]["picture"], "kind": "Image", "size": size, "prompt": "prompt.txt", "references": job_refs(inputs, folder), "notes": ["Not known: " + "; ".join(unknown) + "."] if unknown else [], "output": output} if "job" in rules else None
    publish(folder, files, job); return note


def composite(plan_path, p, s, kind, folder, generator):
    """Prepare the picture that a shot starts or ends on, from the plan."""
    h, rules = s["hybrid"], rules_of(generator); block = h.get({"start": "opening", "end": "closing"}[kind]); base = Path(plan_path).resolve().parent
    require(block and h.get("place"), f"{s['id']}: write hybrid.{'opening' if kind == 'start' else 'closing'} (who stands where, how, and what is in reach) and hybrid.place")
    cast, inputs = cast_assets(p, s), []; pins = pins_of(cast); there = [c for c in block.get("cast", {})]
    for c in there: require(c in cast, f"{c} has no approved asset")
    if kind == "end" and "start" in h: add(inputs, "start", approved_frame(base, s, "start", pins))
    references(inputs, p, s, cast, [h["place"], *there, *[c for c in s["cast"] if p["registry"][c]["kind"] == "prop"]]); unknown = slots(inputs, rules); plain = rules["style"] == "prose"
    acts = " ".join(sentence(e["does"]) for e in s["events"] if e["layer"] == "performance")
    moment = fill(f"{p['style']}/{'motion-ready' if kind == 'start' else 'end-frame'}", {"action": acts}, detail=False)
    values = {"inputs": "INPUTS\n\n" + list_inputs(inputs, plain), "environment": f"{capital(p['registry'][h['place']]['description'])} {sentence(p['setting']['place'])}", "cast": people({"cast": block.get("cast", {})}, inputs=inputs, plain=plain),
              "many": fill(f"{p['style']}/composite-many", {}, detail=False) if len(there) > 1 else "", "props": " ".join(capital(block.get(k, "")) for k in ("between", "props")) or "None.",
              "camera": f"{capital(s['camera']['framing'])} {sentence(p['look'])}", "moment": moment, "size": f"{p['canvas'][0]}x{p['canvas'][1]}"}
    return make_picture(folder, generator, rules, f"{s['id']} {kind} frame", f"{p['style']}/composite", values, inputs, unknown, p["canvas"], f"{kind}.png", "world")
