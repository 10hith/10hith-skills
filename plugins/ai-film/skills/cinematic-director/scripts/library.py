"""The library of studies, patterns, missing abilities, attempts and reviews: storage, history, retrieval, lessons, upkeep.
It lives outside the skill. Commands are in cine.py; the rules are in KNOWLEDGE-MANAGEMENT.md."""
import contextlib
import copy
from datetime import datetime, timezone
from difflib import SequenceMatcher
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

import catalog as ct
from records import SKILL, Report, as_text, doubles, norm, shape_ok

NAME, FORMAT, INDEX = "cinematic-library", 2, 3     # FORMAT: layout of the folder. INDEX: build version of index.jsonl.
KINDS = ("patterns", "studies", "abilities", "attempts", "reviews", "history", "proposals")
STATES = ("candidate", "active", "deprecated", "obsolete")
# What a card tells the director. A change here is a change of guidance; evidence and lifecycle are not.
GUIDANCE = ("summary", "triggers", "requires", "cast_min", "change", "sequence", "invariant", "camera", "options", "graphics", "avoid", "variations",
            "limits", "reaction", "continuity_risks", "failure_modes")
RANK = {"none": 0, "metadata": 0, "captions": 1, "stills": 2, "sampled_previews": 3, "sampled_frames": 4, "playback": 5}
SECRET = re.compile(r"(?i)(x-amz-|[?&](sig|signature|token|key|api_key|expires)=|bearer\s+\S|\bsk-[a-z0-9]{8,})")
COMMON = set("a an and the of to in on at it its is be by for with without who that this them they their then than from into only just not no one some any but or as so if "
             "wants want must can cannot has have does do robot character viewer viewers audience".split())


class Refused(Exception):
    """Nothing was written."""


def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def sha(x): return hashlib.sha256(x if isinstance(x, bytes) else x.encode()).hexdigest()
def rev(x): return x.get("revision", 1)
def ref(x): return f"{x['id']}@{rev(x)}"
def split_ref(x): i, _, n = x.partition("@"); return i, int(n) if n else None
def text_of(v): return v if isinstance(v, str) else v["text"]
def guidance(c): return sha(json.dumps({k: c[k] for k in GUIDANCE if k in c}, sort_keys=True))[:10]
def words_of(x): return {w for w in norm(x).split() if w not in COMMON and len(w) > 2}


def state(card):
    """The one place that decides whether a card may be offered. Cards from before lifecycles are active."""
    if card.get("disabled") or "retired" in card: return "obsolete"
    s = card.get("status", "active")
    return s if s in STATES else "unknown"


def reason(card):
    last = (card.get("lifecycle") or [{}])[-1]
    return last.get("why") or card.get("retired", {}).get("why") or ("disabled by an older flag" if card.get("disabled") else "no reason recorded")


# ---------- where the library is

def locate(flag=None):
    """--library, then $CINEMATIC_LIBRARY, then the nearest folder `cinematic-library` above here, then above the skill, then the skill's old one."""
    if flag: return Path(flag).resolve(), "--library"
    if os.environ.get("CINEMATIC_LIBRARY"): return Path(os.environ["CINEMATIC_LIBRARY"]).resolve(), "$CINEMATIC_LIBRARY"
    for start, how in ((Path.cwd(), "above the current folder"), (SKILL, "above the skill")):
        for p in (start, *start.parents):
            if (p / NAME / "patterns").is_dir(): return (p / NAME).resolve(), how
    if (SKILL / "library" / "patterns").is_dir(): return SKILL / "library", "inside the skill (old place)"
    raise Refused("No library found. Make one with: cine.py init FOLDER/cinematic-library")


def open_library(flag=None): return Library(locate(flag)[0])


class Library:
    """All records in memory. `put` changes the copy; `commit` writes everything or nothing."""
    def __init__(self, root, files=None):
        self.root = Path(root)
        if files is None:
            if not (self.root / "patterns").is_dir(): raise Refused(f"{self.root} is not a library")
            with self.lock(fcntl.LOCK_SH): files = self.read()
        self.files, self.base, self.data, self.broken = dict(files), dict(files), {}, {}
        for k, x in self.files.items(): self.parse(k, x)
        self.token = self.digest(self.base)

    def parse(self, k, x):
        if not k.endswith(".json"): return
        try: self.data[k] = json.loads(x); self.broken.pop(k, None)
        except ValueError as e: self.broken[k] = f"line {getattr(e, 'lineno', '?')}: {e}"

    @contextlib.contextmanager
    def lock(self, how):
        path = self.root / ".lock"
        if not path.exists(): yield; return
        with path.open() as f:
            fcntl.flock(f, how)
            try: yield
            finally: fcntl.flock(f, fcntl.LOCK_UN)

    def read(self):
        """Files as they are, with a finished but not yet applied commit on top. Reading never writes."""
        out = {}
        for p in [*self.root.glob("*.json*"), *(p for k in KINDS for p in (self.root / k).rglob("*.json"))]: out[str(p.relative_to(self.root))] = p.read_text()
        done = self.root / ".txn" / "commit.json"
        if done.exists():
            for k, name in json.loads(done.read_text()).items(): out[k] = (self.root / ".txn" / name).read_text() if (self.root / ".txn" / name).exists() else out[k]
        return out

    @staticmethod
    def digest(files): return sha(json.dumps({k: x for k, x in files.items() if k != "index.jsonl"}, sort_keys=True))[:10]

    # records
    def heads(self, kind): return {k.split("/")[1][:-5]: x for k, x in sorted(self.data.items()) if k.startswith(kind + "/") and isinstance(x, dict)}
    @property
    def cards(self): return self.heads("patterns")
    @property
    def studies(self): return self.heads("studies")
    @property
    def attempts(self): return self.heads("attempts")
    @property
    def abilities(self): return self.heads("abilities")
    @property
    def config(self): return self.data.get("library.json", {})
    @property
    def sandbox(self): return bool(self.config.get("sandbox"))
    @property
    def migrated(self): return self.config.get("format") == FORMAT
    @property
    def project(self): return (self.root / self.config.get("project", "..")).resolve()

    def past(self, kind, i):
        """Every kept revision of one record, by number."""
        out = {}
        for k, x in self.data.items():
            m = re.fullmatch(rf"history/{kind}/{re.escape(i)}@(\d+)\.json", k)
            if m: out[int(m[1])] = x
        head = self.data.get(f"{kind}/{i}.json")
        if head: out[rev(head)] = head if rev(head) not in out else out[rev(head)]
        return dict(sorted(out.items()))

    def card(self, r):
        i, n = split_ref(r)
        return self.past("patterns", i).get(n) if n else self.cards.get(i)

    def canonical(self, i):
        seen = []
        while i in self.cards and self.cards[i].get("alias_of") and i not in seen: seen.append(i); i = self.cards[i]["alias_of"]
        return i

    def successor(self, i):
        """The chain from a card to the first one that may be offered, and that card or None."""
        chain = [i]
        while True:
            c = self.cards.get(i)
            if not c: return chain, None
            if state(c) == "active": return chain, i
            i = c.get("alias_of") or c.get("replaced_by")
            if not i or i in chain: return chain, None
            chain.append(i)

    # writing
    def put(self, k, data): self.files[k] = as_text(data); self.data[k] = data

    def put_record(self, kind, i, data):
        """A new revision, also kept in history for ever."""
        old, past = self.data.get(f"{kind}/{i}.json"), self.past(kind, i)
        if not old:
            twin = next((x for x in self.heads(kind) if x.lower() == i.lower()), None)
            if past or twin: raise Refused(f"The id {i!r} was used before ({twin or 'in history'}). Ids are never used twice")
        elif rev(old) not in {int(k.rsplit("@", 1)[1][:-5]) for k in self.files if k.startswith(f"history/{kind}/{i}@")}: self.put(f"history/{kind}/{i}@{rev(old)}.json", old)
        data = {**data, "revision": max(past, default=0) + 1}
        self.put(f"{kind}/{i}.json", data); self.put(f"history/{kind}/{i}@{data['revision']}.json", data)
        return data

    def write_index(self):
        """Only the derived index, when the records did not change."""
        with self.lock(fcntl.LOCK_EX):
            if self.digest(self.read()) != self.token: raise Refused("Somebody changed the library in the meantime. Repeat")
            new = self.root / "index.jsonl.new"; new.write_text(index_text(self)); os.replace(new, self.root / "index.jsonl")

    def changed(self): return sorted(k for k in self.files if self.files[k] != self.base.get(k) and k != "index.jsonl")

    def validate(self):
        """Every staged record must be right, with its links, before anything is written or promised."""
        r = Report()
        for k in self.changed(): check_record(self, k, r)
        if r.errors: raise Refused("\n".join(r.errors))

    def commit(self, action, why, by, approved=None, recover=None, migrating=False):
        """Write all staged files or none. Refuses when anybody else changed the library since it was read."""
        keys = self.changed()
        if not keys: return False
        if not self.migrated: raise Refused("This library has the old layout. Run: cine.py migrate")
        if self.broken and action != "restore": raise Refused(f"Repair first: {', '.join(self.broken)}. See cine.py audit")
        self.validate(); moved = []
        for k in keys:
            kind = k.split("/")[0]
            if kind in ("patterns", "studies", "abilities", "attempts"):
                a, b = None, self.data[k]
                with contextlib.suppress(ValueError, KeyError): a = json.loads(self.base[k])
                moved.append(f"{ {'studies': 'study', 'abilities': 'ability'}.get(kind, kind[:-1])}:{k.split('/')[1][:-5]}@{rev(a) if a else 0}>{rev(b)}")
            elif k == "words.json": moved.append(f"words@{self.data[k]['revision']}")
            elif kind in ("reviews", "proposals"): moved.append(f"{kind[:-1]}:{k.split('/')[1][:-5]}")
        note = {"at": now(), "by": by, "action": action, "why": why, "affected": moved, "recover": recover or recovery(moved)}
        if approved: note["approved"] = approved
        self.files["changes.jsonl"] = self.files.get("changes.jsonl", "") + json.dumps(note, ensure_ascii=False) + "\n"
        self.files["index.jsonl"] = index_text(self)
        if not (self.root / ".lock").exists(): (self.root / ".lock").touch()
        with self.lock(fcntl.LOCK_EX):
            disk = self.read()
            if self.digest(disk) != self.token: raise Refused("Somebody changed the library in the meantime. Nothing was written. Look again, then repeat")
            finish(self.root)
            txn = self.root / ".txn"; shutil.rmtree(txn, ignore_errors=True); txn.mkdir()
            plan = {}
            for n, k in enumerate(k for k in sorted(self.files) if self.files[k] != disk.get(k)):
                plan[k] = str(n); (txn / str(n)).write_text(self.files[k])
            (txn / "commit.new").write_text(json.dumps(plan)); os.replace(txn / "commit.new", txn / "commit.json")   # From here on it counts as written.
            finish(self.root)
        self.base = dict(self.files); self.token = self.digest(self.base)
        return True


