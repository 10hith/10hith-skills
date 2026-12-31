#!/usr/bin/env python3
"""The style hybrid-3d-realism from a request to a checked local job, with made-up media in temporary folders. Sends nothing."""
import contextlib
import copy
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import unittest

import assets as al
import cine
import hybrid as hy

HERE = Path(__file__).resolve().parent
W, H = 180, 320
LOOK = {k: "yes" for k in hy.LOOK}


def ff(*args): sp.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def picture(path, colour, size=(W, H)):
    path.parent.mkdir(parents=True, exist_ok=True); ff("-f", "lavfi", "-i", f"color={colour}:s={size[0]}x{size[1]}", "-frames:v", 1, path); return path


def clip(path, frames, fps=24, sound=False, size=(W, H)):
    path.parent.mkdir(parents=True, exist_ok=True)
    tone = ["-f", "lavfi", "-i", f"sine=d={frames / fps}"] if sound else []
    ff("-f", "lavfi", "-i", f"testsrc=s={size[0]}x{size[1]}:r={fps}", *tone, "-frames:v", frames, "-pix_fmt", "yuv420p", *(["-t", frames / fps] if sound else []), path); return path


def event(frame, who, does, **more): return {"frame": frame, "who": who, "does": does, "layer": "performance", **more}


def shot(i, frames, hybrid, events, cast=("son",), **more):
    return {"id": i, "beats": ["b1"], "frames": frames, "reason": "the taste", "learns": "it was not water", "camera_sees": "He sits on the sofa beside a low table.", "camera": {"mode": "locked", "framing": "medium wide"}, "composition": "He is left of centre.",
            "cast": list(cast), "blocking": "sofa, table", "events": events, "graphics": {"purpose": "None, the face tells it.", "items": []}, "constraints": {"fixed": ["one steel tumbler"], "flexible": ["breathing"]},
            "continuity": {"in": {}, "out": {}, "changes": []}, "nodes": [], "tracks": [], "hybrid": {"why": "test", **hybrid}, **more}


def plan(shots, film="flat", place="Bengaluru, Karnataka, India", language="Kannada", **registry):
    return {"version": 1, "film": film, "title": "The tumbler", "fps": [24, 1], "canvas": [W, H], "look": "Warm afternoon light.", "style": "hybrid-3d-realism", "setting": {"place": place, "language": language}, "assumptions": [],
            "registry": {"son": {"kind": "character", "description": "a thin engineer of thirty with round glasses", "approved": "arun@1", "wardrobe": "arun-home@1"},
                         "mother": {"kind": "character", "description": "a short woman of sixty with a grey bun", "approved": "lakshmi@1"},
                         "home": {"kind": "set", "description": "a lived-in living room with a patterned sofa", "approved": "flat@1"}, **registry},
            "scenes": [{"id": "s1", "place": "living room", "summary": "He drinks."}],
            "beats": [{"id": "b1", "scene": "s1", "objective": "drink", "obstacle": "taste", "information_change": "it is not water", "emotions": {"son": ["calm", "disgust"]}, "audience": "laughs", "attention": ["face"], "patterns": [], "pattern_reason": "none needed"}], "shots": shots}


