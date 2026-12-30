"""Checks M01 to M20 of the library, on made-up data in temporary folders. Run through test_cine.py."""
import copy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import unittest
from unittest import mock

import catalog as ct
import library as lb
from records import SKILL, Report, load, save

STARTER = SKILL / "examples" / "starter-library"
PLAN = SKILL / "examples" / "repair" / "plan.json"


def card(i, **more):
    return {"version": 1, "id": i, "summary": f"Summary of {i}", "origin": "authored", "triggers": ["dread"], "requires": ["a face"], "cast_min": 1, "change": "Calm turns to fear.",
            "sequence": ["quiet", "sound", "turn", "hold"], "invariant": "The face stays visible.", "graphics": "None.", "avoid": ["haste"], "evidence": [], **more}


def study(i="clip", locator="https://youtu.be/abcdefghijk", mode="sampled_previews", clock="approximate", spans=((0, 10),), seen=(("blocking", 0, 10, "She steps back.", "medium"),), **more):
    return {"version": 1, "id": i, "source": {"kind": "youtube", "locator": locator}, "access": {"mode": mode, "timestamps": clock, "audio": "unknown"}, "reviewed": [{"range_s": list(x), "note": "looked"} for x in spans],
            "gaps": [], "scenes": [], "beats": [], "shots": [], "observations": [{"topic": t, "range_s": [a, b], "seen": s, "confidence": c} for t, a, b, s, c in seen], **more}


def attempt(i, patterns=("fear@1",), model="alpha", execution="rendered", shot="film/s1@1", **more):
    return {"version": 1, "attempt_id": i, "shot_ref": shot, "patterns": list(patterns), "generator": {"model": model}, "execution": execution, "synthetic": True, **more}


def verdict(i, of, result="unsuccessful", findings=(), n=1, reviewer="synthetic", **more):
    return {"version": 1, "id": i, "revision": n, "attempt": of, "reviewer": reviewer, "inspected": "made-up", "verdict": result, "findings": list(findings), **more}


def ability(i="trails", source="clip", span=(0, 5), **more):
    seen = {"source": source, "note": "A blur follows the hand."}
    if span: seen["range_s"] = list(span)
    return {"version": 1, "id": i, "kind": "drawing", "title": "Motion trails", "summary": "Fading copies follow a fast hand.", "use": "Fast action is hard to read.", "lacks": "No trails.", "proposal": {"what": "a node", "where": ["cpp/overlay.cpp"], "size": "medium"}, "seen": [seen], **more}


def finding(dimension="timing", result="fail", pattern="fear@1", **more): return {"dimension": dimension, "result": result, "pattern_ref": pattern, "observed": "too fast", **more}


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.tmp = Path(t.name).resolve(); self.root = self.tmp / "cinematic-library"
        lb.init(self.root, sandbox=True, starter=False)

    @property
    def lib(self): return lb.Library(self.root)

    def add(self, *cards, status="active"):
        lib = self.lib
        for c in cards: lib.put_record("patterns", c["id"], {**c, "status": status})
        lib.commit("test", "fixture", "test")

    def write(self, act, *args):
        lib = self.lib; out = act(lib, *args)
        r = out[0] if isinstance(out[0], Report) else Report()
        self.assertEqual(r.errors, []); lib.commit("test", "fixture", "test", approved="test"); return out

    def status(self, i, to, **more): return self.write(lb.change, {"version": 1, "action": "status", "card": i, "status": to, "why": "a test", **more}, "test")

    def refused(self, text, d):
        before = self.lib.token
        with self.assertRaisesRegex(lb.Refused, text): lb.change(self.lib, {"version": 1, "why": "a test", **d}, "test")
        self.assertEqual(self.lib.token, before)

    def ids(self, *words, **q): return [x["id"] for x in lb.find(self.lib, words, **q)["chosen"]]

    def cine(self, *args, ok=True):
        r = sp.run([sys.executable, SKILL / "scripts" / "cine.py", "--library", self.root, *map(str, args)], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode == 0, ok, r.stdout + r.stderr); return r.stdout + r.stderr


class Improvement(Base):
    """After each video: what is new, where would it go, and nothing is used before the owner's yes."""
    def bundle(self, **more): return {"study": study(), "patterns": [card("fear", variations=["Let the sound come late.", "Only the shadow moves."]), card("pride", triggers=["pride"], summary="A crown.", change="Pride grows.", sequence=["crown", "bow"])], "abilities": [ability()], **more}

    def test_every_review_must_answer(self):
        b = self.bundle(); b.pop("abilities"); save(self.tmp / "b.json", b); before = self.lib.token
        self.assertIn("abilities: missing", self.cine("ingest", "b.json")); self.assertIn("Refused: abilities", self.cine("ingest", "b.json", "--write", ok=False)); self.assertEqual(self.lib.token, before)
        save(self.tmp / "b.json", {"study": study(), "abilities": []}); self.assertIn("Nothing waits", self.cine("ingest", "b.json", "--write"))

    def test_ask_then_decide(self):
        self.add(card("fear")); save(self.tmp / "b.json", self.bundle()); text = self.cine("ingest", "b.json", "--write")
        for x in ("NEW fear#1 (new variation)", "NEW fear#2", "NEW pride (new pattern)", "NEW trails (missing ability, drawing)", "seen: clip 0-5 s", "would go into: skill, cpp/overlay.cpp"): self.assertIn(x, text)
        self.assertEqual({x["id"] for x in lb.waiting(self.lib, "clip")}, {"fear#1", "fear#2", "pride", "trails"}); self.assertEqual([x["id"] for x in lb.waiting(self.lib, "other")], ["pride"])    # It names no source, so it is never passed over.
        # Nothing is in use before the answer.
        self.assertEqual(self.ids("pride"), []); offer = lambda: lb.find(self.lib, ["dread", "sound", "shadow"])["chosen"][0]["variation"]
        self.assertIsNone(offer())
        with self.assertRaisesRegex(lb.Refused, "proposed. Only"): lb.built(self.lib, "trails", ["cpp/overlay.cpp"], "test")
        before = self.lib.token; self.assertIn("Refused", self.cine("decide", "--yes", "pride", "--write", ok=False)); self.cine("decide", "--yes", "pride"); self.assertEqual(self.lib.token, before)
        # Two variations in one answer keep their numbers; what was not mentioned goes on waiting.
        self.cine("decide", "--yes", "fear#2", "--no", "fear#1", "trails", "--write", "--approved", "Only the shadow")
        self.assertEqual(self.lib.cards["fear"]["variations"], [{"text": "Only the shadow moves.", "source": "clip"}]); self.assertIn("shadow", offer()); self.assertEqual([x["id"] for x in lb.waiting(self.lib)], ["pride"])
        self.assertIn("Only the shadow", self.lib.files["changes.jsonl"]); self.assertEqual(self.lib.abilities["trails"]["decisions"][0]["why"], "Only the shadow")
        # The same video again asks nothing again.
        self.assertNotIn("trails", self.cine("ingest", "b.json", "--write")); self.assertEqual([x["id"] for x in lb.waiting(self.lib)], ["pride"])
        with self.assertRaisesRegex(lb.Refused, "not waiting"): lb.decide(self.lib, ["nothing"], [], "x", "test")
        with self.assertRaisesRegex(lb.Refused, "Both"): lb.decide(self.lib, ["pride"], ["pride"], "x", "test")

    def test_ability_from_yes_to_built(self):
        self.write(lb.ingest, self.bundle()); again = {**study("second", "https://youtu.be/kkkkkkkkkkk")}
        self.write(lb.decide, [], ["trails"], "no", "test"); _, log, _ = self.write(lb.ingest, {"study": again, "abilities": [ability(source="second")]})
        a = self.lib.abilities["trails"]; self.assertEqual((a["state"], len(a["seen"])), ("declined", 2)); self.assertIn("not asked again", "\n".join(log)); self.assertNotIn("trails", [x["id"] for x in lb.waiting(self.lib)])
        self.write(lb.decide, ["trails"], [], "yes", "test")
        with self.assertRaisesRegex(lb.Refused, "Not in the skill"): lb.built(self.lib, "trails", ["cpp/none.cpp"], "test")
        self.write(lb.built, "trails", ["cpp/overlay.cpp"], "test"); self.assertEqual([d["to"] for d in self.lib.abilities["trails"]["decisions"]], ["declined", "approved", "built"])
        self.assertEqual([x for x in lb.audit(self.lib) if x["severity"] != "info"], []); lib = self.lib; lib.put_record("abilities", "trails", {**lib.abilities["trails"], "built_in": ["cpp/lost.cpp"]}); lib.commit("test", "x", "test")
        self.assertIn("lacks cpp/lost.cpp", lb.audit(self.lib)[0]["what"])

    def test_ability_must_be_seen(self):
        for a, text in ((ability(span=(20, 30)), "outside every reviewed"), (ability(span=None), "say when"), (ability(source="nobody"), "no study or attempt"), ({**ability(), "proposal": {"what": "x", "where": [], "size": "small"}}, "at least 1")):
            self.assertIn(text, "\n".join(lb.ingest(self.lib, self.bundle(abilities=[a]))[0].errors))
        # A video cannot approve its own proposal, and a near copy is pointed out.
        _, log, _ = self.write(lb.ingest, self.bundle(abilities=[ability(state="approved"), ability("hand-blur")])); self.assertEqual(self.lib.abilities["trails"]["state"], "proposed"); self.assertIn("same as trails", "\n".join(log))

    def test_ability_survives_restore(self):
        self.write(lb.ingest, self.bundle()); z = lb.pack(self.lib, self.tmp); self.write(lb.decide, ["trails"], [], "yes", "test")
        lib = self.lib; lb.go_back(lib, lb.unpack(z), "x", "test"); self.assertEqual(lib.abilities["trails"]["state"], "approved")
        shutil.rmtree(self.root / "abilities"); lib = self.lib; lb.go_back(lib, lb.unpack(z), "x", "test"); lib.commit("restore", "x", "test", approved="test"); self.assertIn("trails", self.lib.abilities)