def finish(root):
    """Complete a commit that was interrupted while its files were being moved into place."""
    txn = root / ".txn"
    if (txn / "commit.json").exists():
        for k, name in json.loads((txn / "commit.json").read_text()).items():
            if (txn / name).exists(): (root / k).parent.mkdir(parents=True, exist_ok=True); os.replace(txn / name, root / k)
    shutil.rmtree(txn, ignore_errors=True)


def recovery(moved):
    out = [f"cine.py status {x.split(':')[1].split('@')[0]} obsolete --why ..." if "@0>" in x else f"cine.py restore {x.split(':')[1].split('>')[0]}" for x in moved if x.startswith("pattern:")]
    return "; ".join(out) or "correct it with a new revision; nothing was removed"


# ---------- checks of single records

def viewings(s):
    first = {"id": "v1", "access": s["access"], "reviewed": s["reviewed"], "gaps": s["gaps"]}
    return [first, *s.get("viewings", [])]


def union(spans):
    out = []
    for a, b in sorted(tuple(x) for x in spans):
        if out and a <= out[-1][1] + 1e-6: out[-1][1] = max(b, out[-1][1])
        else: out.append([a, b])
    return out


def inside(span, spans): return any(a <= span[0] and span[1] <= b for a, b in union(spans))
def overlap(p, q): return min(p[1], q[1]) - max(p[0], q[0])


def check_study(s, r):
    if not shape_ok(s, "study.schema.json", r): return
    seen = {v["id"]: v for v in viewings(s)}
    scenes, beats, shots = doubles(s["scenes"], "scenes", r), doubles(s["beats"], "beats", r), doubles(s["shots"], "shots", r)
    for v in seen.values():
        if v["access"]["mode"] in ("sampled_previews", "stills") and v["access"]["timestamps"] == "pts":
            r.error("study.access.timestamps", f"{v['access']['mode']} cannot give exact times. Use approximate")
    for b in s["beats"]:
        if b["scene"] not in scenes: r.error(f"beats[{b['id']}].scene", f"unknown scene {b['scene']!r}")
    for x in s["shots"]:
        at = f"shots[{x['id']}]"
        if x.get("viewing", "v1") not in seen: r.error(at + ".viewing", "unknown viewing"); continue
        a = seen[x.get("viewing", "v1")]["access"]
        if RANK[a["mode"]] < 2: r.error("study.shots", f"access is {a['mode']!r}: no picture was seen, so there can be no shots. Ask for the footage")
        for b in x["beats"]:
            if b not in beats: r.error(at + ".beats", f"unknown beat {b!r}")
        if x["boundary"] == "verified" and (a["mode"] not in ("playback", "sampled_frames") or a["timestamps"] not in ("pts", "constant_rate")):
            r.error(at + ".boundary", f"cannot be verified from {a['mode']} with {a['timestamps']} times. Use approximate or unresolved")
    for i, o in enumerate(s["observations"]):
        at = f"observations[{i}] {o['topic']}"
        if o.get("viewing", "v1") not in seen: r.error(at + ".viewing", "unknown viewing"); continue
        v = seen[o.get("viewing", "v1")]; mode, sound = v["access"]["mode"], v["access"]["audio"]
        if RANK[mode] < 2 and o["topic"] != "narrative": r.error(at, f"access is {mode!r}: only narrative observations are possible")
        if o["topic"] == "sound" and sound != "heard": r.error(at, f"audio is {sound!r}, so nothing was heard")
        if o["topic"] == "camera" and mode in ("sampled_previews", "stills") and o["confidence"] in ("high", "medium"):
            r.error(at + ".confidence", f"a camera move cannot be known from {mode}. Use low or unverified and give alternatives")
        if o["topic"] == "camera" and mode == "sampled_frames" and o["confidence"] == "high":
            r.error(at + ".confidence", "sampled frames do not prove a camera move. Use medium at most")
        if o.get("shot") and o["shot"] not in shots: r.error(at + ".shot", f"unknown shot {o['shot']!r}")
        if o["range_s"][0] > o["range_s"][1]: r.error(at + ".range_s", "ends before it starts")
        elif not inside(o["range_s"], [x["range_s"] for x in v["reviewed"]]): r.error(at + ".range_s", "lies outside every reviewed range")


def check_pattern(c, r, studies=None):
    if not shape_ok(c, "pattern.schema.json", r): return
    at = f"pattern[{c['id']}]"
    if state(c) == "unknown": r.error(at + ".status", f"unknown status {c['status']!r}, so the card is not offered. Use {', '.join(STATES)}")
    if c["origin"] == "observed" and not c["evidence"]: r.error(at + ".evidence", "an observed pattern needs evidence. If it was made up, say authored")
    for i, e in enumerate(c["evidence"]):
        s = (studies or {}).get(e["source"])
        if not s: r.error(f"{at}.evidence[{i}].source", f"no study {e['source']!r}")
        elif e["mode"] not in {v["access"]["mode"] for v in viewings(s)}: r.error(f"{at}.evidence[{i}].mode", f"the study was not seen as {e['mode']!r}")


def check_links(lib, i, r):
    c, at = lib.cards[i], f"pattern[{i}]"
    for f in ("replaced_by", "alias_of"):
        to = c.get(f)
        if not to: continue
        if to == i: r.error(f"{at}.{f}", "points to itself")
        elif to not in lib.cards: r.error(f"{at}.{f}", f"no pattern {to!r}")
        else:
            seen, x = [i], to
            while x and x not in seen: seen.append(x); y = lib.cards.get(x, {}); x = None if state(y) == "active" and x != i else y.get("alias_of") or y.get("replaced_by")
            if x: r.error(f"{at}.{f}", "goes round in a circle: " + " > ".join([*seen, x]))
    for x in [*c.get("related", []), *c.get("split_into", [])]:
        if x not in lib.cards: r.error(at, f"links to {x!r}, which does not exist")


def check_attempt(lib, a, r):
    if not shape_ok(a, "attempt.schema.json", r): return
    at = f"attempt[{a['attempt_id']}]"
    for p in a["patterns"]:
        if not lib.card(p): r.error(at + ".patterns", f"no pattern revision {p!r}")
    if a.get("retry_of") and a["retry_of"] not in lib.attempts: r.error(at + ".retry_of", f"no attempt {a['retry_of']!r}")
    if a.get("stage") == "generated" and "generator" not in a: r.warn(at + ".generator", "unknown, so no lesson about the model can be drawn")
    if SECRET.search(json.dumps(a)): r.error(at, "holds a signed link, key or token. Give a plain reference to the file instead")


def check_verdict(lib, v, r):
    if not shape_ok(v, "verdict.schema.json", r): return
    at, a = f"review[{v['id']}@{v['revision']}]", lib.attempts.get(v["attempt"])
    if not a: r.error(at + ".attempt", f"no attempt {v['attempt']!r}"); return
    if a["execution"] != "rendered" and v["verdict"] not in ("pending", "unassessable"):
        r.error(at + ".verdict", f"the attempt is {a['execution']!r}: there is no picture to judge. Use unassessable")
    if v["verdict"] in ("successful", "mixed", "unsuccessful") and not v.get("inspected") and v["reviewer"] != "synthetic": r.error(at + ".inspected", "say what was really looked at")
    for i, f in enumerate(v["findings"]):
        if f.get("pattern_ref") and f["pattern_ref"] not in a["patterns"]: r.error(f"{at}.findings[{i}].pattern_ref", f"{f['pattern_ref']!r} was not used in {a['attempt_id']}")
        if f.get("scope") == "pattern" and not f.get("pattern_ref"): r.error(f"{at}.findings[{i}].pattern_ref", "name the pattern revision, or use another scope")
        if f.get("scope") == "generator" and "generator" not in a: r.error(f"{at}.findings[{i}].scope", "the attempt does not say which model made it")
    if SECRET.search(json.dumps(v)): r.error(at, "holds a signed link, key or token")


def check_ability(lib, a, r):
    if not shape_ok(a, "ability.schema.json", r): return
    at = f"ability[{a['id']}]"
    for i, e in enumerate(a["seen"]):
        s = lib.studies.get(e["source"])
        if not s and e["source"] != "owner" and e["source"] not in lib.attempts: r.error(f"{at}.seen[{i}].source", f"no study or attempt {e['source']!r}. If the owner named it, say owner")
        elif s and "range_s" not in e: r.error(f"{at}.seen[{i}].range_s", "say when it is seen in the video")
        elif s and not inside(e["range_s"], coverage(s)[0]): r.error(f"{at}.seen[{i}].range_s", "lies outside every reviewed range")
    if a.get("state") == "built" and not a.get("built_in"): r.error(at + ".built_in", "name the files that do it")