OPENING = {"cast": {"son": {"position": "on the left of the sofa", "posture": "legs up, leaning back", "expression": "suspicious", "gaze": "past the camera to the right"}}, "props": "A steel tumbler stands on the coffee table, one arm's length from his right hand"}
DRINK = [event(0, "son", "He sits up and puts his feet down."), event(48, "son", "He reaches for the tumbler and drinks."), event(96, "son", "He puts it down, disgusted.")]


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.t = Path(t.name).resolve(); self.env = {"AI_FILM_ASSETS": str(self.t / "library"), "PYTHONDONTWRITEBYTECODE": "1"}
        old = os.environ.get("AI_FILM_ASSETS"); os.environ["AI_FILM_ASSETS"] = self.env["AI_FILM_ASSETS"]
        self.addCleanup(lambda: os.environ.update(AI_FILM_ASSETS=old) if old else os.environ.pop("AI_FILM_ASSETS", None))
        self.base = self.t / "films/flat/direction"; self.base.mkdir(parents=True)

    def cine(self, *args, fails=None, script="cine.py", stdin=None):
        r = sp.run([sys.executable, HERE / script, *map(str, args)], capture_output=True, text=True, env={**os.environ, **self.env}, input=stdin); text = r.stdout + r.stderr
        if fails is None: self.assertEqual(r.returncode, 0, text)
        else: self.assertNotEqual(r.returncode, 0, text); self.assertRegex(text, fails)
        self.assertNotIn("Traceback", text); return text

    def draft(self, i, kind, pictures, name=None, facts=None, **more):
        folder = self.t / "art" / i; views = []
        for k, (role, colour, extra) in enumerate(pictures): picture(folder / f"{k}.png", colour); views.append({"file": f"{k}.png", "role": role, **extra})
        path = folder / "draft.json"; path.write_text(json.dumps({"version": 1, "id": i, "kind": kind, "name": name or i, "about": f"{i} for the tests", "facts": facts or {}, "views": views, **more})); return path

    def approve(self, *a, **k): return self.cine("asset", "approve", self.draft(*a, **k), "--approved", "yes", "--write")

    def cast(self):
        self.approve("arun", "character", [("identity", "red", {})]); self.approve("lakshmi", "character", [("identity", "green", {})])
        self.approve("arun-home", "wardrobe", [("wardrobe", "blue", {"shows": ["front"]})], of="arun@1"); self.approve("flat", "location", [("place", "gray", {})], facts=ROOMS)

    def write(self, p, base=None): path = (base or self.base) / "plan.json"; path.write_text(json.dumps(p)); return path

    def frame(self, path, shot="S1", kind="start", look=LOOK, colour="orange", file=None, **k):
        f = file or picture(path.parent / f"{shot}-{kind}.png", colour); note = path.parent / "look.json"; note.write_text(json.dumps(look))
        return self.cine("frame", path, f, "--shot", shot, "--as", kind, "--look", note, "--approved", "yes", "--write", **k)

    def out(self, i="S1", rev="r001", base=None):
        f = (base or self.base) / "shots" / i / rev; return f, json.loads((f / "handoff.json").read_text()), (f / "prompt.txt").read_text()

    def review(self, i, file, **seen):
        """Attach, observe and approve through the same commands the dashboard uses."""
        m = self.base / "shots/manifest.json"; self.cine("attach", m, i, file, script="continuity.py")
        def row(): return next(x for x in json.loads(self.cine("view", m, script="continuity.py"))["shots"] if x["shot"] == i)
        for act in ("observe", "approve"):
            r = row(); d = {"action": act, **{k: r[k] for k in ("shot", "revision", "sha256", "observation_revision")}, "frame": r["frames"] - 1, **({"observed": seen} if act == "observe" else {})}
            text = self.cine("decide", m, script="continuity.py", stdin=json.dumps(d))
        return json.loads(text)


ROOMS = {"rooms": [{"id": "living-room", "connects": ["dining"]}, {"id": "dining", "connects": ["living-room", "kitchen"]}, {"id": "kitchen", "connects": ["dining"]}],
         "fixtures": [{"id": "sofa", "room": "living-room", "at": [.2, .3]}, {"id": "showcase", "room": "living-room", "at": [.5, .1]}, {"id": "window", "room": "living-room", "at": [.9, .3]}]}