class Catalog(Base):
    """Agreed words in groups, labels on every kind of record, and browsing."""
    def full(self, i="the-storm-ending", **more): return study(i, labels={"feeling": ["fear"], "moment": [], "setting": ["ship"], "cast": 2}, **more)

    def test_similar_words(self):
        self.add(card("shadow-first"), card("shared-meal", triggers=["joy"], summary="They eat.", change="They smile.", labels={"technique": ["light"]}))
        self.assertEqual(self.ids("fear"), ["shadow-first"]); self.assertEqual(lb.find(self.lib, ["fear"])["chosen"][0]["why"][0], "dread (for fear)"); self.assertEqual(self.ids("lighting"), ["shared-meal"]); self.assertEqual(self.ids("banana"), [])
        self.assertIn("shadow-first", self.cine("find", "terror"))

    def test_labels_on_saving(self):
        bundle = {"study": self.full(), "abilities": [], "patterns": [card("shadow-first", origin="observed", triggers=["terror", "dread"], labels={"technique": ["lighting"], "moment": []}, evidence=[{"source": "the-storm-ending", "range_s": [0, 10], "mode": "sampled_previews"}])]}
        r, log, _ = self.write(lb.ingest, bundle); s, c = self.lib.studies["the-storm-ending"], self.lib.cards["shadow-first"]
        self.assertEqual((s["labels"]["feeling"], c["triggers"], c["labels"]["technique"]), (["dread"], ["dread"], ["light"]))
        self.assertEqual(ct.labels_of(self.lib, "studies", s), {"feeling": ["dread"], "technique": ["blocking"], "setting": ["ship"], "cast": 2})
        self.assertEqual(r.warnings, ["labels of the-storm-ending: no title. See CATALOG.md"])      # An empty group is an answer.
        lib = self.lib; lb.ingest(lib, bundle); self.assertEqual(lib.changed(), [])
        r = lb.ingest(self.lib, {"study": study("abcdefghijx", "https://youtu.be/abcdefghijx"), "patterns": [card("Fear!".strip("!"), triggers=["banana"])]})[0]; text = "\n".join(r.warnings)
        for x in ("video's own code", "no feeling; no moment; no setting; no cast; no title", "two to five", "not in the word list: banana"): self.assertIn(x, text)
        self.assertIn("unknown field 'mood'", lb.ingest(self.lib, {"study": study("x-y", labels={"mood": ["dark"]})})[0].errors[0])

    def test_new_word_needs_a_yes(self):
        b = {"study": study("a-quiet-room", labels={"feeling": ["boredom"], "setting": ["attic"]}), "words": {"feeling": {"boredom": ["tedium"]}}, "patterns": [card("slow-clock", triggers=["tedium"])], "abilities": []}
        self.write(lb.ingest, b); self.assertEqual([x["id"] for x in lb.waiting(self.lib, "a-quiet-room")], ["slow-clock", "word:boredom", "word:attic"]); self.assertEqual(self.lib.cards["slow-clock"]["triggers"], ["boredom"])
        self.assertEqual(self.ids("tedium", explore=True), [])      # Not used for searches yet.
        self.write(lb.decide, ["word:boredom"], ["word:attic"], "keep boredom", "test"); self.assertEqual(self.ids("tedium", explore=True), ["slow-clock"])
        self.assertEqual(self.lib.studies["a-quiet-room"]["labels"], {"feeling": ["boredom"], "setting": []})
        _, log, _ = lb.ingest(self.lib, {"study": study("another-room", "https://youtu.be/kkkkkkkkkkk", labels={"setting": ["attic"]})}); self.assertIn("declined before", "\n".join(log)); self.assertEqual([x["id"] for x in lb.waiting(self.lib)], ["slow-clock"])
        # A word in use changes only with the owner's words.
        self.assertIn("Refused", self.cine("words", "feeling", "boredom", "--also", "dullness", "--write", ok=False)); self.assertIn("Refused", self.cine("words", "feeling", "dread", "--drop", "--write", ok=False))
        self.cine("words", "feeling", "boredom", "--also", "dullness", "--write", "--approved", "yes"); self.assertEqual(self.ids("dullness", explore=True), ["slow-clock"])
        self.cine("words", "feeling", "dullness", "--drop", "--write", "--approved", "no"); self.assertEqual(self.ids("dullness", explore=True), [])
        self.assertGreaterEqual(len(self.lib.past("words", "words")), 4)

    def test_relabel(self):
        self.add(card("shadow-first", triggers=["dread", "loose end"])); self.write(lb.ingest, {"study": study("the-storm")}); before = self.lib.token
        self.assertIn("Refused", self.cine("label", "shadow-first", "feeling=guilt", "--write", ok=False)); self.assertIn("now: feeling: guilt", self.cine("label", "shadow-first", "feeling=guilt")); self.assertEqual(self.lib.token, before)
        self.cine("label", "shadow-first", "feeling=guilt", "moment=arrival", "technique=light", "--write", "--approved", "ok"); c = self.lib.cards["shadow-first"]; self.assertEqual((c["triggers"], c["labels"], c["revision"]), (["loose end", "guilt", "arrival"], {"technique": ["light"]}, 2))
        save(self.tmp / "l.json", {"the-storm": {"title": "The Storm", "labels": {"setting": ["sea"], "cast": 1, "feeling": [], "moment": []}}}); self.cine("label", "l.json", "--write"); s = self.lib.studies["the-storm"]
        self.assertEqual((s["source"]["title"], s["labels"]["setting"], ct.gaps(self.lib, "studies", s)), ("The Storm", ["water"], []))
        for args in (("nobody", "feeling=joy"), ("shadow-first", "--title", "x"), ("shadow-first", "mood=dark"), ("shadow-first", "cast=3")): self.cine("label", *args, ok=False)

    def test_browse(self):
        self.write(lb.ingest, {"study": self.full(seen=(("light", 2, 4, "A lamp goes out.", "medium"), ("blocking", 0, 10, "She steps back.", "medium"))), "abilities": [ability(source="the-storm-ending", labels={"technique": ["graphics"]})]}); self.add(card("shadow-first", labels={"technique": ["light"]}), card("old-way", labels={"technique": ["light"]}), card("half-done")); self.status("old-way", "obsolete")
        look = lambda *w, **q: [x["id"] for x in ct.look(self.lib, w, **q)]
        self.assertEqual(look("lighting"), ["old-way", "shadow-first", "the-storm-ending"]); self.assertEqual(look("light", kind="studies"), ["the-storm-ending"]); self.assertEqual(look("light", "ship"), ["the-storm-ending"]); self.assertEqual(look("lamp"), ["the-storm-ending"]); self.assertEqual(look("light", cast=2), ["the-storm-ending"]); self.assertEqual(look("overlay"), ["trails"])
        self.assertEqual(ct.look(self.lib, ["light"], "studies")[0]["moments"], ["2-4 s light: A lamp goes out."])
        under, casts, thin, bare = ct.shelves(self.lib); self.assertIn("joy", thin["feeling"]); self.assertNotIn("dread", thin["feeling"]); self.assertNotIn(("patterns", "old-way"), under["technique"]["light"])
        self.assertIn("half-done", [i for _, i, _ in bare]); self.assertIn("half-done", [x["ids"][0] for x in lb.audit(self.lib) if "catalogued" in x["what"]])
        text = self.cine("catalog"); self.assertIn("thin, no active pattern", text); self.assertIn("Nothing in the catalog", self.cine("catalog", "banana"))

    def test_word_list_is_sound(self):
        r = Report(); ct.check_words(ct.starter(), r); self.assertEqual(r.errors, [])
        phrases = {x for b in ct.starter()["groups"].values() for e in b["words"].values() for x in e.get("also", []) if " " in x}; self.assertEqual(phrases, {"hidden cause", "missing person", "change of heart", "camera move", "motion graphics", "throne room"})
        topics = json.loads((SKILL / "schemas" / "study.schema.json").read_text())["$defs"]["observation"]["properties"]["topic"]["enum"]; self.assertEqual(set(topics), set(ct.starter()["groups"]["technique"]["words"]))
        lib = self.lib; d = copy.deepcopy(ct.words(lib)); d["groups"]["moment"]["words"]["fear"] = {}; lib.put("words.json", d)
        with self.assertRaisesRegex(lb.Refused, "already used by feeling dread"): lib.commit("test", "x", "test")
        # An older library gets the list by migrating; a backup brings a lost one back.
        z = lb.pack(self.lib, self.tmp); (self.root / "words.json").unlink(); self.assertEqual(self.ids("fear"), []); self.assertIn("no word list", json.dumps(lb.audit(self.lib)))
        lib = self.lib; lb.go_back(lib, lb.unpack(z), "x", "test"); self.assertIn("words.json", lib.data); self.cine("migrate", "--write"); self.assertIn("words.json", self.lib.data)