def check_record(lib, k, r):
    kind, d = k.split("/")[0], lib.data.get(k)
    if k == "words.json": ct.check_words(d, r)
    if kind == "patterns": check_pattern(d, r, lib.studies); shape_ok(d, "pattern.schema.json", Report()) and check_links(lib, d["id"], r)
    if kind == "studies": check_study(d, r)
    if kind == "abilities": check_ability(lib, d, r)
    if kind == "attempts": check_attempt(lib, d, r)
    if kind == "reviews": check_verdict(lib, d, r)
    if kind in ("patterns", "studies", "abilities") and not r.errors and d["id"] != k.split("/")[1][:-5]: r.error(k, f"holds the id {d['id']!r}")
    if kind in ("attempts", "reviews") and (d.get("synthetic") or d.get("reviewer") == "synthetic") and not lib.sandbox:
        r.error(k, "is made-up test data. It belongs in a sandbox library (cine.py init FOLDER --sandbox)")


# ---------- ingestion

def identity(source, project):
    """The same video under any link or file name is one source."""
    x = source["locator"].strip()
    m = re.search(r"(?:youtu\.be/|youtube(?:-nocookie)?\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|embed/|live/|v/))([\w-]{11})(?![\w-])", x)
    if m: return "youtube:" + m[1]
    path = Path(x).expanduser(); path = path if path.is_absolute() else Path(project) / path
    if source["kind"] == "file" and path.is_file(): return "sha256:" + file_sha(path)
    return "unresolved:" + x


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while part := f.read(1 << 20): h.update(part)
    return h.hexdigest()


def who(study, project): return study["source"].get("identity") or identity(study["source"], project)


def observation_id(o, mode): return "o" + sha(json.dumps([mode, o["topic"], *map(float, o["range_s"]), norm(o["seen"])]))[:8]


def likeness(a, b):
    """How much two cards share in purpose, mechanism and order of steps. Names and triggers do not count."""
    def share(x, y): return len(x & y) / max(1, min(len(x), len(y)))
    purpose = share(words_of(a["change"] + " " + a["summary"]), words_of(b["change"] + " " + b["summary"]))
    steps = share(words_of(" ".join(a["sequence"])), words_of(" ".join(b["sequence"])))
    order = SequenceMatcher(None, [norm(x) for x in a["sequence"]], [norm(x) for x in b["sequence"]]).ratio()
    return {"purpose": round(purpose, 2), "steps": round(steps, 2), "order": round(order, 2), "constraints": round(share(words_of(" ".join(a["requires"]) + " " + a["invariant"]), words_of(" ".join(b["requires"]) + " " + b["invariant"])), 2)}


def proof(e): return (e["source"], e["mode"], e.get("supports", "yes"))


def merge_study(lib, new, r, log):
    new = ct.tidy(lib, new, new["id"], log)
    mine = who(new, lib.project)
    old = next((s for s in lib.studies.values() if who(s, lib.project) == mine), None)
    clash = lib.studies.get(new["id"])
    if clash and clash is not old:
        r.error("study.id", f"{new['id']!r} is already the study of another source or another version of the file. Give this one its own id"); return None, 0
    if old and old["source"].get("revision") and new["source"].get("revision") and old["source"]["revision"] != new["source"]["revision"]:
        r.error("study.source.revision", "is another version of the source. Give it its own id"); return None, 0
    if old and old["id"] != new["id"]: log.append(f"same source as the study {old['id']}; added there, not as {new['id']}")
    if mine.startswith("unresolved:"): r.warn("study.source", "the file cannot be read here, so it is recognised by its name only")
    if not old:
        s = copy.deepcopy(new); s["source"]["identity"] = mine; s.pop("revision", None)
        for v in viewings(s):
            for o in s["observations"]:
                if o.get("viewing", "v1") == v["id"]: o["id"] = observation_id(o, v["access"]["mode"])
        log.append(f"create study {s['id']}: {len(s['observations'])} observations")
        return lib.put_record("studies", s["id"], s), 0
    s, same = copy.deepcopy(old), 0
    names = {}
    core = lambda a: tuple(a[k] for k in ("mode", "timestamps", "audio"))
    for v in viewings(new):
        home = next((x for x in viewings(s) if core(x["access"]) == core(v["access"])), None)
        if not home:
            home = {**copy.deepcopy(v), "id": f"v{len(viewings(s)) + 1}"}
            if new.get("media"): home.setdefault("media", new["media"])
            s.setdefault("viewings", []).append(home); log.append(f"update: another viewing {home['id']} ({v['access']['mode']}); the first stays as it was")
        else:
            for part in ("reviewed", "gaps"):
                for x in v.get(part, []):
                    if x not in home.setdefault(part, []): home[part].append(x); log.append(f"update: {part} + {x['range_s']}")
        names[v["id"]] = home
    level = {v["id"]: RANK[v["access"]["mode"]] for v in viewings(s)}
    for part in ("scenes", "beats", "shots"):
        have = {x["id"]: x for x in s[part]}
        for x in new[part]:
            x = copy.deepcopy(x); view = names[x.get("viewing", "v1")]["id"]
            if part == "shots" and view != "v1": x["viewing"] = view
            was = have.get(x["id"])
            if not was: s[part].append(x); log.append(f"update: {part} + {x['id']}")
            elif was == x or any(z["part"] == part and z["record"] == x for z in s.get("superseded", [])): same += 1
            elif level[view] > level[was.get("viewing", "v1")]:
                s.setdefault("superseded", []).append({"part": part, "record": was, "by_viewing": view}); s[part][s[part].index(was)] = x
                log.append(f"update: {part} {x['id']} corrected by {view}; the earlier record is kept in superseded")
            else: r.error(f"study.{part}[{x['id']}]", "differs from the stored one, and was not seen any better. Use a new id, or correct the stored study on purpose")
    before = list(s["observations"])
    for o in new["observations"]:
        o = copy.deepcopy(o); home = names[o.pop("viewing", "v1")]; view, mode = home["id"], home["access"]["mode"]
        if view != "v1": o["viewing"] = view
        peers = [x for x in s["observations"] if x["topic"] == o["topic"] and x.get("viewing", "v1") == view]
        twin = next((x for x in peers if norm(x["seen"]) == norm(o["seen"]) and overlap(x["range_s"], o["range_s"]) >= 0), None)
        if twin:
            a, b = min(twin["range_s"][0], o["range_s"][0]), max(twin["range_s"][1], o["range_s"][1])
            if [a, b] == twin["range_s"]: same += 1
            else: log.append(f"update: {o['topic']} {twin['range_s']} and {o['range_s']} say the same; joined to {[a, b]}"); twin["range_s"] = [a, b]
            continue
        o["id"] = observation_id(o, mode)
        for x in before:
            if x["topic"] != o["topic"] or overlap(x["range_s"], o["range_s"]) <= 0: continue
            if x.get("viewing", "v1") != view:
                if level[view] > level[x.get("viewing", "v1")] and "refines" not in o: o["refines"] = x.get("id") or observation_id(x, dict((v["id"], v) for v in viewings(s))[x.get("viewing", "v1")]["access"]["mode"])
            elif x["range_s"] == o["range_s"]: log.append(f"CONFLICT kept side by side: {o['topic']} at {o['range_s']}")
            else: log.append(f"ambiguous: {o['topic']} at {o['range_s']} overlaps {x['range_s']} with other words; both kept")
        s["observations"].append(o); log.append(f"update: observation + {o['topic']} {o['range_s']}" + (f", refines {o['refines']}" if "refines" in o else ""))
    if "title" in new["source"] and "title" not in s["source"]: s["source"]["title"] = new["source"]["title"]; log.append(f"update: title {new['source']['title']}")
    for g, v in new.get("labels", {}).items():
        have = s.get("labels", {}); want = have.get(g, v) if g == "cast" else [*have.get(g, []), *(w for w in v if w not in have.get(g, []))]
        if want != have.get(g): s["labels"] = {**have, g: want}; log.append(f"update: labels {g}: {want if g == 'cast' else ', '.join(want)}")
    if s == old: return old, same
    return lib.put_record("studies", s["id"], s), same


