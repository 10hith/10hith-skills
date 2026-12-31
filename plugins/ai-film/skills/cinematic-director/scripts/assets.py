"""The personal library of approved actors, outfits, places and props. One folder for each revision, never changed.
Problems are raised as ValueError, in words for the user. No network."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile

KINDS = ("character", "wardrobe", "location", "prop")
ID = re.compile(r"[a-z][a-z0-9-]*\Z")
VIEWS = {
    "turnaround": ["front", "front three-quarter left", "left profile", "rear three-quarter left", "rear", "rear three-quarter right", "right profile", "front three-quarter right"],
    "face": ["straight-on frontal", "three-quarter left", "three-quarter right", "left profile", "right profile", "slightly elevated camera", "slightly lowered camera", "rear three-quarter head"],
    "expression": ["neutral resting", "genuine happiness", "suppressed laughter", "uncontrolled laughter", "mild irritation", "frustration", "anger", "suspicion", "confusion", "embarrassment", "disbelief", "sudden realisation",
                   "shock", "fear", "physical pain", "disgust", "nausea", "sadness", "suppressed crying", "emotional relief", "sarcastic amusement", "awkward forced smile", "guilt", "betrayal"],
    "wardrobe": ["front", "three-quarter", "side", "rear"],
}
# The picture that stands for the asset, and the others it may have.
MAIN = {"character": "identity", "wardrobe": "wardrobe", "location": "place", "prop": "prop"}
ROLES = {"character": ("identity", "turnaround", "face", "expression"), "wardrobe": ("wardrobe",), "location": ("place", "angle"), "prop": ("prop",)}
# What belongs to a person for good. How they stand, feel or dress in one scene does not.
FACTS = {"character": "age background occupation personality height build proportions face eyes eyebrows nose lips jaw hair facial_hair skin features posture movement expressions voice".split(),
         "wardrobe": "clothes footwear accessories materials".split(),
         "location": "context rooms fixtures layout light doors_windows surfaces routes cameras times weather size".split(),
         "prop": "size materials contents marks".split()}
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}


def require(ok, text):
    if not ok: raise ValueError(text)


def root():
    return Path(os.environ.get("AI_FILM_ASSETS") or "~/Library/Application Support/ai-film/assets").expanduser().resolve()


def digest(path):
    with open(path, "rb") as f: return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(f.read()).hexdigest()


def revisions(i):
    folder = root() / i
    return sorted(int(p.name) for p in folder.iterdir() if p.name.isdigit() and (p / "asset.json").is_file()) if ID.match(i) and folder.is_dir() else []


def every():
    """The newest revision of everything."""
    base = root()
    return [resolve(f"{p.name}@{revisions(p.name)[-1]}", False) for p in sorted(base.iterdir()) if revisions(p.name)] if base.is_dir() else []


def find(words, kind=None):
    want = [w.lower() for w in words]
    text = lambda a: json.dumps([a["id"], a["name"], a.get("about", ""), a.get("facts", {})], ensure_ascii=False).lower()
    return [a for a in every() if kind in (None, a["kind"]) and all(w in text(a) for w in want)]


def resolve(ref, verify=True):
    """One exact, approved, unchanged revision. Views get absolute paths."""
    i, _, n = str(ref).partition("@")
    if not n.isdigit() or not ID.match(i):
        near = [f"{a['id']}@{a['revision']} ({a['name']})" for a in find([i])] if i else []
        raise ValueError(f"{ref!r} is not an exact asset such as arun@1. " + (f"Choose one of: {', '.join(near)}" if near else "Nothing by that name is approved. See: cine.py asset find"))
    folder = root() / i / str(int(n)); path = folder / "asset.json"
    require(path.is_file(), f"{ref} is not in {root()}" + (f". Approved revisions: {', '.join(map(str, revisions(i)))}. None is used in its place" if revisions(i) else ""))
    a = json.loads(path.read_text()); require((a.get("id"), a.get("revision")) == (i, int(n)) and a.get("approved"), f"{ref}: damaged or unapproved record")
    for v in a["views"]:
        file = folder / v["file"]
        require(Path(v["file"]).name == v["file"] and not file.is_symlink(), f"{ref}: unexpected path {v['file']}")
        if verify:
            require(file.is_file(), f"{ref}: {v['file']} is missing")
            require(digest(file) == v["sha256"], f"{ref}: {v['file']} was changed after its approval")
        v["path"] = str(file)
    return a


def views(a, role=None, label=None):
    role = role or MAIN[a["kind"]]
    some = [v for v in a["views"] if v["role"] == role and (not label or label in v.get("shows", []))]
    require(some, f"{a['id']}@{a['revision']} has no {role} picture" + (f" that shows {label!r}" if label else ""))
    return some


def same_face(a, b): return {v["sha256"] for v in views(a)} == {v["sha256"] for v in views(b)}


# ---------- places

def mirrored(old, new):
    """Whether the shared fixtures stand left for right. Positions are seen from above, 0 to 1."""
    pairs = [(f["at"], g["at"]) for f in old for g in new if (f["id"], f["room"]) == (g["id"], g["room"])]
    off = lambda flip: sum(abs((1 - a[0] if flip else a[0]) - b[0]) + abs(a[1] - b[1]) for a, b in pairs)
    return len(pairs) > 1 and off(False) > .1 and off(True) < off(False) / 2


def left_to_right(fixtures, camera):
    """The order in which a camera on the map sees the fixtures in front of it."""
    (x, y), (u, v) = camera["from"], camera["to"]; out = []
    for f in fixtures:
        a, b, c, d = u - x, v - y, f["at"][0] - x, f["at"][1] - y
        ahead, side = a * c + b * d, a * d - b * c
        if ahead > 0: out.append((math.atan2(side, ahead), f["id"]))
    return [i for _, i in sorted(out)]


def check_place(facts, pictures, old=None):
    """Faults of a place: broken links between rooms, mirrored pictures, and things nobody approved."""
    bad, rooms, fixtures = [], {r["id"]: r.get("connects", []) for r in facts.get("rooms", [])}, facts.get("fixtures", [])
    for r, to in rooms.items():
        for x in to:
            if x not in rooms: bad.append(f"{r} leads to {x!r}, which is not described")
            elif r not in rooms[x]: bad.append(f"{r} leads to {x}, but {x} does not lead back")
    names = {f["id"] for f in fixtures}
    if len(names) != len(fixtures): bad.append("two fixtures have the same id")
    for f in fixtures:
        if f["room"] not in rooms: bad.append(f"{f['id']} stands in {f['room']!r}, which is not described")
    for v in pictures:
        seen = v.get("left_to_right")
        if not seen: continue
        for x in seen:
            if x not in names: bad.append(f"{v['file']} shows {x!r}, which is not in the approved layout")
        if "camera" in v:
            want = [x for x in left_to_right([f for f in fixtures if f["room"] == v.get("room", f["room"])], v["camera"]) if x in seen]; got = [x for x in seen if x in want]
            if len(got) > 1 and got != want: bad.append(f"{v['file']} shows {', '.join(got)} from left to right; from this camera it must be {', '.join(want)}" + (". The picture is mirrored" if got == want[::-1] else ""))
    if old and mirrored(old.get("fixtures", []), fixtures): bad.append("the layout is the approved one, left for right")
    return bad


def additions(facts, old):
    """What the new revision of a place has that the approved one has not."""
    ids = lambda f, k: {x["id"] for x in f.get(k, [])}
    return sorted(x for k in ("rooms", "fixtures") for x in ids(facts, k) - ids(old, k))


# ---------- drafts and approval

def check(path):
    """A draft beside its pictures. Returns the draft and what the owner should know before a yes."""
    path = Path(path).resolve(); d = json.loads(path.read_text()); notes = []
    require(isinstance(d, dict) and not set(d) - {"version", "id", "kind", "name", "about", "of", "facts", "views", "made"}, "Unknown fields in the draft: " + ", ".join(sorted(set(d) - {"version", "id", "kind", "name", "about", "of", "facts", "views", "made"})) if isinstance(d, dict) else "Expected a JSON object")
    require(d.get("version") == 1 and ID.match(str(d.get("id"))) and d.get("kind") in KINDS, f"A draft needs version 1, an id in small letters and a kind: {', '.join(KINDS)}")
    require(all(isinstance(d.get(k), str) and d[k].strip() for k in ("name", "about")), "A draft needs a name and an about, one sentence that describes it")
    kind, facts = d["kind"], d.get("facts", {})
    odd = sorted(set(facts) - set(FACTS[kind]))
    require(not odd, f"facts.{', facts.'.join(odd)} cannot be kept for a {kind}. Allowed: {', '.join(FACTS[kind])}. What changes from scene to scene belongs in the film's plan")
    require(d.get("views"), "A draft needs at least one picture in views")
    files = []
    for v in d["views"]:
        file = path.parent / v["file"]; role = v.get("role")
        require(role in ROLES[kind], f"{v['file']}: role {role!r}. For a {kind} use {', '.join(ROLES[kind])}")
        for x in v.get("shows", []): require(role not in VIEWS or x in VIEWS[role], f"{v['file']}: unknown view {x!r}. Known: {', '.join(VIEWS.get(role, []))}")
        require(role not in VIEWS or v.get("shows"), f"{v['file']}: say which views it shows, in shows")
        require(file.is_file() and not file.is_symlink() and file.stat().st_size and file.suffix.lower() in PICTURES, f"{v['file']}: not a picture file")
        files.append(file.resolve())
    require(any(v["role"] == MAIN[kind] for v in d["views"]), f"A {kind} needs a picture with the role {MAIN[kind]}")
    old = resolve(f"{d['id']}@{revisions(d['id'])[-1]}") if revisions(d["id"]) else None
    require(not old or old["kind"] == kind, f"{d['id']} is already a {old and old['kind']}")
    if kind == "wardrobe":
        require(d.get("of"), "An outfit needs of: the exact actor, such as arun@1")
        require(resolve(d["of"])["kind"] == "character", f"{d['of']} is not a character")
    else: require("of" not in d, "Only an outfit has of")
    if kind == "location":
        bad = check_place(facts, d["views"], old and old.get("facts")); require(not bad, "; ".join(bad))
        new = additions(facts, old["facts"]) if old else []
        if new: notes.append("new in this place, look at it before a yes: " + ", ".join(new))
    if kind == "character" and old and {digest(f) for f, v in zip(files, d["views"]) if v["role"] == "identity"} != {v["sha256"] for v in views(old)}: notes.append("the identity picture is another one: outfits of the older revision will not go with it")
    for a in every():
        if a["id"] != d["id"] and a["kind"] == kind and a["name"].lower() == d["name"].lower(): notes.append(f"{a['id']}@{a['revision']} has the same name. Is this the same one?")
    return d, files, old, notes


def approve(path, words, write=False):
    """Copy a draft into the library as its next revision. The files of older revisions stay as they are."""
    d, files, old, notes = check(path)
    require(words and words.strip(), 'This needs the owner\'s yes: --approved "THEIR WORDS"')
    row = [{**v, "sha256": digest(f)} for v, f in zip(d["views"], files)]
    key = lambda a: json.dumps([{k: a.get(k) for k in ("kind", "name", "about", "of", "facts", "made")}, [{k: x for k, x in v.items() if k not in ("file", "path")} for v in a["views"]]], sort_keys=True)
    if old and key({**d, "views": row}) == key(old): return old, notes + ["unchanged"]
    n = (old["revision"] if old else 0) + 1
    for k, (v, f) in enumerate(zip(row, files), 1): v["file"] = f"{k:02d}-{v['role']}{f.suffix.lower()}"
    a = {**d, "revision": n, "views": row, "approved": {"words": words.strip(), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}}
    if not write: return a, notes
    base = root() / d["id"]; base.mkdir(parents=True, exist_ok=True)
    new = Path(tempfile.mkdtemp(prefix=".new-", dir=base))
    try:
        for v, f in zip(row, files):
            shutil.copyfile(f, new / v["file"]); require(digest(new / v["file"]) == v["sha256"], f"{f.name} changed while it was copied")
        (new / "asset.json").write_text(json.dumps(a, indent=2, ensure_ascii=False) + "\n")
        for x in new.iterdir(): x.chmod(0o444)
        new.chmod(0o755); to = base / str(n)
        require(not to.exists(), f"{d['id']}@{n} was approved by somebody else just now. Look again")
        os.rename(new, to)
    except BaseException: shutil.rmtree(new, ignore_errors=True); raise
    return resolve(f"{d['id']}@{n}"), notes