class Management(Base):
    def test_M01_legacy_and_migration(self):
        old = self.tmp / "old"; shutil.copytree(STARTER, old)
        extra = load(old / "patterns" / "cue-then-face.json"); extra["owners_note"] = "keep me"; save(old / "patterns" / "cue-then-face.json", extra)
        save(old / "patterns" / "off.json", card("off", disabled=True)); save(old / "patterns" / "odd.json", card("odd", status="sleeping"))
        save(old / "patterns" / "gone.json", card("gone", retired={"date": "2026-12-26", "why": "a copy", "replaced_by": "cue-then-face"}))
        lib = lb.Library(old)
        self.assertEqual([x["id"] for x in lb.find(lib, ["threat"], cast=2)["chosen"]], ["proximity-pressure"])    # Readable before migration.
        with self.assertRaisesRegex(lb.Refused, "migrate"): lib.put_record("patterns", "fear", card("fear")); lib.commit("test", "x", "test")
        self.assertEqual(lb.summary(lib, "cue-then-face")[0]["used"], 0)
        lib = lb.Library(old); log = lb.upgrade(lib, "test"); lib.commit("migrate", "x", "test")
        self.assertIn("unknown status 'sleeping'", "\n".join(log))
        lib = lb.Library(old); self.assertEqual({k: lb.state(c) for k, c in lib.cards.items()}, {"cue-then-face": "active", "gone": "obsolete", "odd": "unknown", "off": "obsolete", "proximity-pressure": "active"})
        self.assertEqual(lib.cards["cue-then-face"]["owners_note"], "keep me"); self.assertEqual(lib.successor("gone")[1], "cue-then-face"); self.assertEqual(lib.studies["XIFjLxsyXWU"]["source"]["identity"], "youtube:XIFjLxsyXWU")
        self.assertEqual({x["id"] for t in ("dread", "guilt", "threat") for x in lb.find(lib, [t])["chosen"]}, {"cue-then-face", "proximity-pressure"})
        again = lb.Library(old); lb.upgrade(again, "test"); self.assertEqual(again.changed(), [])
        self.assertIn("odd", [x["ids"][0] for x in lb.audit(again) if x["severity"] == "error"])

    def test_M02_same_source_once(self):
        links = ["https://youtu.be/abcdefghijk?si=x&t=4", "https://www.youtube.com/watch?v=abcdefghijk", "https://m.youtube.com/watch?app=desktop&v=abcdefghijk", "https://youtube.com/shorts/abcdefghijk"]
        e = [{"source": "clip", "range_s": [0, 10], "mode": "sampled_previews"}]
        self.write(lb.ingest, {"study": study(locator=links[0]), "patterns": [card("fear", origin="observed", evidence=e)]})
        for n, x in enumerate(links):
            lib = self.lib; r, log, same = lb.ingest(lib, {"study": study(f"other{n}" if n else "clip", x), "patterns": [card("fear", origin="observed", evidence=[{**e[0], "source": f"other{n}" if n else "clip"}])]})
            self.assertEqual((r.errors, lib.changed()), ([], [])); self.assertGreater(same, 0)
        self.assertEqual((list(self.lib.studies), len(self.lib.cards["fear"]["evidence"])), (["clip"], 1))
        # A file is known by its content: a new name is the same source, a new edit is not, and a link is never the same as a file.
        (self.tmp / "a.mp4").write_bytes(b"film"); (self.tmp / "b.mp4").write_bytes(b"film")
        file = lambda i, name: {**study(i), "source": {"kind": "file", "locator": name}}
        self.write(lb.ingest, {"study": file("local", "a.mp4")}); lib = self.lib; lb.ingest(lib, {"study": file("copy", "b.mp4")}); self.assertEqual(lib.changed(), [])
        (self.tmp / "a.mp4").write_bytes(b"another edit"); self.assertIn("another version of the file", lb.ingest(self.lib, {"study": file("local", "a.mp4")})[0].errors[0])

    def test_M02_chunks_resume(self):
        part = lambda a, b, *seen: {"study": study(spans=[(a, b)], seen=seen, media={"duration_s": 30})}
        one = part(0, 10, ("blocking", 6, 10, "He crosses the bridge.", "medium")); self.write(lb.ingest, one)
        self.assertEqual(lb.coverage(self.lib.studies["clip"])[1], [[10, 30]])
        _, log, _ = self.write(lb.ingest, part(8, 20, ("blocking", 8, 14, "He crosses the bridge.", "medium"), ("blocking", 12, 18, "He looks back.", "low")))
        self.assertIn("joined to [6, 14]", "\n".join(log)); s = self.lib.studies["clip"]
        self.assertEqual([o["range_s"] for o in s["observations"]], [[6, 14], [12, 18]]); self.assertEqual(lb.coverage(s)[1], [[20, 30]])
        lib = self.lib; lb.ingest(lib, one); self.assertEqual(lib.changed(), [])
        self.assertIn("still open: [[20, 30]]", self.cine("show", "clip"))

    def test_M03_better_footage(self):
        shot = lambda b: {"scenes": [{"id": "sc", "objective": "a", "obstacle": "b", "outcome": "c"}], "beats": [{"id": "b1", "scene": "sc", "change": "x"}], "shots": [{"id": "s1", "beats": ["b1"], "range_s": [0, 10], "boundary": b}]}
        self.write(lb.ingest, {"study": study(seen=[("camera", 0, 10, "The background looks still.", "unverified")], **shot("approximate"))})
        _, log, _ = self.write(lb.ingest, {"study": study(mode="playback", clock="pts", seen=[("camera", 0, 10, "The camera pushes in slowly.", "high")], **shot("verified"))})
        s = self.lib.studies["clip"]; old, new = s["observations"]
        self.assertEqual((old["confidence"], old["seen"]), ("unverified", "The background looks still.")); self.assertEqual((new["viewing"], new["refines"]), ("v2", old["id"]))
        self.assertEqual((s["access"]["mode"], s["shots"][0]["boundary"], s["superseded"][0]["record"]["boundary"]), ("sampled_previews", "verified", "approximate"))
        self.assertEqual(len(self.lib.past("studies", "clip")), 2)
        lib = self.lib; lb.ingest(lib, {"study": study(mode="playback", clock="pts", seen=[("camera", 0, 10, "The camera pushes in slowly.", "high")], **shot("verified"))}); self.assertEqual(lib.changed(), [])
        worse = {"study": study(seen=[], **shot("unresolved"))}; self.assertIn("not seen any better", lb.ingest(self.lib, worse)[0].errors[0])

    def test_M04_variation_and_contradiction(self):
        self.add(card("fear"))
        e = {"source": "clip", "range_s": [0, 10], "mode": "sampled_previews", "supports": "against", "note": "He laughs instead."}
        bundle = {"study": study(), "patterns": [card("fear", evidence=[e], variations=["Let the sound come late."], invariant="The face may be hidden.")]}
        _, log, _ = self.write(lb.ingest, bundle); c = self.lib.cards["fear"]
        self.assertEqual((list(self.lib.cards), c["invariant"]), (["fear"], "The face stays visible."))
        self.assertEqual((c["variations"][0]["proposed"], c["conflicts"][0]["invariant"], c["evidence"][0]["supports"]), (True, "The face may be hidden.", "against"))
        text = self.cine("show", "fear"); self.assertIn("AGAINST: He laughs", text); self.assertIn("The face may be hidden.", text)
        lib = self.lib; lb.ingest(lib, bundle); self.assertEqual(lib.changed(), [])
        # The same mechanism under a new name is kept apart as a candidate, and linked. Shared triggers alone are not enough.
        _, log, _ = self.write(lb.ingest, {"study": study(), "patterns": [card("panic"), card("other", change="Pride grows.", summary="A crown.", sequence=["crown", "bow"])]})
        self.assertIn("same mechanism as fear", "\n".join(log)); self.assertEqual((self.lib.cards["panic"]["status"], self.lib.cards["panic"]["related"]), ("candidate", ["fear"])); self.assertNotIn("related", self.lib.cards["other"])
        self.assertEqual(self.ids("dread"), ["fear"]); self.assertEqual(len(self.ids("dread", explore=True)), 3)

    def test_M05_constrained_beat(self):
        self.add(*[card(f"c{n}") for n in range(6)], card("crowd", cast_min=3), card("long", limits={"min_seconds": 9}), card("moving", limits={"camera": ["push"]}), card("drawn", limits={"graphics": "required"}), card("cave", limits={"setting": ["cave"]}), card("odd-node", limits={"editor": ["cloth"]}))
        q = {"cast": 1, "seconds": 4, "camera": "locked", "graphics": "none", "setting": "forest", "editor": ["proxy"]}
        x = lb.find(self.lib, ["dread"], **q); self.assertEqual([c["ref"] for c in x["chosen"]], ["c0@1", "c1@1", "c2@1"]); self.assertTrue(all(c["why"] == ["dread"] for c in x["chosen"]))
        self.assertEqual({t.split()[0] for t in x["left_out"]}, {"crowd", "long", "moving", "drawn", "cave", "odd-node"})
        self.add(card("moody", triggers=["guilt"], options={"comedy": "Hide it.", "without graphics": "Let it move."})); mood = lambda *w, **q: lb.find(self.lib, ["guilt", *w], **q)["chosen"][0]["variation"]
        self.assertEqual((mood(), mood("comedy"), mood(graphics="none")), (None, "comedy: Hide it.", "without graphics: Let it move."))
        self.assertEqual(len(self.ids("dread", limit=5, **q)), 5); self.assertEqual(lb.find(self.lib, ["nostalgia"])["chosen"], [])
        lib = self.lib; lib.put("library.json", {**lib.config, "limit": 1}); lib.commit("test", "x", "test"); self.assertEqual(len(self.ids("dread")), 1)
        # The words and limits of a beat come from the plan; the reason goes into the shot's manifest.
        lib = self.lib; lib.put_record("patterns", "cue-then-face", {**load(STARTER / "patterns" / "cue-then-face.json"), "status": "active"}); lib.commit("test", "x", "test")
        self.assertIn("cue-then-face@1", self.cine("find", "--plan", PLAN, "--beat", "b1", "--limit", 9))
        self.cine("export", PLAN, "-o", self.tmp / "shots"); row = load(self.tmp / "shots" / "manifest.json")["shots"]["repair_04"]["revisions"]["r001"]
        self.assertEqual(row["patterns"], ["cue-then-face@1"]); self.assertIn("reaction needs a clean frame", row["why"]["b1"])

    def test_M06_attempts_count_once(self):
        self.add(card("fear"))
        self.write(lb.record_attempt, attempt("a1", review=dict(id="r1", revision=1, reviewer="synthetic", verdict="unsuccessful", findings=[finding()])))
        self.write(lb.record_attempt, attempt("a2", retry_of="a1", changed="A longer hold.", review=dict(id="r2", revision=1, reviewer="synthetic", verdict="successful", findings=[finding(result="pass")])))
        lib = self.lib; r, log = lb.record_attempt(lib, attempt("a1", review=dict(id="r1", revision=1, reviewer="synthetic", verdict="unsuccessful", findings=[finding()]))); self.assertEqual((r.errors, log, lib.changed()), ([], [], []))
        t = lb.summary(self.lib, "fear")[0]; self.assertEqual((t["used"], t["worked"], t["failed"]), (2, 1, 1))
        self.assertIn("needs a new id", lb.record_attempt(self.lib, attempt("a1", model="beta"))[0].errors[0])
        self.write(lb.record_attempt, attempt("a3", execution="planned")); self.write(lb.record_attempt, attempt("a3")); self.assertEqual(self.lib.attempts["a3"]["revision"], 2)

    def test_M07_corrected_review(self):
        self.add(card("fear")); self.write(lb.record_attempt, attempt("a1")); self.write(lb.record_review, verdict("r1", "a1", findings=[finding()]))
        self.assertIn("must be 2", lb.record_review(self.lib, verdict("r1", "a1", n=3))[0].errors[0]); self.assertIn("correction is revision 2", lb.record_review(self.lib, verdict("r1", "a1", "successful"))[0].errors[0])
        fixed = verdict("r1", "a1", "successful", [finding(result="pass")], n=2, why_corrected="The wrong clip was open."); self.write(lb.record_review, fixed)
        t = lb.summary(self.lib, "fear")[0]; self.assertEqual((t["counted"], t["worked"], t["failed"], t["reviews"]), (1, 1, 0, 1))
        text = self.cine("show", "a1"); self.assertIn("review r1@1 by synthetic: unsuccessful", text); self.assertIn("review r1@2 by synthetic: successful", text)
        self.assertEqual(lb.lessons(self.lib, ["fear"]), [])          # The correction also withdraws the lesson.

    def test_M07_owner_decides(self):
        self.add(card("fear")); self.write(lb.record_attempt, attempt("a1")); self.write(lb.record_review, verdict("r1", "a1", findings=[finding()], reviewer="agent")); self.write(lb.record_review, verdict("r2", "a1", "successful", [finding(result="pass")], reviewer="human"))
        self.assertEqual((lb.results(self.lib)["a1"]["verdict"], lb.summary(self.lib, "fear")[0]["disputed"]), ("disputed", 1))
        self.write(lb.record_review, verdict("r3", "a1", "mixed", [finding(result="partial")], reviewer="owner")); x = lb.results(self.lib)["a1"]
        self.assertEqual((x["verdict"], x["reviews"], lb.summary(self.lib, "fear")[0]["mixed"]), ("mixed", 3, 1))

    def test_M08_no_false_blame(self):
        self.add(card("fear"), card("calm"))
        self.write(lb.record_attempt, attempt("timeout", execution="failed", execution_note="timed out")); self.write(lb.record_attempt, attempt("waiting")); self.write(lb.record_attempt, attempt("stopped", execution="cancelled"))
        self.write(lb.record_attempt, attempt("unclear", ["fear@1", "calm@1"])); self.write(lb.record_review, verdict("r1", "unclear", findings=[finding(pattern=None)]))
        self.assertIn("no picture to judge", lb.record_review(self.lib, verdict("r2", "timeout"))[0].errors[0])
        for i in ("fear", "calm"):
            t = lb.summary(self.lib, i)[0]; self.assertEqual((t["counted"], t["failed"], t["unattributed"]), (0, 0, 1))
        self.assertEqual(lb.summary(self.lib, "fear")[0]["excluded"], {"failed": 1, "pending": 1, "cancelled": 1})
        self.assertEqual([x["record"] for x in lb.find(self.lib, ["dread"])["chosen"]], [0, 0])

    def test_M09_fixture_mixed_shot(self):
        self.add(card("attention-trace"), card("delayed-reaction")); self.write(lb.change, {"version": 1, "action": "edit", "card": "delayed-reaction@1", "why": "x", "add": {"avoid": ["a cut"]}}, "test")
        self.write(lb.record_attempt, load(SKILL / "examples" / "library" / "spec-fixture.json"))
        trace, delay = (lb.summary(self.lib, i)[0] for i in ("attention-trace", "delayed-reaction"))
        self.assertEqual((trace["counted"], trace["unattributed"], delay["worked"], delay["failed"]), (0, 1, 1, 0)); self.assertEqual(lb.results(self.lib)["test-attempt-02"]["verdict"], "mixed")
        x = lb.lessons(self.lib, ["attention-trace"]); self.assertEqual([y["where"] for y in x], ["compositing, not the pattern"]); self.assertIn("Track the final connector", lb.lesson_text(x[0]))

    def test_M10_scoped_lessons(self):
        self.add(card("fear"), card("grief", triggers=["loss"]))
        self.write(lb.record_attempt, attempt("a1")); self.write(lb.record_review, verdict("r1", "a1", findings=[finding("camera_fidelity", pattern=None, scope="generator", observed="It ignores a locked camera.")]))
        ask = lambda **q: [lb.lesson_text(x) for x in lb.find(self.lib, ["dread"], **q)["lessons"]]
        self.assertIn("It ignores a locked camera", ask(model="alpha")[0]); self.assertEqual((ask(model="beta"), ask()), ([], [])); self.assertEqual(lb.summary(self.lib, "fear")[0]["failed"], 0)
        self.write(lb.record_attempt, attempt("a2")); self.write(lb.record_review, verdict("r2", "a2", findings=[finding(scope="generator", observed="It cannot hold a pause.")]))      # Names the pattern, but blames the model.
        self.assertEqual((lb.summary(self.lib, "fear")[0]["failed"], len(ask(model="alpha")), ask(model="beta")), (0, 2, []))
        # Three judged failures of the pattern itself move it down, for that model only. One does not.
        self.add(card("zeal"))
        for n in range(3):
            self.assertEqual(self.ids("dread", model="alpha"), ["fear", "zeal"])
            self.write(lb.record_attempt, attempt(f"b{n}")); self.write(lb.record_review, verdict(f"q{n}", f"b{n}", findings=[finding()]))
        self.assertEqual((self.ids("dread", model="alpha"), self.ids("dread", model="beta")), (["zeal", "fear"], ["fear", "zeal"]))
        self.assertIn("failed in b0, b1, b2; passed in none", self.cine("outcomes")); self.assertEqual(lb.state(self.lib.cards["fear"]), "active")
        self.assertEqual(ask(model="beta")[0][:16], "[pattern fear@1]"); self.assertEqual(lb.find(self.lib, ["loss"], model="beta")["lessons"], [])

    def test_M11_retire_with_successor(self):
        self.add(card("fear"), card("terror"), card("near", related=["fear"])); old = self.lib.files["index.jsonl"]; self.assertIn("fear", self.ids("dread"))
        self.status("fear", "obsolete", replaced_by="terror"); self.assertEqual(self.ids("dread"), ["near", "terror"])
        self.assertEqual(self.ids("dread", explore=True), ["near", "terror"]); self.assertNotIn("fear", lb.find(self.lib, ["dread"])["chosen"][0]["related"])
        (self.root / "index.jsonl").write_text(old)                    # A cached index from before the retirement.
        x = lb.find(self.lib, ["dread"]); self.assertEqual([c["id"] for c in x["chosen"]], ["near", "terror"]); self.assertIn("out of date", x["note"])
        (self.root / "index.jsonl").unlink(); self.assertEqual(self.ids("dread"), ["near", "terror"])
        self.assertIn("Current card: fear > terror@1", lb.find(self.lib, ["fear"])["direct"][0])
        self.add(card("horror")); self.status("terror", "obsolete", replaced_by="horror"); self.assertEqual(self.lib.successor("fear"), (["fear", "terror", "horror"], "horror"))
        self.status("near", "deprecated"); self.assertEqual(self.ids("dread"), ["horror"])

    def test_M12_no_silent_revival(self):
        self.add(card("fear")); self.status("fear", "obsolete"); e = [{"source": "clip", "range_s": [0, 10], "mode": "sampled_previews"}]
        _, log, _ = self.write(lb.ingest, {"study": study(), "patterns": [card("fear", status="active", evidence=e)]})
        self.assertIn("stays obsolete: a test. The evidence is in the study only. It has no replacement", "\n".join(log)); self.assertIn("clip", self.lib.studies)
        self.write(lb.record_attempt, attempt("a1")); self.write(lb.record_review, verdict("r1", "a1", "successful", [finding(result="pass")]))
        self.assertEqual((lb.state(self.lib.cards["fear"]), self.ids("dread")), ("obsolete", [])); self.assertIn("fear is obsolete: a test. It has no replacement.", self.cine("find", "fear"))

    def test_M13_bad_links(self):
        self.add(card("a"), card("b"), card("c"), card("big", cast_min=4), card("alien", triggers=["joy"])); one = {"action": "status", "card": "a", "status": "obsolete"}
        self.refused("no pattern 'nobody'", {**one, "replaced_by": "nobody"}); self.refused("cannot replace itself", {**one, "replaced_by": "a"})
        self.refused("shares no trigger", {**one, "replaced_by": "alien"}); self.refused("cast of 4", {**one, "replaced_by": "big"})
        self.status("b", "obsolete", replaced_by="a"); self.status("c", "obsolete", replaced_by="b"); self.refused("round in a circle: a > c > b > a", {**one, "replaced_by": "c"})
        self.status("a", "obsolete"); self.refused("circle", {**one, "replaced_by": "b"}); self.refused("leads to no active card", {"action": "status", "card": "alien", "status": "obsolete", "replaced_by": "b"})
        self.assertIn("Refused", self.cine("status", "a", "obsolete", "--why", "x", "--replaced-by", "nobody", "--write", "--approved", "x", ok=False))

    def test_M14_old_shot_and_replan(self):
        plan = self.tmp / "plan.json"; shutil.copy(PLAN, plan)
        c = {**load(STARTER / "patterns" / "cue-then-face.json"), "id": "cue-then-face"}; self.add(c, {**c, "id": "newer"})
        self.cine("export", plan, "--shot", "repair_04"); folder = self.tmp / "shots" / "repair_04"
        kept = {p: p.read_bytes() for p in (folder / "r001").rglob("*") if p.is_file()}
        self.write(lb.change, {"version": 1, "action": "edit", "card": "cue-then-face", "why": "x", "set": {"invariant": "Hold two seconds."}}, "test")
        self.assertIn("newer revision @2", self.cine("check", plan)); self.assertIn("unchanged, r001", self.cine("export", plan, "--shot", "repair_04"))
        text = self.cine("replan", plan, "--shot", "repair_04"); self.assertIn("cue-then-face@1 > cue-then-face@2", text); self.assertIn("Hold two seconds.", text); self.assertEqual(plan.read_bytes(), PLAN.read_bytes())
        self.status("cue-then-face", "obsolete", replaced_by="newer"); self.assertIn("still resolves, but cue-then-face is obsolete", self.cine("check", plan))
        self.assertIn("is another pattern", self.cine("replan", plan, "--shot", "repair_04", "--write")); self.cine("replan", plan, "--shot", "repair_04", "--write", "--take-successor")
        self.assertIn("r002", self.cine("export", plan, "--shot", "repair_04")); self.assertEqual(kept, {p: p.read_bytes() for p in kept})
        text = self.cine("show", folder / "r001"); self.assertIn("cue-then-face@1", text); self.assertIn("today: cue-then-face is obsolete", text); self.assertIn("newer@1", self.cine("show", folder / "r002"))
        self.assertNotIn("Hold two seconds.", self.cine("show", "cue-then-face@1"))
        fresh = self.tmp / "fresh" / "plan.json"; fresh.parent.mkdir(); shutil.copy(PLAN, fresh); self.assertIn("is obsolete", self.cine("check", fresh, ok=False))    # A new plan cannot start with it.

    def test_M15_reactivate(self):
        self.add(card("fear"), card("terror")); self.status("fear", "obsolete", replaced_by="terror"); self.status("fear", "active"); c = self.lib.cards["fear"]
        self.assertEqual((c["revision"], "replaced_by" in c, [e["to"] for e in c["lifecycle"]], c["lifecycle"][0]["replaced_by"]), (3, False, ["obsolete", "active"], "terror")); self.assertIn("fear", self.ids("dread")); self.assertEqual(lb.state(self.lib.card("fear@2")), "obsolete")

    def test_M16_all_or_nothing(self):
        self.add(card("fear")); disk = lambda: {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        save(self.tmp / "b.json", {"study": study(), "patterns": [card("fear", variations=["Slower."])], "abilities": []})
        before = disk(); text = self.cine("ingest", "b.json"); self.assertIn("Dry run", text); self.assertEqual(before, disk())
        token = re.search(r"--expect (\w+)", text)[1]
        one, two = self.lib, self.lib; one.put_record("patterns", "x", card("x")); two.put_record("patterns", "fear", card("fear", avoid=["noise"]))
        one.commit("test", "first", "test"); before = disk()
        with self.assertRaisesRegex(lb.Refused, "meantime"): two.commit("test", "second", "test")
        self.assertEqual(before, disk()); self.assertIn("Refused", self.cine("ingest", "b.json", "--write", "--expect", token, ok=False)); self.refused("now @1, this change was made for @7", {"action": "status", "card": "fear@7", "status": "obsolete"})
        # Failure before the commit point leaves the old state; failure after it is completed, and readers never see half.
        real, calls = os.replace, []
        def breaks(at):
            def f(a, b):
                calls.append(b)
                if len(calls) == at: raise OSError("disk full")
                return real(a, b)
            return f
        lib = self.lib; lib.put_record("patterns", "y", card("y"))
        with mock.patch("os.replace", breaks(1)), self.assertRaises(OSError): lib.commit("test", "y", "test")
        self.assertNotIn("y", self.lib.cards); self.assertEqual({k: v for k, v in disk().items() if ".txn" not in k}, before)
        calls.clear(); lib = self.lib; lib.put_record("patterns", "y", card("y"))
        with mock.patch("os.replace", breaks(3)), self.assertRaises(OSError): lib.commit("test", "y", "test")
        self.assertIn("y", self.lib.cards); self.assertIn("y", self.lib.past("patterns", "y")[1]["id"]); self.add(card("z")); self.assertFalse((self.root / ".txn").exists()); self.assertEqual(set(self.lib.cards), {"fear", "x", "y", "z"}); self.assertEqual([x for x in lb.audit(self.lib) if x["severity"] != "info"], [])

    def test_M16_writers_at_the_same_time(self):
        self.add(card("fear")); jobs = []
        for n in range(8):
            save(self.tmp / f"t{n}.json", attempt(f"t{n}"))
            jobs.append(sp.Popen([sys.executable, SKILL / "scripts" / "cine.py", "--library", self.root, "attempt", self.tmp / f"t{n}.json", "--write"], stdout=sp.PIPE, stderr=sp.STDOUT, text=True))
        said = [j.communicate()[0] for j in jobs]; won = {f"t{n}" for n, j in enumerate(jobs) if j.returncode == 0}
        self.assertTrue(won); self.assertEqual(won, set(self.lib.attempts)); self.assertTrue(all("Refused" in x for n, x in enumerate(said) if f"t{n}" not in won)); self.assertEqual([x for x in lb.audit(self.lib) if x["severity"] != "info"], [])

    def test_M17_index(self):
        self.add(card("fear"), card("calm")); self.status("calm", "obsolete"); self.write(lb.record_attempt, attempt("a1")); self.write(lb.record_review, verdict("r1", "a1", findings=[finding()]))
        grown = (self.root / "index.jsonl").read_text(); want = lb.find(self.lib, ["dread"])
        for _ in range(2): (self.root / "index.jsonl").unlink(); self.cine("index"); self.assertEqual((self.root / "index.jsonl").read_text(), grown); self.assertEqual(lb.find(self.lib, ["dread"]), want)

    def test_M17_hand_edits(self):
        self.add(card("fear")); p = self.root / "patterns" / "fear.json"; save(p, {**load(p), "invariant": "By hand."}); self.assertIn("out of date", lb.find(self.lib, ["dread"])["note"])
        self.cine("index"); self.assertEqual((self.lib.cards["fear"]["revision"], self.lib.card("fear@1")["invariant"], self.lib.card("fear@2")["invariant"]), (2, "The face stays visible.", "By hand."))

    def test_M18_backup_and_restore(self):
        self.add(card("fear"), card("calm")); first = lb.find(self.lib, ["dread"]); path = lb.pack(self.lib, self.tmp / "safe")
        self.write(lb.change, {"version": 1, "action": "edit", "card": "fear", "why": "x", "set": {"summary": "Changed."}}, "test"); self.status("calm", "obsolete"); self.add(card("late")); self.write(lb.record_attempt, attempt("a1", ["fear@2"]))
        self.assertIn("needs the owner's yes", self.cine("restore", path, "--why", "undo", "--write", ok=False)); self.cine("restore", path, "--why", "undo", "--write", "--approved", "yes")
        now = lb.find(self.lib, ["dread"]); self.assertEqual([(x["id"], x["summary"], x["keep"]) for x in now["chosen"]], [(x["id"], x["summary"], x["keep"]) for x in first["chosen"]])
        lib = self.lib; self.assertEqual((lib.card("fear@2")["summary"], lib.cards["fear"]["revision"], list(lib.attempts), lb.state(lib.cards["late"])), ("Changed.", 3, ["a1"], "obsolete")); self.assertEqual(len(list((self.tmp / "cinematic-library-backups").glob("*.zip"))), 1)
        self.assertIn("already matches", self.cine("restore", path, "--why", "undo"))
        # One damaged and one lost file come back too.
        (self.root / "patterns" / "fear.json").write_text("{"); (self.root / "patterns" / "calm.json").unlink(); self.cine("restore", path, "--why", "damage", "--write", "--approved", "yes"); self.assertEqual(self.ids("dread"), ["calm", "fear"]); self.assertEqual([x for x in lb.audit(self.lib) if x["severity"] == "error"], [])
        old = self.tmp / "old"; shutil.copytree(STARTER, old); made = lb.create(self.tmp / "new", lb.Library(old).base, False, "test", "migrate", "x")[0]      # A backup in the old layout still fits.
        self.assertEqual(lb.go_back(lb.Library(made.root), lb.unpack(lb.pack(lb.Library(old), self.tmp / "safe")), "x", "test"), [])
        self.write(lb.change, {"version": 1, "action": "restore", "card": "fear", "to": 2, "why": "x"}, "test"); self.assertEqual(self.lib.cards["fear"]["summary"], "Changed.")

    def test_M19_audit(self):
        self.add(card("fear"), card("calm"), card("loop")); self.write(lb.ingest, {"study": {**study("film"), "source": {"kind": "file", "locator": "missing.mp4"}}})
        self.write(lb.record_attempt, attempt("a1", output_ref="out/x.mp4")); self.write(lb.record_attempt, attempt("a2", output_ref="out/x.mp4")); self.write(lb.record_review, verdict("r1", "a1", findings=[finding()])); self.write(lb.record_review, verdict("r2", "a1", findings=[finding()]))
        e = {"source": "film", "range_s": [0, 10], "mode": "sampled_previews"}
        def spoil(rel, **more): p = self.root / rel; save(p, {**load(p), **more})
        spoil("patterns/fear.json", evidence=[e, e, {**e, "source": "nowhere"}]); spoil("patterns/calm.json", status="obsolete", replaced_by="loop"); spoil("patterns/loop.json", status="obsolete", replaced_by="calm")
        save(self.root / "reviews" / "lost@1.json", verdict("lost", "nobody")); spoil("attempts/a2.json", patterns=["fear@9"]); (self.root / "studies" / "broken.json").write_text("{")
        before = {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}; rows = lb.audit(self.lib); text = "\n".join(f"{x['severity']} {x['ids']} {x['what']} -> {x['fix']}" for x in rows)
        for want in (r"error \['studies/broken.json'\] not valid JSON", r"warning \['fear'\] the same evidence twice", r"error \['fear'\].*no study 'nowhere'", r"error \['calm'\].*round in a circle", r"error \['lost@1'\].*no attempt 'nobody'",
                     r"error \['a2'\].*no pattern revision 'fear@9'", r"warning \['a1', 'a2'\] share one output", r"warning \['r1', 'r2'\] are the same review", r"info \['film'\] its video is not on this machine", r"warning \['fear'\] was changed by hand"): self.assertRegex(text, want)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}); self.cine("audit", ok=False); self.assertTrue(all(x["fix"] for x in rows))

    def test_M19_test_data_and_secrets(self):
        self.add(card("fear")); self.write(lb.record_attempt, attempt("a1")); self.write(lb.record_review, verdict("r1", "a1", findings=[finding()]))
        self.assertIn("signed link", lb.record_attempt(self.lib, attempt("a9", output_ref="https://x.test/v.mp4?X-Amz-Signature=1"))[0].errors[0])
        p = self.root / "library.json"; save(p, {k: v for k, v in load(p).items() if k != "sandbox"})
        self.assertEqual((lb.summary(self.lib, "fear")[0]["counted"], lb.lessons(self.lib, ["fear"])), (0, [])); self.assertIn("made-up test data", json.dumps(lb.audit(self.lib)))
        lib = self.lib; lb.record_attempt(lib, attempt("a2"))
        with self.assertRaisesRegex(lb.Refused, "sandbox"): lib.commit("test", "x", "test")