def ingest(lib, bundle):
    """Stage a study and its patterns. New patterns become candidates; nothing here revives or rewrites a card."""
    r, log = Report(), []
    given = bundle["study"]; check_study(given, r)
    if r.errors: return r, log, 0
    if not ct.part_ok(bundle.get("words", {}), "new", "words", r): return r, log, 0
    for g, v in bundle.get("words", {}).items():
        for w, also in v.items():
            if not ct.add_word(lib, g, w, also, given["id"], log): r.warn(f"words.{g}.{w}", "similar words for a word in use need the owner: cine.py words GROUP WORD --also ... --approved")
    study, same = merge_study(lib, given, r, log)
    if r.errors: return r, log, 0
    if rev(study) == 1 and (fault := ct.name_fault("studies", study)): r.warn(f"study {study['id']}", fault)
    label_gaps(lib, "studies", study, r)
    for c in bundle.get("patterns", []):
        c = copy.deepcopy(c)
        for e in c.get("evidence", []):
            if e.get("source") == given["id"]: e["source"] = study["id"]
        check_pattern({**c, "status": "candidate"}, r, lib.studies)
        if r.errors: return r, log, 0
        i = lib.canonical(c["id"])
        if i != c["id"]: log.append(f"{c['id']} is now part of {i}")
        old = lib.cards.get(i)
        if not old:
            near = {k: likeness(c, x) for k, x in lib.cards.items() if state(x) in ("active", "candidate")}
            close = sorted((k for k, x in near.items() if x["steps"] >= .4 or x["purpose"] >= .5), key=lambda k: -near[k]["steps"])
            for k in ("revision", "lifecycle", "replaced_by", "alias_of", "disabled", "retired"): c.pop(k, None)
            c = ct.tidy_triggers(lib, ct.tidy(lib, c, study["id"], log), log); c["status"] = "candidate"
            if fault := ct.name_fault("patterns", c): r.warn(f"pattern {i}", fault)
            label_gaps(lib, "patterns", c, r)
            if close: c["related"] = sorted({*c.get("related", []), *close})
            lib.put_record("patterns", i, c); log.append(f"create candidate {i}. It is offered only with --explore until the owner makes it active")
            for k in close: log.append(f"  ambiguous: may be the same mechanism as {k} {near[k]}. Kept apart and linked; compare them")
            continue
        if state(old) not in ("active", "candidate"):
            chain, to = lib.successor(i)
            log.append(f"{i} stays {state(old)}: {reason(old)}. The evidence is in the study only. " + (f"Current card: {to}" if to else "It has no replacement"))
            continue
        card, past = copy.deepcopy(old), list(lib.past("patterns", i).values())
        for e in c["evidence"]:
            if any(proof(e) == proof(x) and x["range_s"][0] <= e["range_s"][0] and e["range_s"][1] <= x["range_s"][1] for x in card["evidence"]): same += 1; continue
            card["evidence"].append(e); log.append(f"update {i}: evidence + {e['source']} {e['range_s']}")
            if e.get("supports") == "against": log.append(f"  CONFLICT: this speaks against {i}. Both are kept; its conditions need a look")
        known = {norm(text_of(v)) for x in past for v in x.get("variations", [])}
        for v in c.get("variations", []):
            if norm(text_of(v)) in known: same += 1; continue
            card.setdefault("variations", []).append({**(v if isinstance(v, dict) else {"text": v}), "source": study["id"], "proposed": True}); log.append(f"update {i}: proposed variation + {text_of(v)}")
        differ = {k: c[k] for k in ("change", "sequence", "invariant") if not any(x.get(k) == c[k] for x in past)}
        if differ and not any(all(x.get(k) == v for k, v in differ.items()) for x in card.get("conflicts", [])):
            card.setdefault("conflicts", []).append({**differ, "source": study["id"]}); log.append(f"update {i}: CONFLICT kept in conflicts: {', '.join(differ)}")
        if card != old: lib.put_record("patterns", i, card)
        else: same += 1
    for a in bundle.get("abilities", []): same += note_ability(lib, a, r, log, {given["id"]: study["id"]})
    return r, log, same


def label_gaps(lib, kind, x, r):
    if lack := ct.gaps(lib, kind, x): r.warn(f"labels of {x['id']}", "; ".join(lack) + ". See CATALOG.md")


def note_ability(lib, new, r, log, names=None):
    """Something the skill cannot do. It only goes on the list; the owner decides whether it is built."""
    before = len(r.errors)
    if not shape_ok(new, "ability.schema.json", r): return 0
    a = {k: copy.deepcopy(v) for k, v in new.items() if k not in ("state", "decisions", "built_in", "revision")}
    for e in a["seen"]: e["source"] = (names or {}).get(e["source"], e["source"])
    check_ability(lib, a, r)
    if len(r.errors) > before: return 0
    old = lib.abilities.get(a["id"])
    if not old:
        near = [k for k, x in lib.abilities.items() if len(words_of(a["summary"]) & words_of(x["summary"])) >= .5 * max(1, min(len(words_of(a["summary"])), len(words_of(x["summary"]))))]
        a = ct.tidy(lib, a, a["seen"][0]["source"], log); label_gaps(lib, "abilities", a, r)
        if fault := ct.name_fault("abilities", a): r.warn(f"ability {a['id']}", fault)
        lib.put_record("abilities", a["id"], {**a, "state": "proposed"}); log.append(f"missing ability {a['id']}: {a['title']}")
        for k in near: log.append(f"  ambiguous: may be the same as {k} ({lib.abilities[k]['state']}). If so, use that id")
        return 0
    more = [e for e in a["seen"] if not any(e["source"] == x["source"] and (e.get("range_s") == x.get("range_s")) for x in old["seen"])]
    if not more: return 1
    lib.put_record("abilities", a["id"], {**old, "seen": [*old["seen"], *more]})
    log.append(f"missing ability {a['id']} seen again" + {"declined": ". The owner declined it, so it is not asked again", "built": f". It was built already: {', '.join(old.get('built_in', []))}"}.get(old["state"], ""))
    return 0


# ---------- what waits for the owner

def waiting(lib, study=None):
    """New things that are recorded but not used until the owner agrees: missing abilities, new cards, new variations. With a study, only what came from it, and cards that name no source at all."""
    out = []
    when = lambda seen: ", ".join(e["source"] + (f" {e['range_s'][0]}-{e['range_s'][1]} s" if e.get("range_s") else "") for e in seen) or "made up, not seen"
    for i, c in lib.cards.items():
        if state(c) == "candidate" and (not study or not c["evidence"] or any(e["source"] == study for e in c["evidence"])):
            out.append({"id": i, "kind": "new pattern", "what": c["summary"], "seen": when(c["evidence"]), "where": f"library, patterns/{i}.json: offered in searches from then on"})
        if state(c) not in ("active", "candidate"): continue
        for n, v in enumerate(c.get("variations", []), 1):
            if isinstance(v, dict) and v.get("proposed") and study in (None, v.get("source")):
                out.append({"id": f"{i}#{n}", "kind": "new variation", "what": v["text"], "seen": v.get("source", "unknown"), "where": f"library, pattern {i}"})
    for i, a in lib.abilities.items():
        if a["state"] == "proposed" and (not study or any(e["source"] == study for e in a["seen"])):
            out.append({"id": i, "kind": f"missing ability, {a['kind']}", "what": f"{a['title']}. {a['summary']} Today: {a['lacks']}", "seen": when(a["seen"]), "where": f"skill, {', '.join(a['proposal']['where'])}: {a['proposal']['what']} ({a['proposal']['size']})"})
    for g, b in ct.words(lib)["groups"].items():
        for w, e in b["words"].items():
            if e.get("state") == "proposed" and study in (None, e.get("source")): out.append({"id": f"word:{w}", "kind": f"new word, {g}", "what": w + (f", also {', '.join(e['also'])}" if e.get("also") else ""), "seen": e.get("source", "unknown"), "where": f"library, words.json, group {g}"})
    return out


def decide(lib, yes, no, words, by):
    """The owner's answer. Yes puts a card or variation to use, or lets an ability be built. No keeps the record, so that it is not asked again."""
    log, open_, gone_ = [], {x["id"] for x in waiting(lib)}, {}
    if set(yes) & set(no): raise Refused(f"Both yes and no: {', '.join(sorted(set(yes) & set(no)))}")
    for i in dict.fromkeys([*yes, *no]):
        good, card, a = i in yes, i.partition("#")[0], lib.abilities.get(i)
        if a and (a["state"] == "proposed" or (a["state"], good) in (("declined", True), ("approved", False))):
            to = "approved" if good else "declined"
            lib.put_record("abilities", i, {**a, "state": to, "decisions": [*a.get("decisions", []), {"at": now(), "by": by, "to": to, "why": words}]}); log.append(f"{i}: {to}" + (f". Next: build it in {', '.join(a['proposal']['where'])}, test it, then cine.py built {i} FILES" if good else ""))
        elif i not in open_: raise Refused(f"{i!r} is not waiting for a decision. See cine.py waiting")
        elif i.startswith("word:"): ct.decide_word(lib, i[5:], good, log)
        elif "#" in i:
            c = lib.cards[card]; gone_.setdefault(card, copy.deepcopy(c["variations"])); v = gone_[card][int(i.partition("#")[2]) - 1]
            left = [({k: y for k, y in x.items() if k != "proposed"} if x == v else x) for x in c["variations"] if good or x != v]
            lib.put_record("patterns", card, {**c, "variations": left}); log.append(f"{card}: variation {'in use' if good else 'taken out'}: {v['text']}")
        else: log += change(lib, {"version": 1, "action": "status", "card": i, "status": "active" if good else "obsolete", "why": words}, by)[0]
    return log


def built(lib, i, files, by):
    a = lib.abilities.get(i)
    if not a: raise Refused(f"No missing ability {i!r}")
    if a["state"] != "approved": raise Refused(f"{i} is {a['state']}. Only what the owner approved is built")
    lost = [f for f in files if not (SKILL / f).is_file()]
    if lost: raise Refused(f"Not in the skill: {', '.join(lost)}")
    lib.put_record("abilities", i, {**a, "state": "built", "built_in": files, "decisions": [*a.get("decisions", []), {"at": now(), "by": by, "to": "built", "why": "in " + ", ".join(files)}]})
    return [f"{i}: built in {', '.join(files)}"]


def coverage(s):
    """What has been reviewed in any viewing, and what is still open."""
    seen = union(x["range_s"] for v in viewings(s) for x in v["reviewed"])
    end = next((m["duration_s"] for m in [s.get("media", {}), *(v.get("media", {}) for v in viewings(s))] if m.get("duration_s")), None)
    left, at = [], 0
    for a, b in seen:
        if a > at + 1e-6: left.append([at, a])
        at = max(at, b)
    if end and at < end - 1e-6: left.append([at, end])
    return seen, left, end


# ---------- attempts, reviews and what they teach

