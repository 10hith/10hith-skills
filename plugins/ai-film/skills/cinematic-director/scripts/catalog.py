"""The catalog of the library: agreed words in groups, labels on records, and browsing. The rules are in CATALOG.md."""
import copy
import re

from records import SKILL, conform, load, norm, shape_ok

GROUPS = ("feeling", "moment", "technique", "setting")
KINDS = {"patterns": "pattern", "studies": "study", "abilities": "missing ability"}
# Which groups a record needs. An empty list is an answer: looked at, nothing fits.
NEEDS = {"patterns": ("feeling", "moment", "technique"), "studies": ("feeling", "moment", "technique", "setting"), "abilities": ("technique",)}


# ---------- the word list

def starter(): return load(SKILL / "examples" / "starter-library" / "words.json")
def words(lib): return lib.data.get("words.json") or {"version": 1, "groups": {g: {"about": g, "words": {}} for g in GROUPS}}


def lexicon(lib, all=False):
    """Every word and similar word, with its group and main word. Proposed ones only on request, declined ones never."""
    return {norm(x): (g, w) for g, b in words(lib)["groups"].items() for w, e in b["words"].items() if e.get("state") != "declined" and (all or "state" not in e) for x in (w, *e.get("also", []))}


def check_words(d, r):
    if not shape_ok(d, "words.schema.json", r): return
    seen = {}
    for g, b in d["groups"].items():
        for w, e in b["words"].items():
            if e.get("state") == "declined": continue
            for x in (w, *e.get("also", [])):
                if norm(x) in seen: r.error(f"words.{g}.{w}", f"{x!r} is already used by {seen[norm(x)]}. One word has one meaning here")
                seen[norm(x)] = f"{g} {w}"


def part_ok(x, part, where, r):
    before = len(r.errors); conform(x, {"$ref": f"#/$defs/{part}"}, "words.schema.json", where, r); return len(r.errors) == before


def save_words(lib, d):
    old = lib.data.get("words.json"); n = max(lib.past("words", "words"), default=(old or {}).get("revision", 0))
    if old and f"history/words/words@{old.get('revision', 1)}.json" not in lib.files: lib.put(f"history/words/words@{old.get('revision', 1)}.json", old)
    d = {**d, "revision": n + 1}; lib.put("words.json", d); lib.put(f"history/words/words@{n + 1}.json", d)


def add_word(lib, group, word, also, source, log, approved=False):
    """A new word, or more similar words for one. Without the owner's yes a new word waits. Returns False if it needs a yes first."""
    d = copy.deepcopy(words(lib)); have, lex = d["groups"][group]["words"], lexicon(lib, all=True)
    word = " ".join(word.lower().split()); old = have.get(word); also = [" ".join(x.lower().split()) for x in also]
    if old and old.get("state") == "declined" and not approved: log.append(f"word {word!r}: declined before, so it is not used"); return True
    if not old and norm(word) in lex: log.append(f"word {word!r} is already there: {' '.join(lex[norm(word)])}"); return True
    more = [x for x in dict.fromkeys(also) if x not in (old or {}).get("also", [])]
    if old and "state" not in old and not more: return True
    if old and "state" not in old and not approved: log.append(f"word {word!r} would also stand for {', '.join(more)}"); return False
    if old and old.get("state") == "proposed" and not more and not approved: return True
    e = {**(old or {}), "also": [*(old or {}).get("also", []), *more]}; e.pop("state", None)
    if not approved: e.update(state="proposed", source=source)
    have[word] = {k: v for k, v in e.items() if v}; save_words(lib, d); log.append(f"{'word' if approved else 'new word, waits for the owner'}: {group} {word}" + (f" (also {', '.join(e['also'])})" if e["also"] else ""))
    return True


def decide_word(lib, word, good, log):
    """Yes puts a proposed word in the list. No, also for a word in use, takes it out and off every record. A similar word is only taken off its main word."""
    g, main = lexicon(lib, all=True).get(norm(word), (None, None))
    if not g: log.append(f"no word {word!r} in the list"); return
    d = copy.deepcopy(words(lib)); e = d["groups"][g]["words"][main]
    if norm(main) != norm(word): e["also"] = [x for x in e["also"] if norm(x) != norm(word)]; save_words(lib, d); log.append(f"{word} no longer stands for {main}"); return
    word = main; e.pop("state", None)
    if not good: e["state"] = "declined"
    save_words(lib, d); log.append(f"word {word}: {'in the list' if good else 'taken out'}")
    if good: return
    for kind in KINDS:
        for i, x in lib.heads(kind).items():
            if word in x.get("labels", {}).get(g, []): lib.put_record(kind, i, {**x, "labels": {**x["labels"], g: [w for w in x["labels"][g] if w != word]}}); log.append(f"  label taken off {i}")


