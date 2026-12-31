#!/usr/bin/env python3
"""Checks for performance.py. The tests of class Ekit need the real ekit ($EKIT, the PATH or ~/.local/bin) and are skipped without it."""
import copy
import json
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import unittest

import performance as pf

GUIDE = Path(__file__).resolve().parent.parent / "references/performance.md"
DISGUST, BETRAYAL = [json.loads(x) for x in re.findall(r"```json\n(.*?)```", GUIDE.read_text(), re.S)]
EKIT = pf.find_ekit()
RATES = ([24, 1], [30, 1], [24000, 1001])


def plan_of(events, frames, fps=(24, 1), cast=("son", "mother")):
    """The examples are written at 24 fps; at 30 they keep their seconds."""
    events, k = copy.deepcopy(events), 1.25 if fps[0] == 30 else 1
    for e in events:
        for f in ("frame", "end_frame"):
            if k != 1 and f in e: e[f] = round(e[f] * k)
    people = {w: {"kind": "character", "description": w} for w in ("son", "mother")}
    shot = {"id": "s1", "frames": round(frames * k), "cast": list(cast), "events": events, "nodes": [{"id": "stand_in", "asset": "mother"}]}
    return {"fps": list(fps), "registry": {**people, "tumbler": {"kind": "prop", "description": "a steel tumbler"}}, "shots": [shot]}, shot


def act(frame, who="son", **more): return {"frame": frame, "who": who, "does": "He looks.", "layer": "performance", **more}


class Rules(unittest.TestCase):
    def fault(self, *events, frames=48, **more):
        with self.assertRaises(ValueError) as e: pf.validate(*plan_of(events, frames, **more))
        return str(e.exception)

    def test_old_plans_are_left_alone(self):
        p, s = plan_of([act(0), {"frame": 5, "who": "ring", "does": "pops", "layer": "graphic"}], 48)
        pf.validate(p, s)
        self.assertEqual((pf.export_files(p, s), pf.prompt(p, s)), ({}, ""))

    def test_channels_and_values(self):
        self.assertRegex(self.fault(act(0, expression={"mouthSmile": .4})), r"unknown channel 'mouthSmile'; perhaps mouthSmile(Left|Right)")
        for v in (1.4, -.1, float("nan"), float("inf"), "0.4", None, True): self.assertIn("jawOpen", self.fault(act(0, expression={"jawOpen": v})), v)
        self.assertIn("found only headYaw", self.fault(act(0, expression={"headYaw": 10})))
        pf.validate(*plan_of([act(0, expression={"headYaw": 120, "headPitch": 0, "headRoll": 0})], 48))
        self.assertIn("at least one", self.fault(act(0, expression={})))

    def test_columns_stay_the_same(self):
        self.assertIn("frame 20 differs in browInnerUp", self.fault(act(0, expression={"jawOpen": 0}), act(20, expression={"jawOpen": 0, "browInnerUp": 1})))
        pf.validate(*plan_of([act(0, expression={"jawOpen": 0}), act(20, "mother", expression={"browInnerUp": 1})], 48))

    def test_the_cut(self):
        for end in (49, 10, 9, True, 12.5): self.assertIn("end_frame", self.fault(act(10, end_frame=end)), end)
        self.assertIn("48 is outside 0-47", self.fault(act(48, sound="a door")))
        pf.validate(*plan_of([act(10, end_frame=48)], 48))

    def test_one_face_and_one_voice_at_a_time(self):
        self.assertIn("held to 19, but another starts at 19", self.fault(act(0, end_frame=20, expression={"jawOpen": 0}), act(19, expression={"jawOpen": 1})))
        pf.validate(*plan_of([act(0, end_frame=20, expression={"jawOpen": 0}), act(20, expression={"jawOpen": 1})], 48))
        self.assertIn("same", self.fault(act(5, expression={"jawOpen": 0}), act(5, expression={"browInnerUp": 1})))
        self.assertIn("second line", self.fault(act(0, end_frame=20, dialogue="ಹೌದು."), act(10, dialogue="ಇಲ್ಲ.")))
        pf.validate(*plan_of([act(0, end_frame=20, dialogue="ಹೌದು."), act(10, "mother", dialogue="ಇಲ್ಲ.")], 48))   # An interruption.

    def test_who_and_where(self):
        self.assertIn("not a character", self.fault(act(0, "tumbler", dialogue="Hello")))
        self.assertIn("not in the cast", self.fault(act(0, "mother", expression={"jawOpen": 0}), cast=["son"]))
        self.assertIn("not to a graphic", self.fault({**act(0, sound="pop"), "layer": "graphic"}))
        self.assertIn("unfilled", self.fault(act(0, dialogue="{{kannada_dialogue}}")))
        pf.validate(*plan_of([act(0, "tumbler", sound="a clink"), act(0, "stand_in", expression={"jawOpen": 0})], 48))