def record_attempt(lib, data):
    r, log, data = Report(), [], copy.deepcopy(data)
    review = data.pop("review", None)
    if review is not None and isinstance(review, dict): review = {"version": 1, "attempt": data.get("attempt_id"), **review}
    check_attempt(lib, data, r)
    if r.errors: return r, log
    i, old = data["attempt_id"], lib.attempts.get(data["attempt_id"])
    bare = lambda x: {k: v for k, v in x.items() if k not in ("revision", "at")}
    if not old:
        data.setdefault("at", now()); lib.put_record("attempts", i, data); log.append(f"attempt {i}: {data['execution']}")
        for k, x in lib.attempts.items():
            if k != i and data.get("output_ref") and x.get("output_ref") == data["output_ref"]: r.warn(f"attempt[{i}].output_ref", f"is also the output of {k}. If it is the same try, do not count it twice")
    elif bare(old) != bare(data):
        wrong = [k for k in bare(old) if data.get(k) != old[k] and not (k == "execution" and old[k] == "planned")]
        if wrong: r.error(f"attempt[{i}]", f"is already recorded with another {', '.join(wrong)}. A new try needs a new id"); return r, log
        lib.put_record("attempts", i, {**old, **bare(data)}); log.append(f"attempt {i}: {old['execution']} > {data['execution']}")
    if review is not None:
        r2, more = record_review(lib, review); r.errors += r2.errors; r.warnings += r2.warnings; log += more
    return r, log


def record_review(lib, v):
    r, log = Report(), []
    v = {**v}; v.setdefault("version", 1); check_verdict(lib, v, r)
    if r.errors: return r, log
    k, before = f"reviews/{v['id']}@{v['revision']}.json", sorted((x for x in lib.heads("reviews").values() if x["id"] == v["id"]), key=rev)
    if k in lib.data:
        if {**lib.data[k], "at": 0} != {**v, "at": 0}: r.error(f"review[{v['id']}]", f"revision {v['revision']} is already recorded. A correction is revision {rev(before[-1]) + 1}")
        return r, log
    if v["revision"] != (rev(before[-1]) + 1 if before else 1): r.error(f"review[{v['id']}].revision", f"must be {rev(before[-1]) + 1 if before else 1}"); return r, log
    if before and before[-1]["attempt"] != v["attempt"]: r.error(f"review[{v['id']}].attempt", "a correction stays with the same attempt"); return r, log
    v.setdefault("at", now()); lib.put(k, v)
    log.append(f"review {v['id']}@{v['revision']} of {v['attempt']}: {v['verdict']}" + (f", replaces @{v['revision'] - 1} in the totals" if before else ""))
    return r, log


def results(lib):
    """The effective result of every attempt. Corrected reviews count once; the owner's word decides; the rest may disagree."""
    out, latest = {}, {}
    for x in lib.heads("reviews").values():
        if x["id"] not in latest or rev(x) > rev(latest[x["id"]]): latest[x["id"]] = x
    for i, a in lib.attempts.items():
        views = sorted((x for x in latest.values() if x["attempt"] == i and (lib.sandbox or x["reviewer"] != "synthetic")), key=lambda x: (x.get("at", ""), x["id"]))
        judged = [x for x in views if x["verdict"] not in ("pending", "unassessable")]
        owner = [x for x in judged if x["reviewer"] == "owner"]
        verdicts = {x["verdict"] for x in judged}
        verdict = owner[-1]["verdict"] if owner else verdicts.pop() if len(verdicts) == 1 else "disputed" if verdicts else views[-1]["verdict"] if views else "pending"
        found = {}
        for x in judged:
            for f in x["findings"]:
                f = {**f, "scope": f.get("scope") or ("pattern" if f.get("pattern_ref") else "unknown"), "review": f"{x['id']}@{x['revision']}", "by": x["reviewer"]}
                found.setdefault((f["dimension"], f.get("pattern_ref"), f["scope"]), []).append(f)
        findings = []
        for same in found.values():
            mine = [f for f in same if f["by"] == "owner"]
            if mine: findings.append(mine[-1])
            elif len({f["result"] for f in same}) > 1: findings.append({**same[-1], "result": "disputed"})
            else: findings.append(same[-1])
        skip = ("test data" if a.get("synthetic") and not lib.sandbox else a["execution"] if a["execution"] != "rendered" else verdict if verdict in ("pending", "unassessable") else None)
        out[i] = {"attempt": a, "verdict": verdict, "skip": skip, "findings": findings, "reviews": len(views)}
    return out


def told(lib, res, card):
    """What one attempt says about one card: worked, mixed, failed, disputed, or None when nothing was attributed to it."""
    marks = {f["result"] for f in res["findings"] if f["scope"] == "pattern" and f.get("pattern_ref") and lib.canonical(split_ref(f["pattern_ref"])[0]) == card and f["result"] in ("pass", "partial", "fail", "disputed")}
    if not marks: return None
    if "disputed" in marks: return "disputed"
    return "worked" if marks == {"pass"} else "failed" if marks == {"fail"} else "mixed"


def model_of(a): return a.get("generator", {}).get("model", "unknown")
def same_model(a, model): return model is not None and model in (a.get("generator", {}).get("model"), a.get("generator", {}).get("adapter"))


def uses(lib, a, card): return next((p for p in a["patterns"] if lib.canonical(split_ref(p)[0]) == card), None)


def summary(lib, card, res=None):
    """Totals for a card by revision, model and project. Counts attempts, not reviews."""
    rows, total = {}, {"used": 0, "reviews": 0, "counted": 0, "worked": 0, "mixed": 0, "failed": 0, "disputed": 0, "unattributed": 0, "excluded": {}}
    for x in (res or results(lib)).values():
        a = x["attempt"]; pin = uses(lib, a, card)
        if not pin: continue
        total["used"] += 1; total["reviews"] += x["reviews"]
        if x["skip"]: total["excluded"][x["skip"]] = total["excluded"].get(x["skip"], 0) + 1; continue
        t = told(lib, x, card) or "unattributed"; total[t] += 1; total["counted"] += t in ("worked", "mixed", "failed")
        row = rows.setdefault((pin, model_of(a), a["shot_ref"].split("/")[0]), {}); row.setdefault(t, []).append(a["attempt_id"])
    return total, rows


def record_for(lib, card, model, res):
    """Ranking rule: (worked - failed) / counted, for the present guidance and, if known, this model. Under three attempts it is 0."""
    now_, n = guidance(lib.cards[card]), []
    for x in res.values():
        pin = uses(lib, x["attempt"], card)
        if x["skip"] or not pin or (model and not same_model(x["attempt"], model)): continue
        was = lib.card(pin); t = told(lib, x, card)
        if was and t in ("worked", "mixed", "failed") and (guidance(was) == now_ or split_ref(pin)[0] != card): n.append({"worked": 1, "mixed": 0, "failed": -1}[t])
    return (round(sum(n) / len(n), 2) if len(n) >= 3 else 0), len(n)


def lessons(lib, cards, model=None, project=None, res=None, limit=6):
    """Warnings for the next plan, each held to where it applies."""
    res, out = res or results(lib), {}
    order = sorted((x for x in res.values() if not x["skip"]), key=lambda x: (x["attempt"].get("at", ""), x["attempt"]["attempt_id"]))
    for n, x in enumerate(order):
        a = x["attempt"]; shared = [c for c in cards if uses(lib, a, c)]
        for f in x["findings"]:
            if f["result"] not in ("partial", "fail"): continue
            scope, on = f["scope"], lib.canonical(split_ref(f["pattern_ref"])[0]) if f.get("pattern_ref") else None
            if scope == "pattern": ok, where = on in cards, f"pattern {f['pattern_ref']}"
            elif scope in ("generator", "prompt"): ok, where = same_model(a, model), f"model {model_of(a)}" if scope == "generator" else f"prompts for {model_of(a)}"
            elif scope in ("project", "character"): ok, where = project == a["shot_ref"].split("/")[0], f"project {project}"
            else: ok, where = bool(shared), {"compositing": "compositing, not the pattern", "editor": "export, not the pattern", "unknown": "cause unknown"}[scope]
            if not ok: continue
            later = next((y["attempt"]["attempt_id"] for y in order[n + 1:] if y["attempt"]["shot_ref"].split("@")[0] == a["shot_ref"].split("@")[0]
                          and any(g["dimension"] == f["dimension"] and g["result"] == "pass" for g in y["findings"])), None)
            key = (where, f["dimension"], norm(f.get("observed", "")))
            row = out.setdefault(key, {"where": where, "dimension": f["dimension"], "result": f["result"], "observed": f.get("observed", "no description"), "do": f.get("adjust") or f.get("next_test"), "attempts": [], "later": None})
            row["attempts"].append(a["attempt_id"]); row["later"] = later
    return list(out.values())[-limit:]


def lesson_text(x):
    return f"[{x['where']}] {x['dimension']} {x['result']} in {', '.join(x['attempts'])}: {x['observed']}" + (f" Next: {x['do']}" if x["do"] else "") + (f" (passed later in {x['later']})" if x["later"] else "")


def recurring(lib, res):
    """Findings that came back. Each is a proposal to look at, never a change by itself."""
    groups = {}
    for x in res.values():
        if x["skip"]: continue
        for f in x["findings"]:
            on = lib.canonical(split_ref(f["pattern_ref"])[0]) if f.get("pattern_ref") else model_of(x["attempt"]) if f["scope"] in ("generator", "prompt") else x["attempt"]["shot_ref"].split("/")[0]
            g = groups.setdefault((f["scope"], on, f["dimension"]), {"for": set(), "against": set()})
            if f["result"] in ("fail", "partial"): g["for"].add(x["attempt"]["attempt_id"])
            if f["result"] == "pass": g["against"].add(x["attempt"]["attempt_id"])
    say = {"pattern": "propose a scoped variation, or a look at retiring it", "generator": "propose a tip in the model's guide", "prompt": "propose a tip in the model's guide", "compositing": "plan another way of compositing", "editor": "mend the export"}
    return [f"{s} {on}, {d}: failed in {', '.join(sorted(g['for']))}; passed in {', '.join(sorted(g['against'])) or 'none'}. Next: {say.get(s, 'note it for the next plan')}"
            for (s, on, d), g in sorted(groups.items()) if len(g["for"]) > 1]


# ---------- index and retrieval

