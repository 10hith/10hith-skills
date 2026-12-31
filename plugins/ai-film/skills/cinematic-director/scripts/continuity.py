"""Film-local continuity decisions. No network, app control or submission."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

FIELDS = "identity wardrobe pose gaze expression props layout lighting camera momentum audio".split()
CINE = Path(__file__).with_name("cine.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def local(root, path):
    path = Path(path).resolve()
    require(root.resolve() in path.parents, f"Outside {root.name}: {path.name}")
    return path


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def measure(path):
    require(path.is_file() and path.suffix.lower() in (".mov", ".mp4"), "Use a local MOV or MP4")
    data = subprocess.check_output(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                                    "-show_streams", "-of", "json", path], timeout=45)
    streams = json.loads(data)["streams"]
    tracks = [s for s in streams if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]]
    require(len(tracks) == 1, "Expected a single video stream")
    v = tracks[0]
    rate = Fraction(v["avg_frame_rate"])
    require(rate > 0 and rate == Fraction(v["r_frame_rate"]) and int(v.get("nb_frames", 0)) > 0,
            "Frame stepping requires constant fps and a known frame count")
    return dict(clip=str(path), sha256=digest(path), frames=int(v["nb_frames"]),
                fps=[rate.numerator, rate.denominator], silent=not any(s["codec_type"] == "audio" for s in streams))


def append(path, history, entry):
    entry["at"] = datetime.now(timezone.utc).isoformat()
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as f:
        json.dump({"version": 1, "history": history + [entry]}, f, ensure_ascii=False, indent=2)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


class Film:
    def __init__(self, manifest):
        self.path = Path(manifest).resolve()
        self.out = self.path.parent
        self.root = self.out.parent.parent
        require(self.path.name == "manifest.json" and self.out.name == "shots", "Expected direction/shots/manifest.json")
        self.book = read(self.path)
        self.plan_path = local(self.out.parent, self.book["plan"])
        self.plan = read(self.plan_path)
        require(self.plan["film"] == self.book["film"], "Wrong film plan")
        self.order = [s["id"] for s in self.plan["shots"]]
        self.cache = {}

    def revision(self, sid):
        require(sid in self.order and sid in self.book["shots"], f"Export shot {sid} first")
        row = self.book["shots"][sid]
        rev = row["current"]
        require(re.fullmatch(r"[A-Za-z][a-zA-Z0-9_.-]*", sid) and re.fullmatch(r"r[0-9]+", rev), "Invalid shot or revision")
        folder = local(self.out, self.out / sid / rev)
        require(folder == self.out / sid / rev, "Unexpected revision link")
        return folder, row["revisions"][rev]

    def files(self, sid):
        folder, meta = self.revision(sid)
        shot = read(local(folder, folder / "shot.json"))["shot"]
        require(shot["id"] == sid, "Wrong shot in export")
        handoff = local(folder, folder / "handoff.json")
        job = read(handoff) if handoff.exists() else {}
        require(job.get("version", 1) == 1, "Unknown handoff version")
        path = folder / "continuity.json"
        require(not path.is_symlink(), "Linked decision record")
        log = read(path) if path.exists() else {"version": 1, "history": []}
        require(log["version"] == 1, "Unknown decision version")
        return path, meta, shot, job, log["history"]

    def attach(self, sid, clip, guide=None, attempt=None):
        path, meta, shot, job, history = self.files(sid)
        entry = measure(local(self.root, clip))
        prefix = job["source_frames"] if job.get("result_mode") == "full" else 0
        require(entry["fps"] == meta["fps"] and entry["frames"] == prefix + shot["frames"],
                "Result length or fps differs from the exported shot and extension mode")
        entry.update(action="attach", shot=sid, revision=path.parent.name, join_frame=prefix or None,
                     attempt=attempt, guide=None)
        bound = next((i for i in job.get("inputs", []) if i["role"] == "guide"), None)
        if guide or bound:
            ref = measure(local(self.root, guide or bound["path"]))
            require(ref["fps"] == entry["fps"] and ref["frames"] == shot["frames"] and ref["silent"],
                    "Guide must be silent and synchronized with the added action")
            require(not bound or ref["sha256"] == bound["sha256"], "Guide differs from the handoff")
            entry.update(guide=ref["clip"], guide_sha256=ref["sha256"])
        if history:
            entry["supersedes"] = history[-1]["sha256"]
        append(path, history, entry)
        self.cache.clear()
        return {"message": "Attached for review. No ending approved.", **entry}

    def row(self, sid):
        if sid in self.cache:
            return self.cache[sid]
        path, meta, shot, job, history = self.files(sid)
        row = dict(shot=sid, revision=path.parent.name, planned=shot["continuity"]["out"],
                   clip=None, sha256=None, frames=shot["frames"], fps=meta["fps"], guide=None,
                   join_frame=None, observed=None, approved=None, observation_revision=len(history),
                   history=history, issues=[], stale=None)
        self.cache[sid] = row
        if not history:
            return row
        start = max(i for i, e in enumerate(history) if e["action"] == "attach")
        take = history[start]
        row.update({k: take[k] for k in ("clip", "sha256", "frames", "fps", "silent", "join_frame", "guide")})
        row["issues"] = [e for e in history[start:] if e["action"] == "flag"]
        try:
            for key, sha in (("clip", "sha256"), ("guide", "guide_sha256")):
                if take[key]:
                    require(digest(local(self.root, take[key])) == take[sha], f"{key} changed. Attach again")
            previous = job.get("previous")
            if previous:
                require(self.order.index(previous["shot"]) < self.order.index(sid), "Invalid shot dependency")
                require(self.accepted(previous["shot"]) == previous, "Prior ending changed. Export again")
        except (ValueError, OSError) as exc:
            row.update(clip=None, guide=None, stale=str(exc))
            return row
        for e in history[start+1:]:
            if e["action"] == "observe":
                row.update(observed=e["observed"], approved=None)
            if e["action"] == "approve":
                row["approved"] = e["observed"]
            if e["action"] == "flag" and e["blocking"]:
                row["approved"] = None
        return row

    def accepted(self, sid):
        row = self.row(sid)
        require(row["approved"], row["stale"] or f"Review and approve the exact ending of {sid} first")
        approval = next(e for e in reversed(row["history"]) if e["action"] == "approve")
        return {**{k: row[k] for k in ("shot", "revision", "clip", "sha256", "frames", "fps")},
                "frame": approval["frame"], "observed": approval["observed"],
                "observation_revision": approval["observation_revision"]}

    def view(self):
        return dict(version=1, film=self.book["film"], title=self.plan["title"],
                    shots=[self.row(s) for s in self.order if s in self.book["shots"]])

    def cut(self):
        """Read-only candidate ranges for the editor, never a take selection."""
        ranges, start = [], 0
        for sid in self.order:
            chosen = self.accepted(sid)
            row = self.row(sid)
            first = row["join_frame"] or 0
            count = row["frames"] - first
            require(row["fps"] == self.plan["fps"], "Match film fps before assembly")
            ranges.append(dict(id=sid, file=str(Path(chosen["clip"]).relative_to(self.root)),
                               revision=chosen["revision"], sha256=chosen["sha256"],
                               start=start, frames=count, silent=row["silent"],
                               **{"in": first, "out": row["frames"] - 1}))
            start += count
        return dict(film=self.book["film"], fps=self.plan["fps"], clips=ranges,
                    total_frames=start, plan_total_frames=sum(s["frames"] for s in self.plan["shots"]))

    def prepare(self, sid):
        index = self.order.index(sid) + 1
        if index >= len(self.order):
            return {"message": "Ending approved. Add a next shot to the plan to prepare a job."}
        nxt = self.plan["shots"][index]
        if nxt.get("hybrid", {}).get("previous") != sid:
            return {"message": "Ending approved. Link the next shot with hybrid.previous to continue."}
        _, meta = self.revision(sid)
        result = subprocess.run([sys.executable, "-B", CINE, "export", self.plan_path,
                                 "--shot", nxt["id"], "--generator", meta["generator"], "-o", self.out],
                                cwd=self.plan_path.parent, capture_output=True, text=True, timeout=90)
        if result.returncode:
            return {"message": "Ending approved. Preparation blocked. " + (result.stdout + result.stderr)[-1200:]}
        updated = Film(self.path)
        folder, _ = updated.revision(nxt["id"])
        require(read(folder / "handoff.json")["previous"] == updated.accepted(sid), "Check the exported prior ending")
        return {"message": "Ending approved. Next handoff prepared locally. No job sent.", "prepared": str(folder)}

    def decide(self, data):
        sid = data["shot"]
        row = self.row(sid)
        require(row["clip"] and all(data[k] == row[k] for k in ("revision", "sha256", "observation_revision")),
                row["stale"] or "Stale review. Reload before deciding")
        frame, action = data["frame"], data["action"]
        require(type(frame) is int and 0 <= frame < row["frames"], "Invalid review frame")
        require(action == "flag" or frame == row["frames"] - 1, "Review the final frame before accepting an ending")
        path, _, shot, _, history = self.files(sid)
        entry = {k: data[k] for k in ("shot", "revision", "sha256", "frame", "action", "observation_revision")}
        result = {}
        if action == "observe":
            state = data["observed"]
            require(isinstance(state, dict) and set(state) <= set(FIELDS), "Unknown observation field")
            require(all(isinstance(v, str) and len(v) <= 4000 for v in state.values()), "Invalid observation")
            observed = {k: state.get(k, "").strip() or "unknown" for k in FIELDS}
            require(any(v.lower() != "unknown" for v in observed.values()), "Record what is visible first")
            entry["observed"] = observed
            result["message"] = "Observation saved. Review the ending before approval."
        elif action == "approve":
            require(row["observed"] and not row["approved"], "Need a fresh observation before approval")
            require(not any(e["blocking"] for e in row["issues"]), "Blocking issue on this take. Review a replacement.")
            entry["observed"] = row["observed"]
        elif action == "flag":
            issue, keep = data["issue"], data.get("preserve") or ""
            require(isinstance(issue, str) and 0 < len(issue.strip()) <= 4000 and isinstance(keep, str)
                    and len(keep) <= 4000 and type(data["blocking"]) is bool, "Enter the defect and severity")
            entry.update(issue=issue.strip(), blocking=data["blocking"], preserve=keep)
            result["message"] = "Issue recorded."
            if entry["blocking"]:
                fixed = ", ".join(shot["constraints"]["fixed"])
                retain = keep.strip() or "the performance, camera movement, identities, lighting, timing and audio"
                correction = (f"Correct only this defect at frame {frame}: {entry['issue']}\n"
                              f"Preserve {retain}. Keep all unaffected details unchanged.\n"
                              f"Original constraints: {fixed}")
                # Apply the visual repair only to explicit environment drift.
                if re.search(r"\b(kitchen|room|environment|background|set)\b", issue, re.I) and re.search(
                        r"\b(cartoon\w*|animated|photographic|photoreal\w*)\b", issue, re.I):
                    from hybrid import correction as repair
                    correction += "\n" + repair("environment", {}, retain)
                result["correction"] = entry["correction"] = correction
                result["message"] = "Correction drafted. No retry requested or sent."
        else:
            raise ValueError("Unknown decision")
        require(self.book == read(self.path) and history == self.files(sid)[-1]
                and len(history) == row["observation_revision"]
                and digest(local(self.root, row["clip"])) == row["sha256"], "Review changed. Reload")
        append(path, history, entry)
        self.cache.clear()
        if action == "approve":
            try:
                return self.prepare(sid)
            except (KeyError, ValueError, OSError, subprocess.SubprocessError) as exc:
                return {"message": f"Ending approved. Preparation blocked. {exc}"}
        return result


def approved(out, previous):
    return Film(Path(out) / "manifest.json").accepted(previous)


def verify_handoff(folder, job):
    """Recheck the director's approved inputs at the point of use, even before message creation."""
    folder = Path(folder).resolve()
    for file, key in (("handoff.json", "handoff"), (job["prompt"], "prompt"), (job.get("srt"), "srt")):
        if file:
            require(digest(folder / file) == job[key + "_sha256"], f"{key} changed since export")
    handoff = read(folder / "handoff.json")
    require(handoff["version"] == 1, "Unsupported director handoff")
    slots = {ref["slot"]: ref for ref in job["references"]}
    require(set(slots) == {item["slot"] for item in handoff["inputs"] if "slot" in item},
            "Attachment slots changed since export")
    for item in handoff["inputs"]:
        if item["role"] == "timing":
            file = folder / job["srt"]
        else:
            ref = slots[item["slot"]]
            require(ref["use"] == item["role"], f"Changed role for {item['slot']}")
            file = folder / ref["file"]
        require(file.resolve() == Path(item["path"]).resolve() and digest(file) == item["sha256"],
                f"{item['role']} changed since approval. Review and export again.")
    if job["kind"] == "Video":
        manifest = folder.parent.parent / "manifest.json"
        film = Film(manifest)
        current, _ = film.revision(handoff["shot"])
        require(current == folder and handoff["film"] == film.book["film"], "Superseded shot revision")
        if handoff.get("previous"):
            prior = handoff["previous"]
            require(film.accepted(prior["shot"]) == prior, "Prior approval changed. Export again.")
        require(job["frames"] == handoff["requested_frames"] and
                Fraction(str(job["fps"])) == Fraction(*handoff["fps"]), "Shot timing changed since export")
        if handoff["source_frames"]:
            require(job["extends"]["result"] == handoff["result_mode"] and
                    job["extends"]["frames"] == handoff["source_frames"], "Extension changed since export")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("view", "cut", "decide", "attach"):
        sub = commands.add_parser(action)
        sub.add_argument("manifest", type=Path)
        if action == "attach":
            sub.add_argument("shot")
            sub.add_argument("clip", type=Path)
            sub.add_argument("--guide", type=Path)
            sub.add_argument("--attempt")
    args = parser.parse_args()
    if args.action in ("view", "cut"):
        film = Film(args.manifest)
        result = film.view() if args.action == "view" else film.cut()
    else:
        data = json.load(sys.stdin) if args.action == "decide" else None
        with args.manifest.open("rb") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            film = Film(args.manifest)
            result = (film.decide(data) if args.action == "decide"
                      else film.attach(args.shot, args.clip, args.guide, args.attempt))
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, ZeroDivisionError, subprocess.SubprocessError) as error:
        sys.exit(f"Continuity check failed: {error}")