class Consolidation(Base):
    def test_merge_keeps_names_and_pins(self):
        self.add(card("fear"), card("panic", triggers=["shock"], variations=["Faster."], invariant="Eyes first.")); self.write(lb.record_attempt, attempt("a1", ["panic@1"])); self.write(lb.record_review, verdict("r1", "a1", "successful", [finding(result="pass", pattern="panic@1")]))
        log, _ = self.write(lb.change, {"version": 1, "action": "merge", "keep": "fear@1", "drop": "panic@1", "why": "one mechanism"}, "test"); self.assertIn("panic is pinned in 1 attempts: a1", "\n".join(log))
        lib = self.lib; self.assertEqual((lib.canonical("panic"), lib.card("panic@1")["invariant"], lib.cards["fear"]["conflicts"][0]["invariant"], lib.cards["fear"]["variations"]), ("fear", "Eyes first.", "Eyes first.", ["Faster."]))
        self.assertEqual((self.ids("shock"), lb.summary(lib, "fear")[0]["worked"]), (["fear"], 1))

    def test_split_guesses_nothing(self):
        self.add(card("fear")); log, _ = self.write(lb.change, {"version": 1, "action": "split", "card": "fear", "why": "two uses", "into": [card("fear-seen"), card("fear-heard")], "criteria": "Is there something to look at?"}, "test")
        self.assertEqual((self.lib.successor("fear")[1], self.ids("dread")), (None, ["fear-heard", "fear-seen"])); self.assertIn("Choose by: Is there something to look at?", log[2])
        with self.assertRaisesRegex(lb.Refused, "used before"): lb.change(self.lib, {"version": 1, "why": "x", "action": "split", "card": "fear-seen", "into": [card("fear"), card("new")], "criteria": "x"}, "test")
        with self.assertRaisesRegex(lb.Refused, "used before"): self.lib.put_record("patterns", "Fear", card("Fear"))

    def test_dry_run_finds_mistakes(self):
        self.add(card("fear")); save(self.tmp / "c.json", {"version": 1, "action": "edit", "card": "fear@1", "why": "x", "set": {"cast_min": "two"}}); self.assertIn("cast_min: must be integer", self.cine("change", "c.json", ok=False))

    def test_owner_must_agree(self):
        self.add(card("fear")); text = self.cine("status", "fear", "obsolete", "--why", "dull", "--write"); self.assertIn("Kept as proposal status-fear-1", text); self.assertEqual(self.ids("dread"), ["fear"]); self.assertIn("open proposal status-fear-1", self.cine("show"))
        self.assertIn("still needs", self.cine("change", "status-fear-1", "--write", ok=False)); self.cine("change", "status-fear-1", "--write", "--approved", "Yes, drop it", "--by", "agent"); self.assertEqual(self.ids("dread"), []); self.assertNotIn("open proposal", self.cine("show"))
        note = json.loads(self.lib.files["changes.jsonl"].splitlines()[-1]); self.assertEqual((note["approved"], note["affected"][0], note["recover"]), ("Yes, drop it", "pattern:fear@1>2", "cine.py restore fear@1"))
        self.add(card("idea"), status="candidate"); self.assertIn("Kept as proposal", self.cine("status", "idea", "active", "--why", "good", "--write")); self.assertIn("Written", self.cine("status", "idea", "obsolete", "--why", "no use", "--write"))