def index_rows(lib):
    out, res = [], results(lib)
    for i, c in lib.cards.items():
        if not shape_ok(c, "pattern.schema.json", Report()): continue      # Never offered; the audit names it.
        t = summary(lib, i, res)[0]
        row = {"id": i, "revision": rev(c), "status": state(c), "summary": c["summary"], "change": c["change"], "triggers": c["triggers"], "requires": c["requires"], "cast_min": c["cast_min"], "origin": c["origin"],
               "sources": len({e["source"] for e in c["evidence"] if e.get("supports", "yes") == "yes"}), "path": f"patterns/{i}.json"}
        if c.get("limits"): row["limits"] = c["limits"]
        if c.get("related"): row["related"] = c["related"]
        if c.get("labels"): row["labels"] = [w for g in ct.GROUPS for w in c["labels"].get(g, [])]
        names = sorted(k for k in lib.cards if k != i and lib.canonical(k) == i)
        if names: row["aliases"] = names
        if t["used"]: row["outcomes"] = {k: t[k] for k in ("counted", "worked", "mixed", "failed")}
        out.append(row)
    return out


def source_digest(lib): return sha(json.dumps({k: x for k, x in lib.files.items() if k.split("/")[0] in ("patterns", "attempts", "reviews", "library.json")}, sort_keys=True))[:16]


def index_text(lib):
    return "\n".join(json.dumps(x, ensure_ascii=False) for x in [{"index": INDEX, "source": source_digest(lib)}, *index_rows(lib)]) + "\n"


def index_fresh(lib):
    first = lib.files.get("index.jsonl", "").partition("\n")[0]
    try: return json.loads(first) == {"index": INDEX, "source": source_digest(lib)}
    except ValueError: return False


def unmet(row, q):
    """The hard limits of a card that this beat does not meet."""
    out, lim = [], row.get("limits", {})
    if q.get("cast") is not None and row["cast_min"] > q["cast"]: out.append(f"needs a cast of {row['cast_min']}")
    if q.get("seconds") is not None and lim.get("min_seconds", 0) > q["seconds"]: out.append(f"needs {lim['min_seconds']} s")
    if q.get("camera") and lim.get("camera") and q["camera"] not in lim["camera"]: out.append(f"needs a camera that is {' or '.join(lim['camera'])}")
    if q.get("graphics") == "none" and lim.get("graphics") == "required": out.append("needs a graphic")
    if q.get("graphics") == "required" and lim.get("graphics") == "none": out.append("must have no graphic")
    if q.get("setting") and lim.get("setting") and norm(q["setting"]) not in map(norm, lim["setting"]): out.append(f"needs the setting {' or '.join(lim['setting'])}")
    if q.get("editor") is not None and set(lim.get("editor", [])) - set(q["editor"]): out.append(f"needs {', '.join(sorted(set(lim['editor']) - set(q['editor'])))} in the editor")
    return out


def offered(row, q): return row["status"] == "active" or (row["status"] == "candidate" and bool(q.get("explore")))


def find(lib, words, limit=None, prefer=(), **q):
    """Filter first, then rank by fit, then by record, then by sources, then by id. The only way cards are recommended."""
    note = None
    if index_fresh(lib): rows = [json.loads(x) for x in lib.files["index.jsonl"].splitlines()[1:]]
    else: rows, note = index_rows(lib), "The index is out of date; the records themselves were used. Mend it with: cine.py index"
    limit = limit or lib.config.get("limit", 3)
    asked, soft, res = {norm(w) for w in words}, {norm(w) for w in prefer}, results(lib)
    tokens = {t for w in asked for t in w.split()} - COMMON
    chosen, left, lex = [], [], ct.lexicon(lib)
    main = lambda w: lex.get(norm(w), (None, norm(w)))[1]
    wanted = {main(w): w for w in sorted(asked | tokens)}       # A similar word finds the agreed one.
    for x in rows:
        hits = [t if norm(t) in asked or set(norm(t).split()) & tokens else f"{t} (for {wanted[main(t)]})" for t in x["triggers"] if norm(t) in asked or set(norm(t).split()) & tokens or main(t) in wanted]
        side = [w for w in x.get("labels", []) if main(w) in wanted]
        plain = side + sorted((tokens & words_of(x["summary"] + " " + x["change"] + " " + " ".join(x["requires"]))) - set(side))
        fit = 3 * len(hits) + len(plain)
        if not fit or not offered(x, q): continue
        no = unmet(x, q)
        if no: left.append(f"{x['id']} {', '.join(no)}"); continue
        fit += sum(1 for w in soft if w in norm(json.dumps(x)))
        good, n = record_for(lib, x["id"], q.get("model"), res)
        chosen.append(((-fit, -good, -x["sources"], x["id"]), x, hits + plain, good, n))
    chosen.sort(key=lambda y: y[0])
    out, by = [], {x["id"]: x for x in rows}
    for _, x, why, good, n in chosen[:limit]:
        c = lib.cards[x["id"]]
        mood = tokens | {t for w in soft for t in w.split()} | ({"without", "graphics"} if q.get("graphics") == "none" else set())
        options = [(k, f"{k}: {v}") for k, v in c.get("options", {}).items()] + [(v.get("when") or v["text"] if isinstance(v, dict) else v, text_of(v) + (" (proposed, not yet approved)" if isinstance(v, dict) and v.get("proposed") else "")) for v in c.get("variations", []) if q.get("explore") or not (isinstance(v, dict) and v.get("proposed"))]
        options = [(len(set(norm(when).split()) & mood), text) for when, text in options]      # Only for the mood or condition that was asked for.
        out.append({"ref": f"{x['id']}@{x['revision']}", "id": x["id"], "status": x["status"], "origin": x["origin"], "summary": x["summary"], "path": str(lib.root / x["path"]), "why": why, "keep": c["invariant"], "requires": c["requires"],
                    "variation": max(options)[1] if options and max(options)[0] else None,
                    "record": good, "sample": n, "outcomes": x.get("outcomes"), "related": [k for k in x.get("related", []) if k in by and offered(by[k], q) and not unmet(by[k], q)],
                    "challenged": sum(e.get("supports") == "against" for e in c["evidence"]) + len(c.get("conflicts", []))})
    direct = [gone(lib, i, q, by) for i in lib.cards if norm(i) in asked and state(lib.cards[i]) not in ("active", "candidate")]
    return {"chosen": out, "left_out": left, "direct": direct, "lessons": lessons(lib, [x["id"] for x in out], q.get("model"), q.get("project"), res), "note": note,
            "known": sorted({t for x in rows if offered(x, q) for t in x["triggers"]})}


def gone(lib, i, q=None, by=None):
    """What to say about a card that is no longer offered."""
    c = lib.cards[i]; chain, to = lib.successor(i)
    text = f"{i} is {state(c)}: {reason(c)}. "
    if c.get("split_into"): return text + f"It was split into {', '.join(c['split_into'])}. Choose by: {c.get('split_criteria', 'their requires')}"
    if not to: return text + "It has no replacement."
    no = unmet((by or {x["id"]: x for x in index_rows(lib)})[to], q or {})
    return text + f"Current card: {' > '.join(chain)}@{rev(lib.cards[to])}" + (f", but it {', '.join(no)}" if no else "")


# ---------- changing established cards

def impact(lib, ids):
    """Who uses these cards: attempts, other cards, and the plans of the project."""
    out = []
    for i in ids:
        used = [a for a, x in lib.attempts.items() if uses(lib, x, i) or any(split_ref(p)[0] == i for p in x["patterns"])]
        if used: out.append(f"{i} is pinned in {len(used)} attempts: {', '.join(used[:8])}")
        links = [k for k, c in lib.cards.items() if k != i and i in (c.get("replaced_by"), c.get("alias_of"), *c.get("related", []))]
        if links: out.append(f"{i} is linked from {', '.join(links)}")
        for path, plan in plans(lib):
            beats = [b["id"] for b in plan.get("beats", []) if i in (split_ref(p)[0] for p in b.get("patterns", []))]
            if beats: out.append(f"{i} is used in {path}, beats {', '.join(beats)}")
    return out or ["no attempt, card or plan uses it"]


def plans(lib):
    out = []
    for pattern in lib.config.get("plans", ["films/*/direction/plan.json"]):
        for p in sorted(lib.project.glob(pattern)):
            with contextlib.suppress(ValueError, OSError): out.append((p, json.loads(p.read_text())))
    return out


def current(lib, r):
    i, n = split_ref(r); c = lib.cards.get(i)
    if not c: raise Refused(f"No pattern {i!r}")
    if n and n != rev(c): raise Refused(f"{i} is now @{rev(c)}, this change was made for @{n}. Look again before changing it")
    return c


def move(card, to, why, by, **links):
    """A lifecycle step. Old routing goes away; the event stays."""
    out = {k: v for k, v in card.items() if k not in ("replaced_by", "alias_of", "split_into", "split_criteria", "retired", "disabled")}
    links = {k: v for k, v in links.items() if v}
    out["status"] = to; out.update(links)
    out["lifecycle"] = [*card.get("lifecycle", []), {"at": now(), "by": by, "from": state(card), "to": to, "why": why, **{k: v for k, v in links.items() if k in ("replaced_by", "alias_of")}}]
    return out