class Output(unittest.TestCase):
    def test_words_and_numbers_stand_together(self):
        p, s = plan_of(BETRAYAL, 120); files = pf.export_files(p, s)
        self.assertEqual(set(files), {"performance/performance.md", "performance/son.keyframes.json", "performance/dialogue.srt"})
        rows = [x for x in files["performance/performance.md"].splitlines() if re.match(r"\| \d", x)]
        self.assertEqual(len(rows), len(BETRAYAL))
        for e, row in zip(BETRAYAL, rows): self.assertIn(e["does"], row); self.assertIn(e.get("dialogue", ""), row)
        self.assertIn("eyes own left; head 7° chin down", rows[3])
        self.assertIn("head 38° to own left, 1° chin up", rows[4])
        self.assertIn("not a measurement", files["performance/performance.md"])
        self.assertEqual(files["performance/dialogue.srt"], "1\n00:00:00,500 --> 00:00:01,833\nಅದು ಹಾಲಲ್ಲ, ಅಕ್ಕಿ ತೊಳೆದ ನೀರು.\n")

    def test_same_plan_same_files_and_nothing_changed(self):
        p, s = plan_of(DISGUST, 96); before = copy.deepcopy(p)
        self.assertEqual((pf.export_files(p, s), pf.prompt(p, s)), (pf.export_files(p, s), pf.prompt(p, s)))
        self.assertEqual(p, before)

    def test_added_rows(self):
        at = lambda *events: dict(pf.rows_of({"frames": 48}, events))
        late = at(act(10, expression={"jawOpen": .2}), act(47, expression={"jawOpen": .94}))
        self.assertEqual([late[f]["jawOpen"] for f in (0, 10, 46, 47)], [.2, .2, .92, .94])
        self.assertEqual(list(at(act(0, expression={"jawOpen": .5}))), [0, 46, 47])
        self.assertEqual(list(at(act(0, end_frame=48, expression={"jawOpen": .5}))), [0, 46, 47])

    def test_prompt(self):
        text = pf.prompt(*plan_of(BETRAYAL, 120))
        self.assertIn('0.500–1.833 MOTHER says: "ಅದು ಹಾಲಲ್ಲ, ಅಕ್ಕಿ ತೊಳೆದ ನೀರು."', text)
        self.assertIn("FACE of SON: hold the expression at 0.00-1.00", text)
        self.assertFalse([c for c in (*pf.CHANNELS, *pf.HEAD) if c in text])
        self.assertLess(len(text), 600)
        self.assertIn("MOTHER, off screen, says", pf.prompt(*plan_of(BETRAYAL, 120, cast=["son"])))
        p, s = plan_of([act(24, dialogue="ಯಾಕೆ?")], 48)
        self.assertIn('from 1.00 SON says: "ಯಾಕೆ?"', pf.prompt(p, s))
        self.assertNotIn("performance/dialogue.srt", pf.export_files(p, s))
        self.assertIn("SOUND: 3.33 a steel tumbler", pf.prompt(*plan_of(DISGUST, 96)))

    def test_missing_ekit_leaves_the_numbers_unvalidated(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "plan.json"); f.write_text(json.dumps(plan_of(DISGUST, 96)[0]))
            r = sp.run([sys.executable, "-B", pf.__file__, "check", f, "--ekit", d + "/none"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 3); self.assertIn("UNVALIDATED", r.stdout)


@unittest.skipUnless(EKIT, "ekit was not found")
class Ekit(unittest.TestCase):
    def take(self, events, frames, fps): p, s = plan_of(events, frames, fps); return pf.try_ekit(p, s, EKIT), s

    def value(self, take, us, channel):
        """As ekit reads a take between two rows. For one weight or an unturned head this is a straight line."""
        of = lambda x: x["headDeg"][channel[4:].lower()] if channel in pf.HEAD else x["weights"][take["channels"].index(channel)]
        a = max((x for x in take["samples"] if x["tUs"] <= us), key=lambda x: x["tUs"])
        b = next((x for x in take["samples"] if x["tUs"] > us), None)
        return of(a) if b is None else of(a) + (of(b) - of(a)) * (us - a["tUs"]) / (b["tUs"] - a["tUs"])

    def test_examples_at_each_rate(self):
        for fps in RATES:
            for events, frames in ((DISGUST, 96), (BETRAYAL, 120)):
                got, s = self.take(events, frames, fps); x = got["son"]
                self.assertEqual(x["inspect"]["gaps"], []); self.assertEqual(x["inspect"]["coverage"]["timeFraction"], 1)
                self.assertAlmostEqual(x["inspect"]["durationSeconds"], s["frames"] * fps[1] / fps[0], 5)
                final = [e for e in events if "expression" in e][-1]["expression"]
                for sample in x["take"]["samples"][-2:]:
                    for c, v in zip(x["take"]["channels"], sample["weights"]): self.assertEqual(v, final[c])
                    self.assertEqual([sample["headDeg"][k] for k in ("yaw", "pitch", "roll")], [final[h] for h in pf.HEAD])

    def test_eyes_go_first_and_to_his_left(self):
        for fps in RATES:
            take = self.take(BETRAYAL, 120, fps)[0]["son"]["take"]; slow = 24 * fps[1] / fps[0] if fps[1] > 1 else 1
            at = lambda second, c: self.value(take, second * slow * 1e6, c)
            self.assertGreater(at(1.9, "eyeLookOutLeft"), .4); self.assertGreater(at(1.9, "eyeLookInRight"), .4)
            self.assertAlmostEqual(at(1.9, "headYaw"), 0)
            self.assertGreater(at(2.3, "headYaw"), 10); self.assertAlmostEqual(at(3, "headYaw"), 38)

    def test_two_performers_and_a_key_on_the_last_frame(self):
        head = lambda yaw: {"headYaw": yaw, "headPitch": 3, "headRoll": 0, "jawOpen": .1}
        got, _ = self.take([act(0, expression=head(0)), act(6, "mother", expression={"browInnerUp": .3}), act(47, expression=head(-20))], 48, [30000, 1001])
        self.assertEqual(set(got), {"son", "mother"}); self.assertEqual(got["mother"]["take"]["channels"], ["browInnerUp"])

    def test_same_verdict_as_ekit(self):
        """What this script refuses, ekit refuses too."""
        for rows in ([{"time": 0, "mouthSmile": .1}], [{"time": 0, "jawOpen": 1.4}], [{"time": 0, "headYaw": 3}],
                     [{"time": 0, "jawOpen": 0}, {"time": 1, "browInnerUp": 0}]):
            with tempfile.TemporaryDirectory() as d:
                Path(d, "k.json").write_text(json.dumps(rows))
                r = sp.run([EKIT, "import", "k.json", "-o", "t.ekit.json", "--json"], cwd=d, capture_output=True, text=True)
            self.assertEqual(r.returncode, 4, r.stderr)
            with self.assertRaises(ValueError): pf.validate(*plan_of([act(round(x.pop("time") * 24), expression=x) for x in rows], 48))

    def test_every_channel_name_is_known_to_ekit(self):
        got, _ = self.take([act(0, expression={c: 0 for c in pf.CHANNELS})], 48, [24, 1])
        self.assertEqual(got["son"]["take"]["channels"], pf.CHANNELS); self.assertEqual(got["son"]["inspect"]["unavailableChannels"], [])

    def test_check_command(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "plan.json"); f.write_text(json.dumps(plan_of(BETRAYAL, 120)[0]))
            r = sp.run([sys.executable, "-B", pf.__file__, "check", f, "s1", "--ekit", EKIT], capture_output=True, text=True)
            self.assertEqual((r.returncode, [x.name for x in Path(d).iterdir()]), (0, ["plan.json"]), r.stderr)
        self.assertIn("s1 son: valid", r.stdout); self.assertIn("5.000 s", r.stdout)


if __name__ == "__main__": unittest.main()