class Assets(Case):
    def test_A_character_and_its_pictures(self):
        values = {k: "plain" for k in hy.fields("character")}; req = self.t / "r.json"
        def ask(folder, **q): req.write_text(json.dumps({"version": 1, "size": [W, H], **q})); return self.t / folder, ("picture", req, "-o", self.t / folder, "--generator", "muse")
        folder, cmd = ask("j1", task="character", values={**values, "character_name": "Arun", "cultural_background": "Kannadiga", "place": "Bengaluru"}); self.cine(*cmd)
        text = (folder / "prompt.txt").read_text(); self.assertIn("Name: Arun", text); self.assertLessEqual(len(text), 3500); self.assertNotIn("{{", text); self.assertTrue((folder / "job.json").is_file())
        self.cine(*ask("j2", task="character", values={})[1], fails="fill in accessories, age"); self.assertFalse((self.t / "j2").exists())
        self.cine(*ask("j2", task="face", references=[])[1], fails="needs an approved character")
        self.approve("arun", "character", [("identity", "red", {})])
        for task, n in (("face", 8), ("turnaround", 8), ("expression", 24)):
            folder, cmd = ask(task, task=task, references=[{"asset": "arun@1"}]); self.cine(*cmd); text = (folder / "prompt.txt").read_text()
            self.assertEqual(len(re.findall(r"^\d+\. ", text, re.M)), n); self.assertIn("@Image1: ARUN", text)
            sp.run([sys.executable, hy.JOB, folder / "job.json", "write"], check=True, stdout=sp.DEVNULL)
        folder, cmd = ask("three", task="expression", views=["disgust", "betrayal"], references=[{"asset": "arun@1"}]); self.cine(*cmd); self.assertIn("2. Betrayal.", (folder / "prompt.txt").read_text())
        folder, cmd = ask("suit", task="wardrobe", values={"wardrobe_description": "a grey office shirt"}, references=[{"asset": "arun@1"}]); self.cine(*cmd); self.assertIn("a grey office shirt", (folder / "prompt.txt").read_text())
        # More views of the same face are a new revision; the first one stays, and the outfit still goes with both.
        self.approve("arun-office", "wardrobe", [("wardrobe", "blue", {"shows": ["front"]})], of="arun@1")
        old = {p.name: p.read_bytes() for p in (al.root() / "arun/1").iterdir()}
        self.approve("arun", "character", [("identity", "red", {}), ("expression", "pink", {"shows": ["disgust"]})])
        self.assertEqual(old, {p.name: p.read_bytes() for p in (al.root() / "arun/1").iterdir()}); self.assertEqual(al.revisions("arun"), [1, 2]); self.assertTrue(al.same_face(al.resolve("arun@1"), al.resolve("arun@2")))

    def test_what_is_refused(self):
        self.approve("arun", "character", [("identity", "red", {})], name="Arun")
        bad = lambda why, *a, **k: self.cine("asset", "approve", self.draft(*a, **k), "--approved", "yes", "--write", fails=why)
        bad("facts.gaze cannot be kept for a character", "ravi", "character", [("identity", "red", {})], facts={"gaze": "left"})
        bad("role 'place'", "ravi", "character", [("place", "red", {})]); bad("unknown view 'glee'", "ravi", "character", [("identity", "red", {}), ("expression", "red", {"shows": ["glee"]})])
        bad("needs of", "ravi-suit", "wardrobe", [("wardrobe", "red", {"shows": ["front"]})])
        d = self.draft("ravi", "character", [("identity", "red", {})], name="Arun")
        self.cine("asset", "approve", d, "--write", fails="needs the owner's yes"); self.assertIn("has the same name", self.cine("asset", "check", d))
        self.assertIn("dry run", self.cine("asset", "approve", d, "--approved", "yes")); self.assertEqual(al.revisions("ravi"), [])
        self.cine("asset", "show", "arun", fails="Choose one of: arun@1"); self.cine("asset", "show", "arun@2", fails="None is used in its place")
        self.assertIn("unchanged", self.approve("arun", "character", [("identity", "red", {})], name="Arun")); self.assertEqual(al.revisions("arun"), [1])

    def test_B_places(self):
        self.approve("flat", "location", [("place", "gray", {})], facts=ROOMS); req = self.t / "r.json"
        q = {"version": 1, "task": "angle", "size": [W, H], "references": [{"asset": "flat@1"}], "values": {"camera_position": "at the window", "camera_orientation": "towards the dining area", "lens_and_framing": "28 mm, wide"}}
        req.write_text(json.dumps(q)); self.cine("picture", req, "-o", self.t / "angle", "--generator", "muse"); text = (self.t / "angle/prompt.txt").read_text()
        for x in ("leads to living room, kitchen", "sofa in the living room, 20% from the left wall", "Do not mirror"): self.assertIn(x, text)
        self.assertIsNone(hy.ANIMATED.search(text), "a photograph needs no word about animation")
        q["values"]["lens_and_framing"] = "stylised wide view"; req.write_text(json.dumps(q)); self.cine("picture", req, "-o", self.t / "x", fails="says 'stylised'")
        for task in ("living-room", "kitchen"):
            req.write_text(json.dumps({"version": 1, "task": f"bengaluru/{task}", "values": {"composition": "Vertical 9:16."}})); self.cine("picture", req, "-o", self.t / task); self.assertIn("Bengaluru", (self.t / task / "prompt.txt").read_text())
        def again(why, change=None, **view):
            facts = copy.deepcopy(ROOMS); change and change(facts); self.cine("asset", "check", self.draft("flat", "location", [("place", "gray", {}), ("angle", "white", view)], facts=facts), fails=why)
        camera = {"camera": {"from": [.5, .9], "to": [.5, .1]}, "room": "living-room"}
        again("The picture is mirrored", **camera, left_to_right=["window", "showcase", "sofa"]); again("'aquarium', which is not in the approved layout", left_to_right=["sofa", "aquarium"])
        again("left for right", lambda f: [x.update(at=[round(1 - x["at"][0], 3), x["at"][1]]) for x in f["fixtures"]]); again("does not lead back", lambda f: f["rooms"][2].update(connects=[]))
        facts = copy.deepcopy(ROOMS); facts["rooms"].append({"id": "balcony", "connects": ["kitchen"]}); facts["rooms"][2]["connects"].append("balcony")
        self.assertIn("new in this place, look at it before a yes: balcony", self.cine("asset", "check", self.draft("flat", "location", [("place", "gray", {}), ("angle", "white", {**camera, "left_to_right": ["sofa", "showcase", "window"]})], facts=facts)))
        self.assertEqual(al.revisions("flat"), [1])