def change(lib, d, by):
    """Stage one change. Returns what will happen, and whether it touches established guidance."""
    r = Report()
    if not shape_ok(d, "change.schema.json", r): raise Refused("\n".join(r.errors))
    act, why, log = d["action"], d["why"], []
    need = {"edit": ("card",), "status": ("card", "status"), "merge": ("keep", "drop"), "split": ("card", "into", "criteria"), "restore": ("card", "to")}[act]
    for k in need:
        if k not in d: raise Refused(f"change.{k}: needed for {act}")
    if act == "edit":
        c = current(lib, d["card"]); new = copy.deepcopy(c); i = c["id"]
        for k, v in {**d.get("set", {}), **d.get("add", {})}.items():
            if k not in (*GUIDANCE, "related", "labels"): raise Refused(f"change: {k!r} cannot be edited. Status has its own command; evidence comes from studies")
        new.update(d.get("set", {}))
        for k, items in d.get("add", {}).items():
            have = [x for x in new.get(k, []) if k != "variations" or norm(text_of(x)) not in {norm(text_of(y)) for y in items}]
            new[k] = have + [x for x in items if x not in have]
        if new == c: return ["unchanged"], False
        for k in GUIDANCE:
            if new.get(k) != c.get(k): log.append(f"{i} {k}: {json.dumps(c.get(k), ensure_ascii=False)} > {json.dumps(new.get(k), ensure_ascii=False)}")
        lib.put_record("patterns", i, new); return log + impact(lib, [i]), state(c) != "candidate"
    if act == "status":
        c = current(lib, d["card"]); i, to, new = c["id"], d["status"], d.get("replaced_by")
        if to == state(c) and new == c.get("replaced_by"): return ["unchanged"], False
        if new:
            if to not in ("deprecated", "obsolete"): raise Refused("Only a deprecated or obsolete card has a replacement")
            if new == i: raise Refused("replaced_by: a card cannot replace itself")
            if new not in lib.cards: raise Refused(f"replaced_by: no pattern {new!r}")
            chain, end = lib.successor(new)
            if i in chain[:-1] or (i == chain[-1] and end) or any(lib.cards[x].get("replaced_by") == i or lib.cards[x].get("alias_of") == i for x in chain if state(lib.cards[x]) != "active"): raise Refused("replaced_by: goes round in a circle: " + " > ".join([i, *chain, *([i] if chain[-1] != i else [])]))
            if not end: raise Refused(f"replaced_by: {' > '.join(chain)} leads to no active card")
            n = lib.cards[new]
            if not d.get("why_it_fits"):
                if not set(map(norm, n["triggers"])) & set(map(norm, c["triggers"])): raise Refused(f"replaced_by: {new} shares no trigger with {i}. If it does serve the same need, say how in why_it_fits")
                if n["cast_min"] > c["cast_min"]: raise Refused(f"replaced_by: {new} needs a cast of {n['cast_min']}, {i} only {c['cast_min']}. If it still fits, say how in why_it_fits")
        lib.put_record("patterns", i, move(c, to, why + (f" ({d['why_it_fits']})" if d.get("why_it_fits") else ""), by, replaced_by=new))
        log.append(f"{i}@{rev(c)} > @{rev(lib.cards[i])}: {state(c)} > {to}")
        if to in ("deprecated", "obsolete"): log.append(gone(lib, i))
        for k in lib.cards:
            if k != i and i in lib.successor(k)[0] and state(lib.cards[k]) not in ("active", "candidate") and not lib.successor(k)[1]: log.append(f"{k} led to {i} and now has no replacement")
        return log + impact(lib, [i]), state(c) != "candidate" or to == "active"
    if act == "merge":
        a, b = current(lib, d["keep"]), current(lib, d["drop"])
        if a["id"] == b["id"]: raise Refused("A card cannot be merged with itself")
        if state(a) != "active": raise Refused(f"{a['id']} is {state(a)}; keep an active card")
        new = copy.deepcopy(a); log.append(f"alike: {likeness(a, b)}")
        for e in b["evidence"]:
            if e not in new["evidence"]: new["evidence"].append(e); log.append(f"{a['id']}: evidence + {e['source']} {e['range_s']}")
        for k in ("triggers", "avoid", "variations"):
            for x in b.get(k, []):
                if norm(text_of(x)) not in {norm(text_of(y)) for y in new.get(k, [])}: new.setdefault(k, []).append(x); log.append(f"{a['id']}: {k} + {text_of(x)}")
        differ = {k: b[k] for k in ("change", "sequence", "invariant") if b[k] != a[k]}
        if differ: new.setdefault("conflicts", []).append({**differ, "source": ref(b)}); log.append(f"{a['id']}: the other account of {', '.join(differ)} is kept in conflicts")
        if b["cast_min"] != a["cast_min"] or b.get("limits") != a.get("limits"): log.append(f"different limits: {a['id']} keeps its own")
        new["related"] = [x for x in new.get("related", []) if x != b["id"]]
        if not new["related"]: new.pop("related")
        lib.put_record("patterns", a["id"], new); lib.put_record("patterns", b["id"], move(b, "obsolete", why, by, alias_of=a["id"]))
        return log + [f"{ref(b)} becomes another name of {a['id']}; its pins still resolve"] + impact(lib, [a["id"], b["id"]]), True
    if act == "split":
        c = current(lib, d["card"]); names = []
        for x in d["into"]:
            if x.get("id") in lib.cards: raise Refused(f"The id {x['id']!r} was used before. Ids are never used twice")
            x = {**copy.deepcopy(x), "status": state(c)}; check_pattern(x, r, lib.studies)
            if r.errors: raise Refused("\n".join(r.errors))
            x["lifecycle"] = [{"at": now(), "by": by, "to": x["status"], "why": f"split from {ref(c)}: {why}"}]
            lib.put_record("patterns", x["id"], x); names.append(x["id"]); log.append(f"create {x['id']}@1")
        lib.put_record("patterns", c["id"], move(c, "obsolete", why, by, split_into=names, split_criteria=d["criteria"]))
        return log + [gone(lib, c["id"])] + impact(lib, [c["id"]]), True
    c = current(lib, d["card"]); was = lib.card(f"{c['id']}@{d['to']}")      # restore
    if not was: raise Refused(f"No revision {d['to']} of {c['id']}. Kept: {', '.join(map(str, lib.past('patterns', c['id'])))}")
    lib.put_record("patterns", c["id"], brought_back(was, c, why, by))
    return [f"{ref(c)} > @{rev(lib.cards[c['id']])} with the content and status of @{d['to']} ({state(was)}). Later revisions stay in history"] + impact(lib, [c["id"]]), True


def brought_back(was, head, why, by):
    out = {k: v for k, v in was.items() if k != "lifecycle"}
    out["lifecycle"] = [*head.get("lifecycle", []), {"at": now(), "by": by, "from": state(head), "to": state(was), "why": f"restored from @{rev(was)}: {why}", **{k: was[k] for k in ("replaced_by", "alias_of") if k in was}}]
    out.setdefault("status", state(was))
    return out


# ---------- upkeep

def init(root, sandbox=False, starter=True, by="agent"):
    root = Path(root).resolve()
    if root.exists() and any(root.iterdir()): raise Refused(f"{root} is not empty")
    files = {}
    if starter:
        for p in sorted((SKILL / "examples" / "starter-library").rglob("*.json")): files[str(p.relative_to(SKILL / "examples" / "starter-library"))] = p.read_text()
    return create(root, files, sandbox, by, "init", "a new library")


def create(root, files, sandbox, by, action, why):
    lib = Library(root, files); lib.base = {}; lib.token = lib.digest({})
    log = upgrade(lib, by); lib.put("library.json", {**lib.config, **({"sandbox": True} if sandbox else {})})
    root.mkdir(parents=True, exist_ok=True)
    for k in ("patterns", "studies"): (root / k).mkdir(exist_ok=True)
    lib.commit(action, why, by, recover="remove the folder")
    return lib, log


def upgrade(lib, by):
    """Stage the present layout. Adds what is missing, keeps everything that is there, and does nothing the second time."""
    log = []
    if not lib.migrated:
        lib.put("library.json", {"format": FORMAT, "project": "..", "limit": 3, "plans": ["films/*/direction/plan.json"], **{k: v for k, v in lib.config.items() if k != "format"}}); log.append("library.json: layout 2")
    if "words.json" not in lib.files: lib.put("words.json", ct.starter()); lib.put("history/words/words@1.json", ct.starter()); log.append("words.json: the starter word list")
    for i, s in lib.studies.items():
        r = Report(); check_study(s, r) if isinstance(s, dict) else None
        if r.errors: log.append(f"study {i}: left alone, it needs repair: {r.errors[0]}"); continue
        new = copy.deepcopy(s); new.setdefault("revision", 1)
        new["source"].setdefault("identity", identity(s["source"], lib.project))
        modes = {v["id"]: v["access"]["mode"] for v in viewings(s)}
        for o in new["observations"]: o.setdefault("id", observation_id(o, modes.get(o.get("viewing", "v1"), "none")))
        if new != s: lib.put(f"studies/{i}.json", new); log.append(f"study {i}: identity, revision and observation ids added")
        if f"history/studies/{i}@{rev(new)}.json" not in lib.files: lib.put(f"history/studies/{i}@{rev(new)}.json", new)
    for i, c in lib.cards.items():
        r = Report(); check_record(lib, f"patterns/{i}.json", r)
        if r.errors: log.append(f"pattern {i}: left alone, it needs repair and is not offered until then: {r.errors[0]}" if state(c) == "unknown" else f"pattern {i}: left alone, it needs repair: {r.errors[0]}"); continue
        new = copy.deepcopy(c); new.setdefault("revision", 1)
        new["status"] = state(c)
        old = c.get("retired")
        if old and "lifecycle" not in c:
            new["lifecycle"] = [{"at": old.get("date", now()), "by": "unknown", "from": "active", "to": "obsolete", "why": old["why"]}]
            if old.get("replaced_by"): new["replaced_by"] = old["replaced_by"]
        if new != c: lib.put(f"patterns/{i}.json", new); log.append(f"pattern {i}: revision {rev(new)}, {new.get('status')}")
        if f"history/patterns/{i}@{rev(new)}.json" not in lib.files: lib.put(f"history/patterns/{i}@{rev(new)}.json", new)
    return log


