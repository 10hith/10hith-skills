"""Tests for voice.py with made-up sound and a stand-in for ElevenLabs on this Mac. Spends nothing."""
import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import wave
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import voice  # noqa: E402

SCRIPT = Path(voice.__file__)
KEY = "sk_test_only"


def tone(path, *parts):
    """parts: (seconds, loud). A tone where loud, else silence."""
    graph = "".join(f"sine=f=300:d={s},volume={1 if on else 0}[p{i}];" for i, (s, on) in enumerate(parts))
    graph += "".join(f"[p{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-filter_complex", graph, "-ar", "44100", str(path)], check=True)


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *_): pass

    def answer(self, body, kind="application/json", code=200):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def do_GET(self):
        s = self.server; path = self.path.split("?")[0]
        if path == "/v1/user/subscription": self.answer({"tier": s.tier, "character_count": 0, "character_limit": s.credits})
        elif path == "/v1/models":
            self.answer([{"model_id": "eleven_v4", "can_do_text_to_speech": True, "model_rates": {"character_cost_multiplier": 1.0}},
                         {"model_id": "eleven_voice_changer_v2", "can_do_voice_conversion": True}])
        elif path.startswith("/v1/voices/"): self.answer({"name": "Someone", "category": "professional"})
        elif path == "/v2/voices": self.answer({"voices": [{"voice_id": "abc", "name": "Someone", "category": "professional"}]})

    def do_POST(self):
        s = self.server; body = self.rfile.read(int(self.headers["Content-Length"])); s.sent.append((self.path, self.headers["Content-Type"], body))
        if s.refuse: self.answer({"detail": {"status": "paid_plan_required", "message": f"No library voices for {KEY}"}}, code=402)
        elif "/voice-changer/" in self.path: self.answer(s.sound, "audio/mpeg")
        else:
            text = json.loads(body)["text"]; n = len(text)
            self.answer({"audio_base64": base64.b64encode(s.sound).decode(), "alignment": {"characters": list(text), "character_start_times_seconds": [.2 + i / n for i in range(n)], "character_end_times_seconds": [.2 + (i + 1) / n for i in range(n)]}})