class Shots(Case):
    def setUp(self): super().setUp(); self.cast()

    def first(self, **more):
        path = self.write(plan([shot("S1", 120, {"route": "image", "start": "S1-start.png", "place": "home", "opening": OPENING, **more}, copy.deepcopy(DRINK))])); return path

    def test_C_composite(self):
        path = self.first(); text = self.cine("composite", path, "--shot", "S1", "-o", self.t / "start", "--generator", "muse"); self.assertIn("Nothing was sent", text)
        text = (self.t / "start/prompt.txt").read_text()
        for x in ("@Image1: the place, empty", "@Image2: SON: face", "@Image3: the clothes of SON", "SON (@Image2, @Image3): Position: on the left of the sofa", "Gaze: past the camera", "steel tumbler stands on the coffee table", "Do not prematurely complete the action", "Bengaluru"): self.assertIn(x, text)
        self.assertLessEqual(len(text), 3500)
        self.frame(path, look={**LOOK, "moment": "no, he drinks already"}, fails="the action has not begun.*cannot be approved"); self.frame(path, look={}, fails="says 'nothing'")
        self.cine("export", path, fails="start frame is not approved yet"); self.assertFalse((self.base / "shots/S1").exists())
        self.assertIn("eyelines", self.cine("frame", path))
        # Two people: each keeps the own pictures.
        p = json.loads(path.read_text()); p["shots"][0]["cast"].append("mother"); p["shots"][0]["hybrid"]["opening"]["cast"]["mother"] = {k: "at the door" for k in ("position", "posture", "expression", "gaze")}
        self.write(p); text = self.cine("composite", path, "--shot", "S1", "-o", self.t / "two", "--generator", "generic"); text = (self.t / "two/prompt.txt").read_text()
        for x in ("MOTHER (Image 4)", "Do not blend facial features"): self.assertIn(x, text)
        self.assertNotIn("@Image", text)

    def test_D_image_to_video(self):
        path = self.first(); self.frame(path); text = self.cine("export", path, "--generator", "muse"); folder, h, prompt = self.out()
        self.assertEqual([x["role"] for x in h["inputs"]], ["start"]); self.assertEqual((h["result_mode"], h["source_frames"], h["requested_frames"]), ("full", 0, 120))
        self.assertEqual(h["assets"]["son"], {"asset": "arun@1", "wardrobe": "arun-home@1"})
        for x in ("5 second video", "0.00-2.00 He sits up", "4.00-5.00 He puts it down", "@Image1: the opening frame", "Locked camera"): self.assertIn(x, prompt)
        for x in ("guide", "@Video", "reference video", "{{", "Silent"): self.assertNotIn(x, prompt)
        self.assertLess(len(prompt), 1500, "a short prompt when the picture shows the look"); self.assertFalse((folder / "cpp").exists())
        self.assertIn("unchanged, r001", self.cine("export", path, "--generator", "muse"))
        job = json.loads((folder / "job.json").read_text()); self.assertEqual((job["sound"], job["frames"], job["size"]), ("silent", 120, [W, H])); sp.run([sys.executable, hy.JOB, folder / "job.json", "write"], check=True, stdout=sp.DEVNULL)
        self.assertFalse((folder / "receipt.txt").exists())
        self.cine("render", folder, fails="no blockout")
        # Changed, replaced or repinned references stop the handoff; the old revision stays.
        picture(self.base / "S1-start.png", "black"); self.cine("export", path, fails="not the approved picture"); self.frame(path, colour="orange")
        file = al.root() / "arun/1" / al.resolve("arun@1")["views"][0]["file"]; file.chmod(0o644); was = file.read_bytes(); file.write_bytes(b"x"); self.cine("export", path, fails="changed after its approval"); file.write_bytes(was)
        self.approve("arun", "character", [("identity", "maroon", {})]); p = json.loads(path.read_text()); p["registry"]["son"]["approved"] = "arun@2"; self.write(p)
        self.cine("export", path, fails="whose identity picture differs"); self.assertEqual(self.out()[1], h)

    def test_E_extension(self):
        s2 = shot("S2", 192, {"route": "extend", "previous": "S1", "result": "full", "introduce": ["kitchen"]}, [event(0, "son", "He covers his mouth and runs to the kitchen."), event(120, "son", "He bends over the sink.")],
                  camera={"mode": "track", "framing": "medium", "move": "follows behind him and stops at the kitchen door"})
        p = plan([shot("S1", 120, {"route": "image", "start": "S1-start.png", "place": "home"}, copy.deepcopy(DRINK)), s2], kitchen={"kind": "set", "description": "a small kitchen", "approved": "kitchen@1"})
        p["shots"][0]["continuity"]["out"] = p["shots"][1]["continuity"]["in"] = {"son": {"tumbler": "right hand"}}
        self.approve("kitchen", "location", [("place", "white", {})]); path = self.write(p); self.frame(path)
        text = self.cine("export", path, "--generator", "muse", fails="S2: not exported"); self.assertTrue((self.base / "shots/S1/r001").is_dir()); self.assertFalse((self.base / "shots/S2").exists())
        take = clip(self.base / "shots/S1/r001/take01.mp4", 120, sound=True)
        said = self.review("S1", take, pose="standing, bent forward", props="tumbler in the LEFT hand", gaze="unknown"); self.assertIn("No job sent", said["message"])
        folder, h, prompt = self.out("S2"); self.assertEqual(Path(said["prepared"]), folder)
        self.assertEqual([(x["role"], x.get("slot")) for x in h["inputs"]], [("location", "@Image1"), ("previous", "@Video1")]); self.assertEqual((h["result_mode"], h["source_frames"], h["requested_frames"]), ("full", 120, 192))
        self.assertEqual(h["previous"]["sha256"], h["inputs"][1]["sha256"]); self.assertTrue(any("previous" in x for x in h["unknown"]))
        for x in ("additional 8 seconds", "props: tumbler in the LEFT hand", "overrides every other", "Do not restart or repeat", "@Video1", "Return the whole video", "from the start of the new part"): self.assertIn(x, prompt)
        for x in ("right hand", "gaze: unknown", "{{"): self.assertNotIn(x, prompt)
        job = folder / "job.json"; j = json.loads(job.read_text()); self.assertEqual(j["extends"], {"slot": "@Video1", "frames": 120, "result": "full"}); sp.run([sys.executable, hy.JOB, job, "write"], check=True, stdout=sp.DEVNULL); self.assertIn("312 in all", (folder / "muse_message.txt").read_text())
        clip(folder / "take01.mp4", 312); sp.run([sys.executable, hy.JOB, job, "result"], check=True, stdout=sp.DEVNULL)
        # The other result, the visible fallback from a still, and a clip that was swapped after its approval.
        p["shots"][1]["hybrid"]["result"] = "addition"; self.write(p); self.cine("export", path, "--shot", "S2"); _, h, prompt = self.out("S2", "r002"); self.assertEqual((h["result_mode"], h["source_frames"]), ("addition", 120)); self.assertIn("Return only the new part", prompt)
        p["shots"][1]["hybrid"] = {"why": "the model cannot extend", "route": "still", "previous": "S1"}; self.write(p); self.cine("export", path, "--shot", "S2", "--generator", "muse"); folder, h, prompt = self.out("S2", "r003")
        self.assertEqual([x["role"] for x in h["inputs"]], ["start"]); self.assertEqual(Path(h["inputs"][0]["path"]), folder / "start.png"); self.assertEqual(al.digest(folder / "start.png"), h["inputs"][0]["sha256"]); self.assertEqual(h["result_mode"], "addition"); self.assertIn("LEFT hand", prompt)
        self.assertIn("unchanged, r003", self.cine("export", path, "--shot", "S2", "--generator", "muse"))
        clip(take, 120); self.cine("export", path, "--shot", "S2", fails="changed. Attach again"); del p["shots"][1]["hybrid"]["previous"]; self.write(p); self.cine("export", path, fails="previous: the route still needs it")

    def test_F_two_people_and_speech(self):
        line = "ಏನಾಯ್ತು ಮಗನೇ?"; s = shot("S1", 120, {"route": "references", "place": "home", "opening": {"cast": {"son": OPENING["cast"]["son"], "mother": {k: "at the door" for k in ("position", "posture", "expression", "gaze")}}}},
             [event(0, "mother", "She pats his back gently.", dialogue=line, end_frame=48, sound="a soft pat"), event(60, "son", "He understands what he drank.")], cast=("son", "mother"))
        path = self.write(plan([s])); text = self.cine("export", path, "--generator", "muse"); folder, h, prompt = self.out()
        self.assertEqual([(x["role"], x["who"]) for x in h["inputs"]], [("identity", "son"), ("wardrobe", "son"), ("identity", "mother"), ("location", "home")])
        for x in ("@Image1: SON", "@Image3: MOTHER", f'0.000–2.000 MOTHER says: "{line}"', "The dialogue is in Kannada", "LOOK", "a soft pat"): self.assertIn(x, prompt)
        self.assertEqual(prompt.count(line), 1); job = json.loads((folder / "job.json").read_text()); self.assertEqual((job["sound"], job["srt"]), ("native", "performance/dialogue.srt"))
        # A recording: the model without a slot refuses it, another gets it, and it must fit.
        s["hybrid"]["audio"] = "voice.wav"; ff("-f", "lavfi", "-i", "sine=d=5", self.base / "voice.wav"); self.write(plan([s])); self.cine("export", path, "--generator", "muse", fails="no slot for audio.*timing only"); self.cine("export", path); self.assertEqual(self.out(rev="r002")[1]["inputs"][-1]["slot"], "@Audio1")
        ff("-f", "lavfi", "-i", "sine=d=4", self.base / "voice.wav"); self.cine("export", path, fails="lasts 4.000 s, the shot 5.000 s")
        p = plan([s]); del p["setting"]["language"]; self.write(p); self.cine("export", path, fails="setting.language")

    def test_H_guided(self):
        s = shot("S1", 120, {"route": "guided", "guide": "guide.mp4", "place": "home"}, [event(0, "son", "He opens the car door."), event(60, "mother", "She climbs in first.")], cast=("son", "mother"), camera={"mode": "track", "framing": "wide", "move": "circles the car and stops at the rear door"},
                 facing=[{"who": "son", "way": "right"}])
        p = plan([s]); p["registry"]["son"]["front_back"] = {"front": "orange", "back": "purple"}; p["registry"]["mother"]["colour_name"] = "teal"; path = self.write(p); clip(self.base / "guide.mp4", 120)
        self.cine("export", path, "--generator", "muse"); _, h, prompt = self.out(); self.assertEqual([x["role"] for x in h["inputs"]][-1], "guide"); self.assertEqual(h["inputs"][-1]["sha256"], al.digest(self.base / "guide.mp4"))
        for x in ("@Video1: a silent block animation", "ORANGE = front and head", "TEAL =", "SON faces right", "Do not reproduce primitive geometry", "stops at the rear door"): self.assertIn(x, prompt)
        for args, why in (((self.base / "guide.mp4", 119), "119 frames"), ((self.base / "guide.mp4", 120, 30), "30, 1"), ((self.base / "guide.mp4", 120, 24, True), "has sound")): clip(*args); self.cine("export", path, fails=why)
        clip(self.base / "review.mp4", 120); s["hybrid"]["guide"] = "review.mp4"; self.write(p); self.cine("export", path, fails="carries marks or graphics")
        # With the approved composite as well, and a short guide that this model refuses.
        clip(self.base / "guide.mp4", 120); s["hybrid"].update(route="combined", guide="guide.mp4", start="S1-start.png"); self.write(p); self.frame(path); self.cine("export", path, "--generator", "muse"); self.assertEqual([x["role"] for x in self.out(rev="r002")[1]["inputs"]], ["start", "guide"])
        s["frames"] = 72; self.write(p); clip(self.base / "guide.mp4", 72); self.cine("export", path, "--generator", "muse", fails="no fewer than 96")

    def test_blockout_first(self):
        s = shot("S1", 120, {"route": "guided", "guide": "shots/S1/r001/conditioning.mp4", "place": "home"}, copy.deepcopy(DRINK)); s["nodes"] = [{"id": "son", "type": "proxy", "xy": [.3, .6], "passes": ["review", "conditioning"]}]
        p = plan([s]); p["registry"]["son"]["size"] = [.2, .4]; path = self.write(p); self.cine("export", path, fails="guide is missing"); self.cine("export", path, "--blockout"); f = self.base / "shots/S1/r001"; self.assertTrue((f / "cpp/sequence.cpp").is_file()); self.assertFalse((f / "prompt.txt").exists())
        clip(f / "conditioning.mp4", 120); self.cine("export", path); self.assertEqual(self.out(rev="r002")[1]["route"], "guided")
        self.cine("export", path, "--blockout"); self.assertEqual(json.loads((self.base / "shots/manifest.json").read_text())["shots"]["S1"]["current"], "r002")

    @unittest.skipUnless(shutil.which("clang++") and (cine.DASHBOARD / "previz").is_file(), "needs clang++ and the dashboard")
    def test_drawn_guide(self):
        """The whole way with a real blockout: draw it, name it as the guide, prepare the job."""
        s = shot("S1", 96, {"route": "guided", "guide": "shots/S1/r001/conditioning.mp4", "place": "home"}, [event(0, "son", "He sits.")]); s["nodes"] = [{"id": "son", "type": "proxy", "xy": [.3, .6], "passes": ["review", "conditioning"]}]
        p = plan([s]); p["registry"]["son"].update(size=[.2, .4], colour="#d07020", colour_name="orange"); path = self.write(p); self.cine("export", path, "--blockout"); self.cine("render", self.base / "shots/S1/r001")
        self.cine("export", path, "--generator", "muse"); folder, h, prompt = self.out(rev="r002"); self.assertEqual((h["inputs"][-1]["role"], h["inputs"][-1]["frames"]), ("guide", 96)); self.assertIn("ORANGE =", prompt); self.assertTrue((folder / "job.json").is_file())

    def test_start_end_and_motion(self):
        s = shot("S1", 120, {"route": "start-end", "start": "S1-start.png", "end": "S1-end.png", "place": "home", "opening": OPENING, "closing": OPENING}, copy.deepcopy(DRINK)); path = self.write(plan([s])); self.frame(path)
        self.cine("composite", path, "--shot", "S1", "--as", "end", "-o", self.t / "end"); self.assertIn("closing frame", (self.t / "end/prompt.txt").read_text())
        self.cine("export", path, fails="end frame is missing"); picture(self.base / "S1-end.png", "brown"); self.cine("export", path, fails="end frame is not approved"); self.frame(path, kind="end", colour="brown"); self.cine("export", path, "--generator", "muse"); _, h, _ = self.out(); self.assertEqual([x["role"] for x in h["inputs"]], ["start", "end"]); self.assertIn("end", " ".join(h["unknown"]))
        s["hybrid"] = {"why": "x", "route": "motion", "motion": "dance.mp4", "start": "S1-start.png"}; self.write(plan([s])); clip(self.base / "dance.mp4", 50, 30, size=(320, 240)); self.cine("export", path, "--generator", "muse"); self.assertIn("Copy body movement only", self.out(rev="r002")[2])

    def test_I_new_episode(self):
        path = self.first(); self.frame(path); self.cine("export", path); self.approve("arun-rain", "wardrobe", [("wardrobe", "yellow", {"shows": ["front"]})], of="arun@1"); self.approve("office", "location", [("place", "navy", {})])
        base = self.t / "films/office/direction"; base.mkdir(parents=True); s = shot("S1", 96, {"route": "references", "place": "home"}, [event(0, "son", "He enters, wet.")])
        p = plan([s], film="office", place="Oslo, Norway", language="Norwegian"); p["registry"]["son"]["wardrobe"] = "arun-rain@1"; p["registry"]["home"] = {"kind": "set", "description": "an open-plan office", "approved": "office@1"}
        self.cine("export", self.write(p, base)); _, h, prompt = self.out(base=base); _, was, _ = self.out()
        self.assertEqual((h["assets"]["son"]["asset"], h["assets"]["son"]["wardrobe"]), ("arun@1", "arun-rain@1")); self.assertEqual(was["assets"]["son"]["wardrobe"], "arun-home@1"); self.assertNotIn("previous", h); self.assertIn("Oslo", prompt)
        for x in ("Bengaluru", "Kannada", "tumbler stands", "suspicious"): self.assertNotIn(x, prompt)

    def test_contradictions(self):
        def tried(change): p = plan([shot("S1", 120, {"route": "references", "place": "home"}, copy.deepcopy(DRINK))]); change(p, p["shots"][0]); r = cine.Report(); cine.check_plan(p, r); return "\n".join(r.errors)
        self.assertEqual(tried(lambda p, s: None), "")
        for change, why in ((lambda p, s: p.update(look="A cartoon kitchen."), "world is a photograph"), (lambda p, s: p["registry"]["son"].update(description="a photorealistic human actor"), "people are stylised"),
                            (lambda p, s: s["events"][0].update(does="Subtitles appear below him."), "added in the edit"), (lambda p, s: p.pop("style"), 'needs "style"'), (lambda p, s: p.pop("setting"), "Neither is guessed"), (lambda p, s: s.pop("hybrid"), "needs hybrid in every shot"),
                            (lambda p, s: s["hybrid"].update(start="a.png"), "does not use it"), (lambda p, s: s["hybrid"].update(route="combined", guide="g", motion="m"), "Keep one"), (lambda p, s: p["registry"]["son"].pop("approved"), "name the approved asset"),
                            (lambda p, s: p["registry"]["son"].update(approved="arun"), "does not match"), (lambda p, s: s["hybrid"].update(previous="S9"), "not an earlier shot"), (lambda p, s: s["hybrid"].update(sound="silent") or s["events"][0].update(sound="a cough"), "is silent")):
            self.assertRegex(tried(change), why)
        self.assertEqual(tried(lambda p, s: p.update(look="Never a cartoon kitchen.")), "")


