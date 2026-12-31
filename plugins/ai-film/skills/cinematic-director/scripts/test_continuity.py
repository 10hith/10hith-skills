"""Film-local review and edit tests with short generated colour clips."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from continuity import Film, approved, read, verify_handoff


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data))


def movie(path, frames, colour="blue", fps=24):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i",
                    f"color=c={colour}:s=64x64:r={fps}", "-frames:v", str(frames), "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", path], check=True)
    return path


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "direction/shots"
        self.manifest = self.out / "manifest.json"
        self.plan = self.out.parent / "plan.json"
        self.book = dict(film="room", plan=str(self.plan), shots={})
        self.data = dict(title="Room", film="room", fps=[24, 1], shots=[])
        self.export("a", 12)
        self.clip = movie(self.root / "take 1.mp4", 12)
        self.film().attach("a", self.clip)

    def export(self, sid, frames, **handoff):
        self.book["shots"][sid] = dict(current="r001", revisions=dict(r001=dict(generator="generic", fps=[24, 1])))
        shot = dict(id=sid, frames=frames, continuity={"out": {"actor": {"hand": "right"}}},
                    constraints=dict(fixed=["Keep actor identity"]))
        self.data["shots"].append(shot)
        write(self.manifest, self.book)
        write(self.plan, self.data)
        write(self.out / sid / "r001/shot.json", dict(shot=shot))
        write(self.out / sid / "r001/handoff.json", dict(version=1, **handoff))

    def film(self):
        return Film(self.manifest)

    def payload(self, action, sid="a", **values):
        row = self.film().row(sid)
        return dict(action=action, shot=sid, revision=row["revision"], frame=row["frames"]-1,
                    sha256=row["sha256"], observation_revision=row["observation_revision"], **values)

    def accept(self, sid="a"):
        self.film().decide(self.payload("observe", sid, observed={"props": "Tumbler in left hand"}))
        return self.film().decide(self.payload("approve", sid))

    def test_no_guide_or_next(self):
        self.assertIsNone(self.film().view()["shots"][0]["guide"])
        self.assertIn("next shot", self.accept()["message"])
        a = approved(self.out, "a")
        self.assertIn("left", a["observed"]["props"])
        self.assertEqual(a["observed"]["gaze"], "unknown")
        self.assertEqual(a["frame"], 11)
        with self.assertRaises(ValueError):
            self.film().decide(self.payload("approve"))

    def test_conflicting_review(self):
        accept = self.payload("approve")
        with self.assertRaises(ValueError):
            self.film().decide(accept)
        observe = self.payload("observe", observed={"pose": "seated"})
        for wrong in [dict(frame=4), dict(revision="r002"), dict(sha256="old"), dict(observed={})]:
            with self.assertRaises(ValueError):
                self.film().decide({**observe, **wrong})
        self.film().decide(observe)
        with self.assertRaisesRegex(ValueError, "Stale"):
            self.film().decide(accept)
        self.film().decide(self.payload("approve"))
        self.film().decide(self.payload("observe", observed={"gaze": "down"}))
        with self.assertRaises(ValueError):
            approved(self.out, "a")

    def test_replacement(self):
        self.accept()
        old = self.payload("approve")
        movie(self.clip, 12, "red")
        self.assertTrue(self.film().row("a")["stale"])
        with self.assertRaises(ValueError):
            approved(self.out, "a")
        self.film().attach("a", self.clip)
        row = self.film().row("a")
        self.assertIsNone(row["approved"])
        self.assertEqual(row["history"][-1]["supersedes"], old["sha256"])
        with self.assertRaises(ValueError):
            self.film().decide(old)

    def test_full_extension_cut_and_stale_source(self):
        self.accept()
        self.export("b", 6, result_mode="full", source_frames=12, previous=approved(self.out, "a"))
        full = movie(self.root / "full.mp4", 18)
        guide = movie(self.root / "guide.mp4", 6)
        with self.assertRaises(ValueError):
            self.film().attach("b", full, self.clip)
        self.film().attach("b", full, guide)
        self.accept("b")
        cut = self.film().cut()
        self.assertEqual(cut["clips"][1]["in"], 12)
        self.assertEqual(cut["clips"][1]["out"], 17)
        self.assertEqual(cut["total_frames"], 18)
        self.film().attach("a", self.clip)
        with self.assertRaises(ValueError):
            approved(self.out, "b")

    def test_issue_and_correction_J(self):
        self.accept()
        note = self.payload("flag", issue="Slight flicker", blocking=False)
        self.assertNotIn("correction", self.film().decide(note))
        self.assertTrue(approved(self.out, "a"))
        defect = self.payload("flag", issue="Make only the kitchen photographic", blocking=True,
                              preserve="actor performance and tracking camera")
        with patch("continuity.subprocess.run") as sender:
            draft = self.film().decide(defect)["correction"]
            sender.assert_not_called()
        self.assertIn("kitchen", draft)
        self.assertIn("photographic realism", draft)
        self.assertIn("tracking camera", draft)
        self.assertIsNone(self.film().row("a")["approved"])
        with self.assertRaises(ValueError):
            self.film().decide(self.payload("approve"))

    def test_local_only_and_wrong_duration(self):
        with self.assertRaises(ValueError):
            self.film().attach("a", self.root.parent / "foreign.mp4")
        with self.assertRaises(ValueError):
            self.film().attach("a", movie(self.root / "bad.mp4", 11))
        with self.assertRaises(ValueError):
            self.film().attach("a", movie(self.root / "bad.mp4", 12, fps=30))

    def test_export_approved_ending_and_prepare_extension(self):
        import os
        import sys
        import assets
        import hybrid
        from continuity import CINE
        with patch.dict(os.environ, AI_FILM_ASSETS=str(self.root / "private assets")):
            still = self.root / "before.png"
            subprocess.run(["ffmpeg", "-v", "error", "-i", self.clip, "-frames:v", "1", still], check=True)
            draft = self.root / "actor.json"
            write(draft, dict(version=1, id="performer", kind="character", name="Performer", about="Adult engineer.",
                              views=[dict(role="identity", file=still.name)]))
            assets.approve(draft, "Synthetic fixture", write=True)
            beat = dict(id="taste", scene="room", objective="Drink", obstacle="Bad taste", information_change="It is bitter",
                        emotions=dict(son=["suspicion", "disgust"]), audience="Sees the reaction", attention=["face"],
                        patterns=[], pattern_reason="A direct reaction is enough.")
            def shot(sid, frames, action, route, **inputs):
                return dict(id=sid, beats=["taste"], frames=frames, reason="Reveal the taste", learns="The son feels sick",
                            camera_sees="The son and the tumbler.", composition="Medium", blocking="Near the sink",
                            camera=dict(mode="locked", framing="medium", why="See both hands."), cast=["son"],
                            events=[dict(frame=0, who="son", layer="performance", does=action, expression={"jawOpen": 0.2})],
                            graphics=dict(purpose="None", items=[]), constraints=dict(fixed=["Same actor"], flexible=[]),
                            continuity={"in": {}, "out": {}, "changes": []},
                            nodes=[],
                            tracks=[], hybrid=dict(route=route, why="Keep the exact starting pose", **inputs))
            first = shot("drink", 120, "He tastes the drink and grimaces.", "image", start="../before.png")
            second = shot("sink", 192, "He covers his mouth and reaches the sink.", "extend", previous="drink", result="full")
            plan = dict(version=1, title="Bitter", film="room", fps=[24, 1], canvas=[64, 64], look="Soft afternoon sun",
                        style="hybrid-3d-realism", setting=dict(place="Mysuru", language="Kannada"), assumptions=[],
                        registry=dict(son=dict(kind="character", description="An adult engineer", approved="performer@1")),
                        scenes=[dict(id="room", place="Kitchen", summary="A bad drink")], beats=[beat], shots=[first, second])
            write(self.plan, plan)
            hybrid.approve_frame(self.plan, plan, first, "start", still, dict.fromkeys(hybrid.LOOK, "yes"), "Test", True)
            cmd = [sys.executable, "-B", CINE, "export", self.plan, "--generator", "muse", "--shot"]
            run = subprocess.run(cmd + ["drink"], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertNotEqual(subprocess.run(cmd + ["sink"], capture_output=True).returncode, 0)
            self.film().attach("drink", movie(self.root / "drink.mp4", 120))
            result = self.accept("drink")
            self.assertIn("prepared", result, result)
            folder = Path(result["prepared"])
            handoff = read(folder / "handoff.json")
            self.assertEqual(handoff["previous"], approved(self.out, "drink"))
            self.assertEqual((handoff["source_frames"], handoff["requested_frames"]), (120, 192))
            self.assertIn("Tumbler in left hand", (folder / "prompt.txt").read_text())
            self.assertTrue((folder / "performance/son.keyframes.json").is_file())
            self.assertTrue((folder / "job.json").is_file())
            self.assertFalse((folder / "receipt.txt").exists())
            self.film().attach("sink", movie(self.root / "sink.mp4", 312))
            self.assertEqual(self.film().row("sink")["join_frame"], 120)
            self.accept("sink")
            self.assertEqual(self.film().cut()["total_frames"], 312)
            job = read(folder / "job.json")
            verify_handoff(folder, job)
            local_job = [sys.executable, "-B", hybrid.JOB, folder / "job.json"]
            prompt = folder / job["prompt"]
            original = prompt.read_bytes()
            prompt.write_text("Different directions")
            rejected = subprocess.run(local_job + ["write"], capture_output=True, text=True)
            self.assertIn("prompt changed", rejected.stderr)
            self.assertFalse((folder / "muse_message.txt").exists())
            prompt.write_bytes(original)
            for action in ("write", "verify"):
                run = subprocess.run(local_job + [action], capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
            self.film().attach("drink", self.root / "drink.mp4")
            with self.assertRaises(ValueError):
                verify_handoff(folder, job)
            stale = subprocess.run(local_job + ["claim"], capture_output=True, text=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn("approve", stale.stderr)
            self.assertFalse((folder / "receipt.txt").exists())

    def test_preparation_failure_retains_approval(self):
        self.data["shots"].append(dict(id="next", hybrid=dict(previous="a")))
        write(self.plan, self.data)
        self.assertIn("blocked", self.accept()["message"])
        self.assertTrue(approved(self.out, "a"))


if __name__ == "__main__":
    unittest.main()