def adopt(lib):
    """Cards and studies changed by hand get a revision of their own, so that old pins keep their meaning."""
    log = []
    for kind in ("patterns", "studies", "abilities"):
        for i, x in lib.heads(kind).items():
            kept = lib.data.get(f"history/{kind}/{i}@{rev(x)}.json")
            if kept is None: lib.put(f"history/{kind}/{i}@{rev(x)}.json", x); log.append(f"{i}@{rev(x)}: snapshot was missing, now kept")
            elif kept != x: new = lib.put_record(kind, i, x); log.append(f"{i}: edited by hand, now @{rev(new)}")
    return log


def pack(lib, folder=None):
    """A zip of the whole library, read back before it is trusted."""
    folder = Path(folder) if folder else lib.root.parent / (NAME + "-backups")
    folder.mkdir(parents=True, exist_ok=True)
    stem, n = f"{lib.root.name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}", 0
    while (path := folder / f"{stem}{f'-{n}' if n else ''}.zip").exists(): n += 1
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED) as z:
        for k in sorted(lib.base): z.writestr(k, lib.base[k])
    if unpack(path) != lib.base: raise Refused(f"{path} could not be read back")
    return path


def unpack(path):
    try:
        with zipfile.ZipFile(path) as z:
            files = {k: z.read(k).decode() for k in z.namelist() if not k.endswith("/")}
    except (zipfile.BadZipFile, OSError, ValueError) as e: raise Refused(f"{path}: {e}")
    if "library.json" not in files and not any(k.startswith("patterns/") for k in files): raise Refused(f"{path} is not a backup of a library")
    return files


def go_back(lib, files, why, by):
    """Stage the cards and studies of a backup as new revisions. Later attempts, reviews and history stay."""
    old, log = Library(lib.root, files), []
    if old.broken: raise Refused(f"The backup is damaged: {', '.join(old.broken)}")
    if not old.migrated: upgrade(old, by)
    for k, x in old.files.items():
        if k.split("/")[0] in ("history", "abilities", "attempts", "reviews") and (k not in lib.files or k in lib.broken): lib.files[k] = x; lib.parse(k, x); log.append(f"{k}: was missing or damaged, brought back")
    if not isinstance(lib.data.get("library.json"), dict) and "library.json" in old.data: lib.put("library.json", old.data["library.json"]); log.append("library.json: brought back")
    if not isinstance(lib.data.get("words.json"), dict) and "words.json" in old.data: lib.put("words.json", old.data["words.json"]); log.append("words.json: brought back")
    plain = lambda x: {k: v for k, v in x.items() if k not in ("revision", "lifecycle")}
    for kind in ("studies", "patterns"):
        for i, x in old.heads(kind).items():
            k = f"{kind}/{i}.json"; head = lib.data.get(k)
            if k in lib.broken or not head: lib.files[k] = old.files[k]; lib.parse(k, old.files[k]); head = None
            if not head:
                last = lib.past(kind, i); lib.data.pop(k, None)
                n = max(last, default=0) + 1
                lib.put(k, {**x, "revision": n}); lib.put(f"history/{kind}/{i}@{n}.json", lib.data[k]); log.append(f"{i}: was missing or damaged, brought back as @{n}")
            elif plain(head) != plain(x):
                new = lib.put_record(kind, i, brought_back(x, head, why, by) if kind == "patterns" else x); log.append(f"{i}@{rev(head)} > @{rev(new)} with the content of @{rev(x)}")
    for i, c in lib.cards.items():
        if i not in old.cards and state(c) in ("active", "candidate"): lib.put_record("patterns", i, move(c, "obsolete", f"not in the restored backup: {why}", by)); log.append(f"{i}: came later, now obsolete. Reactivate it if it is wanted")
    return log


def audit(lib):
    """Look at everything, change nothing. Rows: severity, ids, what, remedy, whether a command may do it alone."""
    out = []
    add = lambda sev, ids, what, fix, auto=False: out.append({"severity": sev, "ids": ids, "what": what, "fix": fix, "automatic": auto})
    for k, e in lib.broken.items(): add("error", [k], f"not valid JSON, {e}", "cine.py restore BACKUP, or mend it by hand")
    if not lib.migrated: add("warning", ["library.json"], "old layout; it can be read but not written", "cine.py migrate --write", True)
    if (lib.root / ".txn").exists(): add("warning", [".txn"], "a write was interrupted", "the next write completes or clears it", True)
    for k in sorted(lib.data):
        if k.split("/")[0] not in ("patterns", "studies", "abilities", "attempts", "reviews"): continue
        r = Report()
        try: check_record(lib, k, r)
        except (KeyError, TypeError, AttributeError) as e: r.error(k, f"is incomplete ({e})")
        for e in r.errors:
            test = "test data" in e
            add("error", [k.split("/")[1][:-5]], e, "move it to a sandbox library" if test else "cine.py status ID --replaced-by OTHER, or reactivate" if "circle" in e or "replaced_by" in e else "correct the record, or cine.py restore")
        for w in r.warnings: add("info", [k.split("/")[1][:-5]], w, "nothing needed")
    if isinstance(lib.data.get("words.json"), dict):
        r = Report(); ct.check_words(lib.data["words.json"], r)
        for e in r.errors: add("error", ["words.json"], e, "correct the list, or cine.py restore BACKUP")
        if not r.errors:
            with contextlib.suppress(KeyError, TypeError, AttributeError):      # Damaged records are named above.
                for k, i, lack in ct.shelves(lib)[3]: add("info", [i], f"not fully catalogued: {'; '.join(lack)}", "cine.py label")
    elif "words.json" not in lib.broken: add("info", ["words.json"], "there is no word list", "cine.py migrate --write", True)
    for i, c in lib.cards.items():
        proofs = [(proof(e), *map(float, e["range_s"])) for e in c.get("evidence", []) if isinstance(e, dict) and {"source", "mode", "range_s"} <= e.keys()]
        for p in sorted({p for p in proofs if proofs.count(p) > 1}): add("warning", [i], f"the same evidence twice: {p[0][0]} {list(p[1:])}", "remove one copy, then cine.py index")
        if c.get("status") == "active" and (c.get("disabled") or "retired" in c or c.get("replaced_by") or c.get("alias_of")): add("error", [i], "is marked active and withdrawn at the same time; it is not offered" if state(c) != "active" else "is active but still names a replacement", "cine.py status ID active|obsolete --why ...")
        if state(c) in ("deprecated", "obsolete") and c.get("replaced_by") and not lib.successor(i)[1]: add("warning", [i], "its replacement leads to no active card", "choose another, or none")
    for i, a in lib.abilities.items():
        lost = [f for f in a.get("built_in", []) if not (SKILL / f).is_file()] if a.get("state") == "built" else []
        if lost: add("warning", [i], f"was built, but this skill lacks {', '.join(lost)}", "bring the files back, or build it again")
    for kind in ("patterns", "studies", "abilities", "attempts"):
        for i, x in lib.heads(kind).items():
            kept = lib.data.get(f"history/{kind}/{i}@{rev(x)}.json")
            if lib.migrated and kept != x: add("warning", [i], "was changed by hand without a new revision" if kept else "its present revision is not in history", "cine.py index", True)
            lost = set(range(1, rev(x) + 1)) - set(lib.past(kind, i))
            if lost: add("error", [i], f"missing revisions {sorted(lost)}", "cine.py restore BACKUP")
    outs, seen = {}, {}
    for i, a in lib.attempts.items():
        if a.get("output_ref"): outs.setdefault(a["output_ref"], []).append(i)
    for o, ids in outs.items():
        if len(ids) > 1: add("warning", ids, f"share one output, {o}; it may be counted twice", "keep one, mark the other as cancelled")
    for x in lib.heads("reviews").values():
        if {"attempt", "reviewer", "findings", "id"} <= x.keys(): seen.setdefault((x["attempt"], x["reviewer"], json.dumps(x["findings"], sort_keys=True)), set()).add(x["id"])
    for (a, *_), ids in seen.items():
        if len(ids) > 1: add("warning", sorted(ids), f"are the same review of {a} under two ids", "correct one to unassessable")
    for path, plan in plans(lib):
        for b in plan.get("beats", []):
            for p in b.get("patterns", []):
                if not lib.card(p): add("error", [p], f"is named in {path}, beat {b.get('id')}, but does not exist", "cine.py replan")
    for i, s in lib.studies.items():
        x = s.get("source", {}); path = lib.project / x.get("locator", "")
        if x.get("kind") != "file": continue
        if not path.is_file(): add("info", [i], f"its video is not on this machine: {x.get('locator')}", "nothing needed; the study stands")
        elif x.get("identity", "").startswith("sha256:") and x["identity"] != "sha256:" + file_sha(path): add("warning", [i], f"{x['locator']} is no longer the video that was studied", "study the new one under its own id")
    for i, a in lib.attempts.items():
        for k in ("output_ref", "conditioning_ref"):
            if a.get(k) and "/" in a[k] and "@" not in a[k] and "://" not in a[k] and not (lib.project / a[k]).exists(): add("info", [i], f"{k} is not on this machine: {a[k]}", "nothing needed")
    if not lib.broken and not index_fresh(lib): add("warning", ["index.jsonl"], "is out of date; searches use the records until it is mended", "cine.py index", True)
    elif not lib.broken and lib.files["index.jsonl"] != index_text(lib): add("error", ["index.jsonl"], "does not match the records", "cine.py index", True)
    if not lib.broken:
        for t in sorted({t for c in lib.cards.values() for t in c.get("triggers", [])}):
            for x in find(lib, [t], limit=99)["chosen"]:
                if state(lib.cards[x["id"]]) != "active": add("error", [x["id"]], "is offered although it is not active", "report this: the filter is broken")
    rank = {"error": 0, "warning": 1, "info": 2}
    return sorted(out, key=lambda x: (rank[x["severity"]], x["ids"]))