class Words(unittest.TestCase):
    def test_examples(self):
        folder = hy.SKILL / "examples/hybrid"; r = cine.Report(); cine.check_plan(cine.load(folder / "plan.json"), r); self.assertEqual((r.errors, r.warnings), ([], []))
        flat = cine.load(folder / "flat.asset.json"); self.assertEqual(al.check_place(flat["facts"], flat["views"]), []); self.assertIn(cine.load(folder / "expressions.request.json")["task"], hy.tasks())

    def test_every_template(self):
        """Every field can be filled, and what must stay fits a short budget."""
        for f in sorted((hy.STYLES / "hybrid-3d-realism").rglob("*.txt")):
            name = str(f.relative_to(hy.STYLES).with_suffix("")); fields = set(re.findall(r"\{\{(\w+)\}\}", f.read_text())); text = hy.fill(name, dict.fromkeys(fields, "x"))
            self.assertNotRegex(text, r"\{\{|^~"); self.assertLess(len(hy.fill(name, dict.fromkeys(fields, "x"), detail=False)), 3000, name)
            if fields:
                with self.assertRaisesRegex(ValueError, "fill in"): hy.fill(name, {})

    def test_J_correction(self):
        text = hy.correction("environment", {}, "his performance, the camera movement and the timing"); self.assertIn("photographic realism", text); self.assertIn("Preserve: his performance", text)
        with self.assertRaisesRegex(ValueError, "fill in"): hy.correction("contact", {}, "x")

    def test_nothing_can_send(self):
        for f in (HERE / "hybrid.py", HERE / "assets.py"): self.assertNotRegex(f.read_text(), r"claim|go\.sh|agent-desktop|urllib|requests|http")


if __name__ == "__main__": unittest.main()
