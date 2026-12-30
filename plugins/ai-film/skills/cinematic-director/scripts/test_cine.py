#!/usr/bin/env python3
"""Acceptance checks. The render tests need clang++, ffmpeg and the Previz Dashboard, and are skipped without them."""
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

import cine
import library as lb
from test_library import *

SKILL = cine.SKILL
STARTER = SKILL / "examples" / "starter-library"
REPAIR, PLAN, PLAIN = (SKILL / "examples" / x for x in ("repair_04.json", "repair/plan.json", "repair/plan-no-graphics.json"))


def setUpModule():
    """The tests use a fresh copy of the starter library, never the owner's."""
    global _desk
    _desk = tempfile.TemporaryDirectory(); os.environ["CINEMATIC_LIBRARY"] = _desk.name + "/cinematic-library"; lb.init(os.environ["CINEMATIC_LIBRARY"])


def tearDownModule(): os.environ.pop("CINEMATIC_LIBRARY"); _desk.cleanup()


def run(*args):
    r = sp.run([sys.executable, SKILL / "scripts" / "cine.py", *map(str, args)], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def faults(check, data):
    r = cine.Report(); check(data, r)
    return "\n".join(r.errors)


class Timeline(unittest.TestCase):
    def setUp(self): self.t = cine.load(REPAIR)

    def test_supplied_example(self):
        t = self.t
        self.assertEqual(faults(cine.check_timeline, t), "")
        self.assertEqual((t["frames"], t["fps"], len(t["nodes"]), len(t["tracks"])), (96, [24, 1], 5, 8))
        self.assertEqual(cine.evaluate(t, "trace", "trim_end", 24), 1)
        self.assertGreater(cine.shown(t, "ring", 27), .9)
        self.assertEqual(cine.shown(t, "ring", 35), 0)
        self.assertEqual([n["id"] for n in t["nodes"] if n["passes"] == ["review"]], ["guide"])

    def test_each_fault_names_its_field(self):
        def broken(change):
            t = copy.deepcopy(self.t); change(t); return faults(cine.check_timeline, t)
        self.assertRegex(broken(lambda t: t["tracks"][0].update(target="wire")), r"tracks\[0\].*target: unknown node 'wire'")
        self.assertRegex(broken(lambda t: t["nodes"][1].update(id="robot")), r"nodes\[robot\].id: duplicate")
        self.assertRegex(broken(lambda t: t["tracks"][0]["keys"].append([96, 1])), r"trim_end.keys\[3\]: frame 96 is outside 0-95")
        self.assertRegex(broken(lambda t: t["tracks"][0].update(curve="spring")), r"curve: unsupported curve 'spring'.*linear keys")
        self.assertRegex(broken(lambda t: t["nodes"][4]["passes"].append("conditioning")), r"nodes\[guide\].passes: a label must not enter")
        self.assertRegex(broken(lambda t: t["tracks"].append({"target": "camera", "property": "xy", "curve": "linear", "keys": [[0, [0, 0]]]})), "camera moves cannot be keyed")
        self.assertRegex(broken(lambda t: t["nodes"][3].update(anchor="ring") or t["nodes"][3].pop("xy")), "goes round in a circle")
        self.assertRegex(broken(lambda t: t["tracks"][6]["keys"][0].__setitem__(1, .5)), r"plug.xy.keys\[0\]: value 0.5 must be a point")


    def test_back_and_overshoot(self):
        way = lambda curve: [cine.value_at({"curve": curve, "keys": [[0, 10], [100, 20]]}, f) for f in range(101)]
        back, over = way("back"), way("overshoot")
        for v in (back, over): self.assertAlmostEqual(v[0], 10); self.assertAlmostEqual(v[-1], 20)
        self.assertAlmostEqual(min(back), 9, 2); self.assertLessEqual(max(back), 20)      # a tenth back, never too far
        self.assertAlmostEqual(max(over), 21, 2); self.assertGreaterEqual(min(over), 10)  # a tenth too far, never back
        for prop, node in (("opacity", 3), ("trim_end", 2)):
            t = copy.deepcopy(self.t); name = t["nodes"][node]["id"]
            next(k for k in t["tracks"] if (k["target"], k["property"]) == (name, prop))["curve"] = "overshoot"
            self.assertRegex(faults(cine.check_timeline, t), "leaves the range between two keys; use it only for xy")
        t = copy.deepcopy(self.t); next(k for k in t["tracks"] if k["property"] == "scale")["curve"] = "back"
        self.assertEqual(faults(cine.check_timeline, t), "")

    def test_burst(self):
        def tried(**change):
            t = copy.deepcopy(self.t); n = {"id": "hit", "type": "burst", "anchor": "plug", "radius_px": 90, "passes": ["review", "composite"], **change}
            t["nodes"].append({k: v for k, v in n.items() if v is not None}); return faults(cine.check_timeline, t)
        self.assertEqual(tried(arc_deg=[15, 165], strokes=7), "")
        self.assertRegex(tried(radius_px=None), "a burst needs radius_px"); self.assertRegex(tried(passes=["conditioning"]), "a burst must not enter conditioning")
        self.assertRegex(tried(arc_deg=[165, 15]), "smaller to a larger angle"); self.assertRegex(tried(strokes=2), "strokes")

    def test_keys_on_the_motion_pages(self):
        """Every key that is offered for copying must pass the check."""
        nodes = {"trace": {"type": "polyline", "points": [[0, 0], [1, 1]]}, "ring": {"type": "circle", "xy": [.5, .5], "radius_px": 50},
                 "hit": {"type": "burst", "xy": [.5, .5], "radius_px": 50}, "plug": {"type": "proxy", "xy": [.5, .5]}, "robot": {"type": "proxy", "xy": [.5, .5]}}
        found = 0
        for page in (SKILL / "motion").glob("*.md"):
            for block in re.findall(r"```json\n(.*?)```", page.read_text(), re.S):
                tracks = json.loads(f"[{block}]"); found += len(tracks)
                t = {**self.t, "tracks": tracks, "nodes": [{"id": k, "passes": ["review"], **n} for k, n in nodes.items()]}
                self.assertEqual(faults(cine.check_timeline, t), "", page.name)
        self.assertEqual(found, 8)
        self.assertEqual(cine.motion_cards(), ["attention-pulse", "impact-marks", "path-trace"])


class Plans(unittest.TestCase):
    def setUp(self): self.p = cine.load(PLAN)

    def broken(self, change):
        p = copy.deepcopy(self.p); change(p); return faults(cine.check_plan, p)

    def test_examples(self):
        self.assertEqual(faults(cine.check_plan, self.p), "")
        self.assertEqual(faults(cine.check_plan, cine.load(PLAIN)), "")

    def test_continuity(self):
        self.assertRegex(self.broken(lambda p: p["shots"][1]["continuity"]["in"]["plug"].update(visible=True)), "plug.visible")
        self.assertRegex(self.broken(lambda p: p["shots"][1]["continuity"]["in"].pop("plug")), r"in.plug.visible: repair_04 ended with False")
        self.assertRegex(self.broken(lambda p: p["shots"][1]["nodes"][0].update(xy=[.2, .5])), r"robot.side: says 'right' but frame 0 has 'left'")
        # The timeline and the written state agree here, so only the join between the shots can find it.
        def other_gaze(p):
            p["shots"][1]["continuity"]["in"]["robot"]["gaze"] = "bench"; p["shots"][1]["tracks"][1]["keys"][0][1] = "bench"
        self.assertRegex(self.broken(other_gaze), "repair_04 ended with 'offscreen_left', this shot starts with 'bench'")

    def test_graphics(self):
        self.assertRegex(self.broken(lambda p: p["shots"][0]["graphics"]["items"][1].update(clear_by=30)), "still visible at or after frame 30")
        self.assertRegex(self.broken(lambda p: p["shots"][0]["graphics"]["items"].pop()), "its purpose is unknown")
        self.assertRegex(self.broken(lambda p: p["shots"][0]["graphics"]["items"][0].update(technique="easing")), "no card motion/easing.md. Cards: attention-pulse, impact-marks")
        self.assertRegex(self.broken(lambda p: p["shots"][0]["events"][0].update(does="A pulse opens on the connector.")), "names 'pulse'")
        self.assertRegex(self.broken(lambda p: p["shots"][0]["tracks"][5]["keys"][1].__setitem__(1, "faint")), "unresolved pose 'faint'")

    def test_prompt(self):
        for g in ("generic", "muse"):
            text = cine.prompt_of(self.p, self.p["shots"][0], g)
            self.assertIn("Locked camera, medium shot", text)
            order = [text.index(e["does"]) for e in self.p["shots"][0]["events"] if e["layer"] == "performance"]
            self.assertEqual(order, sorted(order))
            for e in self.p["shots"][0]["events"]:
                if e["layer"] == "graphic": self.assertNotIn(e["does"], text)
            self.assertNotIn("Look here", text)
            self.assertIsNone(re.search(r"\b(trace|ring|pulse|fault)\b", text, re.I))


    def test_facing(self):
        def two(p, way="away", **more):
            p["registry"]["robot"]["front_back"] = {"front": "orange", "back": "purple"}
            for s in p["shots"]: s["facing"] = [{"who": c, "way": way, **more} for c in s["cast"] if c == "robot"]
            return p
        old = cine.prompt_of(self.p, self.p["shots"][0], "muse")
        self.assertNotIn("WHICH WAY", old)
        p = two(copy.deepcopy(self.p)); self.assertEqual(faults(cine.check_plan, p), "")
        for g in ("generic", "muse"):
            text = cine.prompt_of(p, p["shots"][0], g)
            for want in ("FROM BEHIND", "ROBOT faces away from us: we see its back (PURPLE)", "turn none round"): self.assertIn(want, text)
        self.assertIn("ORANGE = front and head, PURPLE = back and rear of ROBOT", text)
        p["shots"][0]["facing"].append({"who": "robot", "way": "right", "frame": 24})
        self.assertIn("From 1.00 ROBOT faces right", cine.prompt_of(p, p["shots"][0], "muse"))
        self.assertRegex(self.broken(lambda p: (two(p), p["shots"][0].pop("facing"))), "robot has a front and a back colour, but nothing says which way it faces")
        self.assertRegex(self.broken(lambda p: two(p, frame=9999)), "9999 is outside")
        self.assertRegex(self.broken(lambda p: two(p)["shots"][0]["facing"][0].update(who="ghost")), "'ghost' is not in the cast")
        p = copy.deepcopy(self.p); p["registry"]["robot"]["colour_name"] = "orange front with purple back"; r = cine.Report(); cine.check_plan(p, r)
        self.assertRegex("\n".join(r.warnings), "Put them into front_back")


def battle(*shots):
    """A plan with two sides. Each shot: (directions or None, view or None, targets that turn for a reason)."""
    p = cine.load(PLAN); kinds = {"guns": "prop", "riders": "character", "elephant": "character"}
    p["registry"].update({k: {"kind": v, "description": k} for k, v in kinds.items()})
    p["map"] = {"sides": [{"id": "home", "at": [.5, .9], "who": ["guns", "riders"]}, {"id": "enemy", "at": [.5, .1], "who": ["elephant"]}]}
    base = p["shots"][0]; p["shots"] = []
    for i, (ways, view, turns) in enumerate(shots):
        s = copy.deepcopy(base); s["id"] = f"s{i}"; s["cast"] += list(kinds)
        if ways is not None: s["directions"] = [dict(zip(("who", "does", "screen"), w.split())) for w in ways]
        if view: s["view"] = {"from": view[0], "to": view[1]}
        s["continuity"]["changes"] = [{"target": t, "property": "direction", "why": "seen"} for t in turns]
        p["shots"].append(s)
    return p


class Map(unittest.TestCase):
    EAST, WEST, BEHIND = ([.9, .5], [.5, .5]), ([.1, .5], [.5, .5]), ([.5, 1], [.5, .5])  # where the camera stands

    def says(self, *shots, change=None):
        p = battle(*shots)
        if change: change(p)
        r = cine.Report(); cine.check_map(p, r); return "\n".join(r.errors), "\n".join(r.warnings)

    def test_what_a_camera_sees(self):
        home, enemy = [.5, .9], [.5, .1]
        self.assertEqual(cine.seen_from(dict(zip(("from", "to"), self.EAST)), home, enemy), ["right"])
        self.assertEqual(cine.seen_from(dict(zip(("from", "to"), self.WEST)), home, enemy), ["left"])
        self.assertEqual(cine.seen_from(dict(zip(("from", "to"), self.BEHIND)), home, enemy), ["away"])
        self.assertEqual(cine.seen_from({"from": [.9, .9], "to": [.5, .5]}, home, enemy), ["right", "away"])

    def test_right_ways_are_silent(self):
        self.assertEqual(self.says((["guns fires right", "elephant advances left"], self.EAST, []), (["guns fires away", "elephant advances towards"], self.BEHIND, []),
                                   (["guns fires up", "elephant advances down"], self.BEHIND, []), (["riders flanks", "elephant holds"], None, []),
                                   (["elephant advances left", "elephant retreats right"], self.EAST, ["elephant"])), ("", ""))
        self.assertEqual(self.says(([], None, [])), ("", ""))

    def test_wrong_ways(self):
        """The mistake of the first Panipat film: the guns fire away from the army that comes at them."""
        self.assertRegex(self.says((["elephant advances left", "guns fires left"], None, []))[1], r"s0\].directions\[1\].*guns fires left, which cannot be true together with: elephant advances left")
        self.assertRegex(self.says((["guns fires left"], self.EAST, []))[1], "guns fires left, but from this camera enemy is right. It fires the wrong way")
        self.assertRegex(self.says((["elephant advances right"], self.EAST, []))[1], "from this camera home is left. It goes the wrong way")
        self.assertRegex(self.says((["guns fires down"], self.BEHIND, []))[1], "enemy is away")

    def test_turns_need_a_reason(self):
        turn = lambda *t: self.says((["elephant advances left"], None, []), (["elephant retreats right"], None, t))[1]
        self.assertRegex(turn(), r"s1\].directions\[0\].*elephant turns round")
        for who in ("elephant", "enemy"): self.assertEqual(turn(who), "")
        self.assertRegex(turn("riders"), "turns round")

    def test_changing_places(self):
        cross = lambda *t: self.says((["guns fires right"], None, []), (["guns fires away"], None, []), (["guns fires left"], None, t))[1]
        self.assertRegex(cross(), r"s2\].*changed places on the screen since s0: enemy was right of home, now it is left")
        self.assertEqual(cross("camera"), "")

    def test_gaps_and_names(self):
        self.assertRegex(self.says((None, None, []))[1], "nothing says which way")
        self.assertRegex(self.says((["robot fires left"], None, []))[0], "belongs to no side")
        self.assertRegex(self.says((["guns fires"], None, []))[0], "needs a way on the screen")
        self.assertRegex(self.says(([], ([0, 0], [0, 0]), []))[0], "same point")
        self.assertRegex(self.says(([], None, []), change=lambda p: p.pop("map"))[0], "the plan has no map")
        self.assertRegex(self.says(([], None, []), change=lambda p: p["map"]["sides"][1]["who"].append("guns"))[0], "listed twice")

    def test_whole_plan_and_schema(self):
        self.p = cine.load(PLAN)
        self.assertEqual(faults(cine.check_plan, {**battle((["guns fires right"], self.EAST, [])), "beats": [b for b in self.p["beats"] if b["id"] in self.p["shots"][0]["beats"]]}), "")
        self.assertRegex(faults(cine.check_plan, battle((["guns fires sideways"], None, []))), "screen")


class Library(unittest.TestCase):
    def test_starter_valid_and_index_fresh(self):
        lib = lb.open_library()
        self.assertEqual(lib.files["index.jsonl"], lb.index_text(lib))
        for c in lib.cards.values(): self.assertEqual(faults(lambda x, r: cine.check_pattern(x, r, lib.studies), c), "")
        for s in lib.studies.values(): self.assertEqual(faults(cine.check_study, s), "")

    def test_ingest_twice_and_conflicts(self):
        lib = lb.open_library()
        bundle = {"study": cine.load(STARTER / "studies" / "XIFjLxsyXWU.json"), "patterns": [cine.load(STARTER / "patterns" / "proximity-pressure.json")]}
        for _ in range(2):
            r, log, same = lb.ingest(lib, copy.deepcopy(bundle)); self.assertEqual((r.errors, log, lib.changed()), ([], [], [])); self.assertGreater(same, 0)
        other = copy.deepcopy(bundle)
        other["study"]["observations"][0]["seen"] = "The two keep their distance."
        other["patterns"][0]["evidence"][0]["supports"] = "against"
        r, log, _ = lb.ingest(lib, other)
        self.assertEqual(r.errors, []); self.assertIn("CONFLICT", "\n".join(log))
        self.assertEqual((len(lib.studies["XIFjLxsyXWU"]["observations"]), len(lib.cards["proximity-pressure"]["evidence"])), (3, 2))
        lib = lb.open_library(); renamed = copy.deepcopy(bundle); renamed["study"]["id"] = "again"
        self.assertIn("same source as the study XIFjLxsyXWU", "\n".join(lb.ingest(lib, renamed)[1])); self.assertEqual(lib.changed(), [])

    def test_sparse_and_blind_sources(self):
        s = cine.load(STARTER / "studies" / "XIFjLxsyXWU.json")
        self.assertEqual((s["access"]["timestamps"], s["shots"]), ("approximate", []))
        t = copy.deepcopy(s); t["observations"][1]["confidence"] = "high"
        self.assertIn("a camera move cannot be known", faults(cine.check_study, t))
        t = copy.deepcopy(s); t["shots"] = [{"id": "x", "beats": [], "range_s": [56, 64], "boundary": "verified"}]
        self.assertIn("cannot be verified", faults(cine.check_study, t))
        t = copy.deepcopy(s); t["access"].update(mode="captions", timestamps="approximate")
        self.assertIn("only narrative observations", faults(cine.check_study, t))
        t["observations"] = [{"topic": "narrative", "range_s": [56, 60], "seen": "He says he is the captain.", "confidence": "medium"}]
        self.assertEqual(faults(cine.check_study, t), "")

    def test_find(self):
        find = lambda *w, **q: [x["id"] for x in lb.find(lb.open_library(), w, **q)["chosen"]]
        self.assertEqual(find("awkwardness", cast=2)[0], "proximity-pressure")
        self.assertEqual(find("awkwardness", cast=1), [])
        self.assertEqual(find("nostalgia"), [])


def hit_plan():
    """The repair example with a springing connector, a ring that gathers first, and a burst at frame 84."""
    p = cine.load(PLAN); s = p["shots"][0]
    next(k for k in s["tracks"] if (k["target"], k["property"]) == ("plug", "xy"))["curve"] = "overshoot"
    next(k for k in s["tracks"] if (k["target"], k["property"]) == ("ring", "scale"))["curve"] = "back"
    s["nodes"].append({"id": "hit", "type": "burst", "xy": [.4, .55], "radius_px": 200, "width_px": 20, "strokes": 9, "arc_deg": [15, 165], "colour": "#ffffff", "passes": ["review", "composite"]})
    s["tracks"] += [{"target": "hit", "property": "opacity", "curve": "linear", "keys": [[83, 0], [84, 1], [86, 1], [90, 0]]},
                    {"target": "hit", "property": "scale", "curve": "ease_out", "keys": [[84, .5], [90, 1]]}]
    s["graphics"]["items"].append({"node": "hit", "technique": "impact-marks", "arrives": 84, "clear_by": 90, "fallback": "Leave it out."})
    return p


class Text(unittest.TestCase):
    def test_links_and_routes(self):
        for p in SKILL.rglob("*.md"):
            for link in re.findall(r"\]\(([^)#]+)\)", p.read_text()):
                if "://" not in link: self.assertTrue((p.parent / link).exists(), f"{p.name}: {link}")
        text = (SKILL / "SKILL.md").read_text()
        for f in ("prompts/analyse-video.md", "prompts/direct-story.md", "motion/guide.md", "references/compile-and-review.md", "KNOWLEDGE-MANAGEMENT.md"): self.assertIn(f, text)
        self.assertNotIn("/studies/", text)
        self.assertLess(len(re.search(r"^description: (.*)$", text, re.M)[1]), 1024)


@unittest.skipUnless(shutil.which("clang++") and shutil.which("ffmpeg") and (cine.DASHBOARD / "previz").is_file(), "needs clang++, ffmpeg and the dashboard")
class Render(unittest.TestCase):
    def pixels(self, file, frame, w=320, h=180):
        return sp.check_output(cine.FF + ["-i", str(file), "-vf", f"select=eq(n\\,{frame})", "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])

    def test_export_render_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "shots"
            code, text = run("export", PLAN, "-o", out); self.assertEqual(code, 0, text)
            code, text = run("export", PLAN, "-o", out); self.assertEqual(text.count("unchanged, r001"), 2, text)
            folder = out / "repair_04" / "r001"
            code, text = run("render", folder, "--size", "320x180"); self.assertEqual(code, 0, text)
            v = cine.load(folder / "validation.json")
            self.assertEqual(v["seek"]["faults"], []); self.assertTrue({0, 24, 35, 48, 60, 72, 95} <= set(v["seek"]["frames"]))
            self.assertEqual(set(v["frame_counts"].values()), {96})
            # Differences between two passes, away from compression noise.
            far = lambda a, b, f: sum(abs(x - y) > 40 for x, y in zip(self.pixels(folder / a, f), self.pixels(folder / b, f)))
            self.assertGreater(far("with-graphics.mp4", "conditioning.mp4", 20), 50)   # the trace is there
            self.assertLess(far("with-graphics.mp4", "conditioning.mp4", 50), 20)      # and gone, and no label with it
            self.assertGreater(far("review.mp4", "conditioning.mp4", 50), 50)          # labels only here
            states = cine.load(out / "manifest.json")["shots"]["repair_04"]["revisions"]["r001"]["outputs"]
            self.assertEqual((states["conditioning.mp4"]["state"], states["generated video"]["state"]), ("rendered", "planned"))
            note = Path(tmp) / "review.json"
            note.write_text(json.dumps({"version": 1, "shot": "repair_04", "revision": "r001", "looked_at": "test", "findings": []}))
            code, text = run("review", folder, note); self.assertEqual(code, 0, text)

    def test_new_curves_and_burst_are_drawn(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.json"; path.write_text(json.dumps(hit_plan()))
            code, text = run("export", path, "--shot", "repair_04"); self.assertEqual(code, 0, text)
            folder = Path(tmp) / "shots/repair_04/r001"
            code, text = run("render", folder, "--size", "320x180"); self.assertEqual(code, 0, text)
            v = cine.load(folder / "validation.json")["seek"]
            self.assertEqual(v["faults"], []); self.assertIn(64, v["frames"])   # between the keys at 60 and 72, where the curves differ
            def lit(f, rows):
                a, b = (self.pixels(folder / x, f)[rows[0] * 960:rows[1] * 960:3] for x in ("with-graphics.mp4", "conditioning.mp4"))
                return sum(x - y > 40 for x, y in zip(a, b))
            self.assertEqual(lit(83, (0, 180)), 0); self.assertEqual(lit(91, (0, 180)), 0)
            self.assertGreater(lit(86, (0, 100)), 20); self.assertLess(lit(86, (104, 180)), 5)  # the point is at row 99; only upwards

    def test_portrait_and_moving_camera(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = cine.load(PLAN); p["canvas"] = [1080, 1920]; p["shots"][0]["camera"].update(mode="push", move="a very slow push in")
            path = Path(tmp) / "plan.json"; path.write_text(json.dumps(p))
            code, text = run("export", path); self.assertEqual(code, 0, text)
            code, text = run("render", Path(tmp) / "shots/repair_04/r001", "--size", "180x320"); self.assertEqual(code, 0, text)
            self.assertIn("only the graphics were drawn", text); self.assertFalse((Path(tmp) / "shots/repair_04/r001/conditioning.mp4").exists())
            code, text = run("render", Path(tmp) / "shots/repair_05/r001", "--size", "180x320"); self.assertEqual(code, 0, text)

    def test_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            sp.run(cine.FF + ["-f", "lavfi", "-i", "color=red:s=160x90:r=24:d=1", "-f", "lavfi", "-i", "testsrc=s=160x90:r=24:d=1", "-filter_complex", "[0][1]concat", tmp / "cut.mp4"], check=True)
            sp.run(cine.FF + ["-f", "lavfi", "-i", "testsrc=s=160x90:r=24:d=1", "-vf", "setpts='if(lt(N,12),N/24,0.5+(N-12)/12)/TB'", "-fps_mode", "vfr", tmp / "vfr.mp4"], check=True)
            code, text = run("probe", tmp / "cut.mp4", "-o", tmp / "a"); self.assertEqual(code, 0, text)
            d = cine.load(tmp / "a" / "probe.json"); self.assertEqual((d["frames"], d["variable_frame_rate"], [c["time_s"] for c in d["candidate_cuts"]]), (48, False, [1.0]))
            code, text = run("probe", tmp / "vfr.mp4", "-o", tmp / "b"); self.assertTrue(cine.load(tmp / "b" / "probe.json")["variable_frame_rate"])


if __name__ == "__main__": unittest.main()