class Outside(unittest.TestCase):
    def test_place_and_precedence(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ):
            os.environ.pop("CINEMATIC_LIBRARY", None); t = Path(t).resolve(); here = Path.cwd(); a = lb.init(t / "work" / "cinematic-library")[0].root; b = lb.init(t / "b")[0].root; c = lb.init(t / "c")[0].root
            (t / "work" / "deep").mkdir()
            try:
                os.chdir(t / "work" / "deep"); self.assertEqual(lb.locate()[0], a); os.environ["CINEMATIC_LIBRARY"] = str(b); self.assertEqual(lb.locate()[0], b); self.assertEqual(lb.locate(c)[0], c)
            finally: os.chdir(here)

    def test_survives_a_new_skill(self):
        """The skill holds no knowledge of its own: replace the whole folder and the library is as before."""
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve(); lb.init(t / "cinematic-library"); before = {p: p.read_bytes() for p in (t / "cinematic-library").rglob("*") if p.is_file()}
            for n in range(2):
                shutil.rmtree(t / "skill", ignore_errors=True); shutil.copytree(SKILL, t / "skill", ignore=shutil.ignore_patterns("__pycache__"))
                env = {k: v for k, v in os.environ.items() if k != "CINEMATIC_LIBRARY"}
                r = sp.run([sys.executable, t / "skill" / "scripts" / "cine.py", "find", "guilt"], capture_output=True, text=True, cwd="/", env=env); self.assertIn(str(t / "cinematic-library"), r.stdout, r.stderr)
            self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_owners_library(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("CINEMATIC_LIBRARY", None)
            try: root, _ = lb.locate()
            except lb.Refused: self.skipTest("no library here")
            self.assertEqual([x for x in lb.audit(lb.Library(root)) if x["severity"] == "error"], [])

    def test_M20_documented_commands(self):
        import walkthrough
        self.assertEqual(walkthrough.run(show=False), [])