# ---------- labels

def labels_of(lib, kind, x):
    """The labels of a record by group. A pattern's triggers are its feelings and moments; a study's topics are its techniques."""
    lex, own = lexicon(lib, all=True), x.get("labels", {})
    out = {g: list(own.get(g, [])) for g in GROUPS}
    if kind == "patterns":
        for t in x.get("triggers", []):
            g, w = lex.get(norm(t), (None, None))
            if g and w not in out[g]: out[g].append(w)
    if kind == "studies": out["technique"] = list(dict.fromkeys([*out["technique"], *(o["topic"] for o in x.get("observations", []))]))
    cast = x.get("cast_min", own.get("cast"))
    return {k: v for k, v in out.items() if v} | ({"cast": cast} if cast is not None else {})


def text_labels(lib, kind, x): return "; ".join(f"{k}: {v if k == 'cast' else ', '.join(v)}" for k, v in labels_of(lib, kind, x).items()) or "none"


def gaps(lib, kind, x):
    """What is still missing before this record can be found by browsing."""
    have, own, lex = labels_of(lib, kind, x), x.get("labels", {}), lexicon(lib, all=True)
    out = [f"no {g}" for g in NEEDS[kind] if g not in have and g not in own]
    if kind == "studies" and "cast" not in have: out.append("no cast")
    if kind == "studies" and not x["source"].get("title"): out.append("no title")
    unknown = [t for t in x.get("triggers", []) if norm(t) not in lex] + [w for g in GROUPS for w in own.get(g, []) if norm(w) not in lex]
    return out + ([f"not in the word list: {', '.join(unknown)}"] if unknown else [])


def name_fault(kind, x):
    i = x["id"]
    if kind == "studies" and i in x["source"]["locator"] and x["source"]["kind"] == "youtube": return "is the video's own code. Name it after the title and the part, such as the-title-part"
    if kind == "studies": return None if re.fullmatch(r"[a-z0-9]+(-[A-Za-z0-9]+)+", i) else "should be the title and the part, in words joined by -"
    return None if re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){1,4}", i) else "should be two to five small words joined by -, saying what it does"


def tidy(lib, x, source, log):
    """Labels in the agreed words. An unknown word is proposed; a similar one becomes the main word."""
    if "labels" not in x: return x
    out = {"cast": x["labels"]["cast"]} if "cast" in x["labels"] else {}
    for g in GROUPS:
        if g not in x["labels"]: continue
        out.setdefault(g, [])
        for w in x["labels"][g]:
            home, main = lexicon(lib, all=True).get(norm(w), (None, None))
            if not home:
                add_word(lib, g, w, [], source, log); home, main = lexicon(lib, all=True).get(norm(w), (None, None))
                if not home: continue
            if main != w or home != g: log.append(f"label {w!r} becomes {home} {main}")
            if main not in out.setdefault(home, []): out[home].append(main)
    return {**x, "labels": out}


def tidy_triggers(lib, c, log):
    """For new cards only: similar words become the main word."""
    lex, out = lexicon(lib, all=True), []
    for t in c["triggers"]:
        g, w = lex.get(norm(t), (None, t)); w = w if g in ("feeling", "moment") else t
        if w != t: log.append(f"trigger {t!r} becomes {w}")
        if w not in out: out.append(w)
    return {**c, "triggers": out}