class Voices(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d = Path(t.name).resolve(); (self.d / "audio").mkdir()
        tone(self.d / "reply.mp3", (.2, 0), (1, 1), (.4, 0))
        self.web = HTTPServer(("127.0.0.1", 0), Stub); self.web.tier, self.web.credits, self.web.refuse, self.web.sent = "starter", 1000, False, []
        self.web.sound = (self.d / "reply.mp3").read_bytes()
        threading.Thread(target=self.web.serve_forever, daemon=True).start(); self.addCleanup(self.web.server_close); self.addCleanup(self.web.shutdown)
        self.file = self.d / "audio/voice.json"
        self.v = {"version": 1, "film": "t", "fps": [24, 1], "model": "eleven_v4", "cast": {"a": {"voice_id": "VoiceA"}, "b": {"voice_id": "VoiceB"}},
                  "lines": [{"id": "n01", "scene": "s1", "who": "a", "text": "ಅವನು ಬಂದ."}, {"id": "n02", "scene": "s2", "who": "b", "text": "ಹೌದು."}]}

    def run_it(self, *args, fails=None):
        self.file.write_text(json.dumps(self.v, ensure_ascii=False), encoding="utf-8")
        env = {**os.environ, "ELEVENLABS_API": f"http://127.0.0.1:{self.web.server_port}", "ELEVENLABS_API_KEY": KEY}
        r = subprocess.run([sys.executable, str(SCRIPT), args[0], *([str(self.file)] if args[0] in ("check", "speak", "change", "add", "build") else []), *map(str, args[1:])], capture_output=True, text=True, env=env)
        self.assertNotIn(KEY, r.stdout + r.stderr)
        if fails: self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn(fails, r.stderr)
        else: self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def names(self, folder="audio/takes"):
        return sorted(p.name for p in (self.d / folder).glob("*"))

    def test_nothing_is_sent_without_an_agreed_limit(self):
        cost = sum(len(x["text"]) for x in self.v["lines"])
        self.assertIn(f"--spend {cost}", self.run_it("speak"))
        self.run_it("speak", "--spend", cost - 1, fails="more than the agreed")
        self.web.credits = 3; self.run_it("speak", "--spend", 99, fails="Not enough credits")
        self.assertIn("Nothing was sent", (setattr(self.web, "credits", 1000), self.run_it("change", self.d / "reply.mp3", "--line", "n01"))[1])
        self.assertEqual(self.web.sent, []); self.assertEqual(self.names(), [])

    def test_speak_keeps_every_take_and_pays_once(self):
        self.run_it("speak", "--spend", 99); self.assertEqual(self.names(), ["n01_r01.json", "n01_r01.mp3", "n02_r01.json", "n02_r01.mp3"])
        sent = json.loads(self.web.sent[0][2]); self.assertEqual(sent, {"text": "ಅವನು ಬಂದ.", "model_id": "eleven_v4"})
        self.assertIn("Nothing to do", self.run_it("speak", "--spend", 99)); self.assertEqual(len(self.web.sent), 2)
        self.run_it("speak", "--line", "n01", "--spend", 99, fails="--again")
        self.run_it("speak", "--line", "n01", "--again", "--spend", 99); self.assertIn("n01_r02.mp3", self.names())
        self.assertIn("n01_r02.mp3", self.run_it("check")); self.v["lines"][0]["take"] = "n01_r01.mp3"; self.assertIn("n01_r01.mp3", self.run_it("check"))

    def test_a_refusal_stops_at_once_and_hides_the_key(self):
        self.web.refuse = True; self.run_it("speak", "--spend", 99, fails="paid_plan_required"); self.assertEqual(len(self.web.sent), 1); self.assertEqual(self.names(), [])

    def test_library_voices_on_the_free_plan(self):
        self.assertNotIn("free plan", self.run_it("speak")); self.web.tier = "free"; self.assertIn("free plan may not use", self.run_it("speak"))

    def test_changed_text_or_voice_retires_a_take(self):
        self.run_it("speak", "--spend", 99); self.v["lines"][0]["text"] = "ಅವನು ಹೋದ."; self.run_it("build", fails="No take that fits the text: n01")
        self.assertIn("the text has changed", self.run_it("check")); self.v["cast"]["b"]["voice_id"] = "Other"; self.assertIn("the voice has changed", self.run_it("check"))

    def test_change_a_voice(self):
        self.v["cast"]["a"]["change"] = {"accent_strength": .3, "settings": {"stability": .4}}
        self.run_it("change", self.d / "reply.mp3", "--from", .1, "--to", 1.4, "--line", "n01", "--spend", 50)
        path, kind, body = self.web.sent[0]; self.assertTrue(path.startswith("/v1/voice-changer/VoiceA?")); self.assertIn("multipart/form-data", kind)
        for x in (b"eleven_voice_changer_v2", b'{"stability": 0.4}', b'name="accent_strength"', b"RIFF"): self.assertIn(x, body)
        t = json.loads((self.d / "audio/takes/n01_r01.json").read_text()); self.assertEqual((t["kind"], t["source"]["start"], t["words"]), ("changed", .1, None))
        self.run_it("change", self.d / "reply.mp3", "--who", "b", "--out", self.d / "b.wav", "--spend", 50); self.assertAlmostEqual(voice.length(self.d / "b.wav"), 1.6, delta=.06)
        self.run_it("change", self.d / "reply.mp3", "--who", "b", "--out", self.d / "b.wav", "--spend", 50, fails="there already"); self.assertEqual(len(self.web.sent), 2)
        self.v["cast"]["a"]["change"]["model"] = "eleven_multilingual_sts_v2"; self.run_it("check", fails="need eleven_voice_changer_v2")

    def test_one_changed_recording_gives_the_takes_of_its_lines(self):
        self.run_it("change", self.d / "reply.mp3", "--who", "a", "--out", self.d / "a.wav", "--spend", 50)
        self.run_it("add", self.d / "a.wav", "--to", 1, "--line", "n01"); t = json.loads((self.d / "audio/takes/n01_r01.json").read_text()); self.assertEqual((t["kind"], t["voice_id"]), ("changed", "VoiceA"))
        self.run_it("add", self.d / "a.wav", "--line", "n02", fails="in the voice of a"); self.v["cast"]["a"]["voice_id"] = "Other"; self.assertIn("the voice has changed", self.run_it("check"))

    def test_too_long_for_one_request(self):
        tone(self.d / "long.mp3", (301, 1)); self.run_it("change", self.d / "long.mp3", "--line", "n01", "--spend", 9999, fails="too long"); self.assertEqual(self.web.sent, [])

    def test_a_recording_is_divided_at_its_pauses(self):
        tone(self.d / "all.wav", (.5, 0), (1, 1), (.6, 0), (2, 1), (.3, 0)); rows = [r.split() for r in self.run_it("pauses", self.d / "all.wav").splitlines()[1:]]
        self.assertEqual(len(rows), 2)
        for got, want in zip([float(x) for r in rows for x in r[1:3]], (.5, 1.5, 2.1, 4.1)): self.assertAlmostEqual(got, want, delta=.03)
        self.run_it("add", self.d / "all.wav", "--from", .3, "--to", 1.8, "--line", "n01"); self.run_it("add", self.d / "all.wav", "--from", 1.8, "--to", 4.4, "--line", "n02"); self.assertEqual(self.web.sent, [])
        self.run_it("add", self.d / "all.wav", "--from", 3, "--to", 9, "--line", "n02", fails="not inside the file"); self.assertEqual(len(self.names()), 4)
        self.run_it("build"); t = json.loads((self.d / "audio/build/r001/timing.json").read_text()); a, b = t["lines"]
        self.assertAlmostEqual(a["start_s"], .5, delta=.001); self.assertAlmostEqual(a["end_s"] - a["start_s"], 1.17, delta=.03); self.assertAlmostEqual(b["start_s"] - a["end_s"], .35, delta=.002)

    def test_build_frames_and_sound_agree(self):
        for fps in ([24, 1], [30000, 1001]):
            self.v["fps"] = fps; self.run_it("speak", "--spend", 99); self.run_it("build"); folder = sorted((self.d / "audio/build").glob("r*"))[-1]
            t = json.loads((folder / "timing.json").read_text()); s = t["scenes"]
            self.assertEqual(sum(x["frames"] for x in s), t["frames"]); self.assertEqual((s[0]["start_frame"], s[0]["end_frame"], s[1]["end_frame"]), (0, s[1]["start_frame"], t["frames"]))
            self.assertTrue(t["lines"][0]["end_frame"] <= s[1]["start_frame"] <= t["lines"][1]["start_frame"])
            with wave.open(str(folder / "narration.wav")) as w: self.assertEqual(w.getnframes(), round(t["frames"] * fps[1] / fps[0] * voice.RATE))
            for x in t["lines"]: self.assertEqual(" ".join(w["text"] for w in x["words"]), x["text"]); self.assertTrue(x["start_s"] <= x["words"][0]["start"] < x["words"][-1]["end"] <= x["end_s"])
        self.assertIn("Nothing has changed", self.run_it("build")); self.assertEqual(len(self.names("audio/build")), 2)
        self.assertIn("ಅವನು ಬಂದ.", (folder / "narration.srt").read_text(encoding="utf-8"))

    def test_a_changed_take_is_noticed(self):
        self.run_it("speak", "--spend", 99); (self.d / "audio/takes/n01_r01.mp3").write_bytes(b"x"); self.run_it("build", fails="missing or was changed")

    def test_directions_are_not_words(self):
        text = "[softly] Hello  there"; n = range(len(text)); got = voice.words({"characters": list(text), "character_start_times_seconds": list(n), "character_end_times_seconds": [i + 1 for i in n]})
        self.assertEqual(got, [{"text": "Hello", "start": 9, "end": 14}, {"text": "there", "start": 16, "end": 21}]); self.assertIsNone(voice.words(None))

    def test_long_lines_are_divided_only_by_known_words(self):
        text = "One two three four five six seven, eight nine ten. " * 3; w = [{"text": x, "start": i, "end": i + .9} for i, x in enumerate(text.split())]
        line = {"start_s": 0, "end_s": 30, "text": text.strip(), "words": w}; got = voice.cues(line, 0); self.assertGreater(len(got), 1)
        self.assertEqual(" ".join(c[2] for c in got), line["text"]); self.assertTrue(all(len(c[2]) <= 80 for c in got)); self.assertEqual(len(voice.cues({**line, "words": None}, 0)), 1)

    def test_faults_in_the_file(self):
        good = json.dumps(self.v)
        for change, says in ((lambda v: v.update(fps=24), "fps must be"), (lambda v: v["lines"][1].update(id="n01"), "used twice"), (lambda v: v["lines"][1].update(who="z"), "not in the cast"),
                             (lambda v: v["cast"]["a"].update(settings={"stability": 5}), "out of range"), (lambda v: v["lines"][0].update(speed=1), "unknown field"), (lambda v: v["lines"][0].update(take="../x.mp3"), "file name in takes"),
                             (lambda v: v["lines"].append({"id": "n03", "scene": "s1", "who": "a", "text": "x"}), "comes back")):
            self.v = json.loads(good); change(self.v); self.run_it("check", fails=says)

    def test_example_only_lacks_real_voices(self):
        self.v = json.loads((SCRIPT.parent.parent / "examples/voice.json").read_text(encoding="utf-8")); self.assertIn("0 of 3 lines", self.run_it("check"))

    def test_no_key(self):
        b = self.d / "bin"; b.mkdir(); (b / "security").write_text("#!/bin/sh\nexit 44\n"); (b / "security").chmod(0o755)
        env = {k: x for k, x in os.environ.items() if k != "ELEVENLABS_API_KEY"}; env["PATH"] = f"{b}:{env['PATH']}"
        r = subprocess.run([sys.executable, str(SCRIPT), "account"], capture_output=True, text=True, env=env); self.assertEqual(r.returncode, 1); self.assertIn("No ElevenLabs key", r.stderr)


if __name__ == "__main__":
    unittest.main()