def relabel(lib, wanted, r, log):
    """Set the given groups and titles. Returns whether an active card would change, which needs the owner's yes."""
    established = False
    for i, new in wanted.items():
        kind = next((k for k in KINDS if i in lib.heads(k)), None)
        if not kind: r.error(i, "no pattern, study or missing ability has this id"); continue
        bad = set(new) - {"labels", "title"}
        if bad or (kind != "studies" and "title" in new): r.error(i, f"cannot set {', '.join(bad) or 'a title: only a study has one'}"); continue
        if not part_ok(new.get("labels", {}), "labels", i, r): continue
        old = lib.heads(kind)[i]; x = copy.deepcopy(old); labels = tidy(lib, {"labels": new.get("labels", {})}, i, log)["labels"]
        if kind == "patterns":
            if "cast" in labels: r.error(i, "the cast of a pattern is cast_min; change the card instead"); continue
            lex = lexicon(lib, all=True)
            for g in ("feeling", "moment"):
                if g in labels: x["triggers"] = [t for t in x["triggers"] if lex.get(norm(t), (0,))[0] != g] + labels.pop(g)
            if not x["triggers"]: r.error(i, "a pattern needs at least one feeling or moment"); continue
        if labels: x["labels"] = {**x.get("labels", {}), **labels}
        if "title" in new: x["source"]["title"] = new["title"]
        if sorted(x.get("triggers", [])) == sorted(old.get("triggers", [])): x.update({"triggers": old["triggers"]} if "triggers" in old else {})
        if x == old: continue
        log.append(f"{i}\n    was: {text_labels(lib, kind, old)}\n    now: {text_labels(lib, kind, x)}" + (f"\n    title: {new['title']}" if "title" in new else ""))
        established |= kind == "patterns" and old.get("status", "active") != "candidate"; lib.put_record(kind, i, x)
    return established


# ---------- browsing

def about(kind, x): return x["source"].get("title", "no title") if kind == "studies" else x["title"] if kind == "abilities" else x["summary"]


def everything(lib): return [(kind, i, x) for kind in KINDS for i, x in lib.heads(kind).items()]


def body(kind, x):
    if kind == "studies": return [x["source"].get("title", ""), x["id"], *(o["seen"] + " " + o.get("interpretation", "") for o in x["observations"]), *(b["change"] for b in x["beats"])]
    if kind == "abilities": return [x["id"], x["title"], x["summary"], x["use"]]
    return [x["id"], x["summary"], x["change"], *x["triggers"], *x["sequence"], *x["requires"]]


def look(lib, asked, kind=None, cast=None):
    """Records of every kind that have all the words, by label or in their text. Label matches come first."""
    lex, out = lexicon(lib, all=True), []
    for k, i, x in everything(lib):
        have = labels_of(lib, k, x); flat = {norm(w) for g, v in have.items() if g != "cast" for w in v}
        if kind and k != kind or cast is not None and have.get("cast") != cast: continue
        how, moments = [], []
        for w in asked:
            main = lex.get(norm(w), (None, w))[1]
            inside = lambda t: set(norm(w).split()) <= set(norm(t).split())
            if k == "studies": moments += [f"{o['range_s'][0]}-{o['range_s'][1]} s {o['topic']}: {o['seen']}" for o in x["observations"] if o["topic"] == main or inside(o["seen"])]
            if norm(main) in flat: how.append(main if norm(main) == norm(w) else f"{main} (for {w})")
            elif any(inside(t) for t in body(k, x)): how.append(f"{w} (in the text)")
            else: break
        else:
            status = x.get("state") if k == "abilities" else x.get("status", "active") if k == "patterns" else ""
            out.append((sum("in the text" in h for h in how), k, i, {"kind": KINDS[k], "id": i, "status": status, "about": about(k, x), "why": how, "moments": list(dict.fromkeys(moments)), "labels": text_labels(lib, k, x)}))
    return [x[3] for x in sorted(out, key=lambda x: (x[0], list(KINDS).index(x[1]), x[2]))]


def shelves(lib):
    """Every word with what stands under it, the thin places, and what has no labels yet."""
    under, casts = {g: {w: [] for w, e in b["words"].items() if e.get("state") != "declined"} for g, b in words(lib)["groups"].items()}, {}
    live = lambda k, x: k != "patterns" or x.get("status", "active") == "active"
    for k, i, x in everything(lib):
        if k == "patterns" and x.get("status") in ("obsolete", "deprecated"): continue
        for g, v in labels_of(lib, k, x).items():
            if g == "cast": casts.setdefault(v, []).append((k, i)); continue
            for w in v:
                if w in under[g]: under[g][w].append((k, i))
    done = {i for k, i, x in everything(lib) if k == "patterns" and live(k, x)}
    thin = {g: [w for w, v in under[g].items() if not any(k == "patterns" and i in done for k, i in v)] for g in ("feeling", "moment", "technique")}
    return under, casts, thin, [(k, i, gaps(lib, k, x)) for k, i, x in everything(lib) if not (k == "patterns" and x.get("status") in ("obsolete", "deprecated")) and gaps(lib, k, x)]
