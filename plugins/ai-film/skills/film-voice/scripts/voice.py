#!/usr/bin/env python3
"""A film's voices: change a recording into a chosen voice, keep takes, and time the film from them.

A voice belongs to Applio, which runs on this computer and costs nothing, or to ElevenLabs, where
`change` and `speak` cost credits: without --spend they send nothing and show the cost.
Everything else is free. Needs Python 3.9 and ffmpeg.
"""
import argparse
import array
import base64
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from datetime import datetime
from fractions import Fraction
from pathlib import Path

API = os.environ.get("ELEVENLABS_API") or "https://api.elevenlabs.io"
KEYCHAIN = "elevenlabs-api-key"
RATE = 48000
FORMAT = "mp3_44100_128"
CHANGER = "eleven_voice_changer_v2"
CHANGE_CREDITS = 1000   # Per minute; pricing page, 31 December 2026.
CHANGE_LIMIT = 300      # Seconds in one request. Applio needs 5.5 GB of memory for as much.
SETTINGS = {"stability": (0, 1), "similarity_boost": (0, 1), "style": (0, 1), "speed": (.7, 1.2), "use_speaker_boost": None}
V2_ONLY = {"accent_strength": (0, 1), "cadence_strength": (0, 1), "melody_strength": (0, 1)}
OWN = {"premade", "cloned", "generated"}   # Voices the free plan may use through the API.
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
APPLIO_APP = Path(os.environ.get("APPLIO_APP") or "/Applications/Applio.app/Contents/Resources/app")
APPLIO_DATA = Path(os.environ.get("APPLIO_DATA") or "~/Library/Application Support/Applio/data").expanduser()
APPLIO_MODEL = "models/pretraineds/hsvc/HSVC-Base-48k_v5_21M.pth"
APPLIO_PITCH = (-24, 24)
# Where the voices were recorded and on what terms, by the first part of their names: the dataset page
# huggingface.co/datasets/IAHispano/hsvc-48k-flac-756h, 31 December 2026. Any other source allows commercial use with credit.
NOT_COMMERCIAL = {"ears", "exp", "gt", "m4", "rav"}
TERMS_UNKNOWN = {"tr"}


class Fault(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Fault(message)


# ---------------------------------------------------------------- ElevenLabs

def find_key():
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if key:
        return key, "ELEVENLABS_API_KEY"
    if shutil.which("security"):
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN, "-w"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip(), f"Keychain, {KEYCHAIN}"
    raise Fault("No ElevenLabs key. The user can store one in Keychain from their own terminal; it asks for the key:\n"
                f'  security add-generic-password -a "$USER" -s {KEYCHAIN} -w')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """The key goes to the address asked for and nowhere else."""
    def redirect_request(self, *_):
        return None


def call(path, query=None, body=None, form=None, paid=False):
    """Returns (parsed JSON or bytes, headers). Never tries again by itself."""
    host = urllib.parse.urlparse(API)
    require(host.scheme == "https" or host.hostname == "127.0.0.1", "ELEVENLABS_API must be an https address")
    key, _ = find_key()
    headers, data = {"xi-api-key": key}, None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    if form is not None:
        data, headers["Content-Type"] = multipart(form)
    url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
    try:
        with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url, data, headers), timeout=600 if paid else 30) as r:
            raw, head = r.read(), r.headers
    except urllib.error.HTTPError as e:
        raise Fault(f"ElevenLabs refused ({e.code}): {reason(e.read())}".replace(key, "<key>"))
    except (urllib.error.URLError, OSError) as e:
        more = " The request may still have been charged: look at the History page before trying again." if paid else ""
        raise Fault(f"No answer from ElevenLabs: {e}.{more}".replace(key, "<key>"))
    return (json.loads(raw) if "json" in (head.get("Content-Type") or "") else raw), head


def reason(raw):
    try:
        d = json.loads(raw)["detail"]
    except (ValueError, KeyError, TypeError):
        return raw[:300].decode("utf-8", "replace")
    if isinstance(d, dict):
        return ": ".join(str(d[k]) for k in ("status", "code", "message") if d.get(k)) or json.dumps(d)
    return json.dumps(d) if isinstance(d, list) else str(d)


def multipart(fields):
    edge, out = uuid.uuid4().hex, b""
    for name, value in fields.items():
        if isinstance(value, Path):
            out += f'--{edge}\r\nContent-Disposition: form-data; name="{name}"; filename="audio{value.suffix}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode() + value.read_bytes() + b"\r\n"
        else:
            out += f'--{edge}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    return out + f"--{edge}--\r\n".encode(), f"multipart/form-data; boundary={edge}"


def account():
    s, _ = call("/v1/user/subscription")
    return s["tier"], s["character_limit"] - s["character_count"], s.get("next_character_count_reset_unix")


def models():
    return {m["model_id"]: m for m in call("/v1/models")[0]}


# ---------------------------------------------------------------- Applio

def applio(model=True):
    """Its Python and its voices by number. A fault says what is missing."""
    python = APPLIO_DATA / ".venv/bin/python"
    require((APPLIO_APP / "core.py").is_file(), f"Applio is not at {APPLIO_APP}. The user can get it from applio.org, or set APPLIO_APP")
    lists = sorted(APPLIO_DATA.glob(".venv/lib/python*/site-packages/hsvc/configs/hsvc_v5_voices.json"))
    require(python.exists() and lists, f"Applio has not finished its setup in {APPLIO_DATA}. Open the app once, or set APPLIO_DATA")
    require(not model or (APPLIO_DATA / APPLIO_MODEL).is_file(), "Applio's base voice model is not here yet. After the user's yes: `applio --download` (87 MB; the first change fetches another 370 MB)")
    return python, {x["id"]: x for x in json.loads(lists[-1].read_text(encoding="utf-8"))["speakers"]}


def terms(x):
    source = x["name"].split("_")[0]
    return "not for commercial use" if source in NOT_COMMERCIAL else "terms unknown" if source in TERMS_UNKNOWN else "commercial, with credit"


def applio_voice(number, voices):
    require(number in voices, f"Applio has no voice {number!r}: see `applio`")   # Applio itself would quietly take another one.
    return voices[number]


def applio_change(python, piece, target, number, pitch):
    """Change one WAV into one voice. Quiet recordings are lifted first."""
    top = peak(piece); require(top > 0, "The recording is silent"); lifted = piece.with_name("lifted.wav")
    ffmpeg("-i", piece, "-af", f"volume={min(100, .7 / top):.4f}", "-ar", RATE, "-y", lifted)
    # -B and the variable: files written into the app would break its signature.
    r = subprocess.run([str(python), "-B", str(APPLIO_APP / "core.py"), "infer", "--input-path", str(lifted), "--output-path", str(target), "--pth-path", str(APPLIO_DATA / APPLIO_MODEL),
                        "--index-path", "", "--index-rate", "0", "--sid", str(number), "--pitch", str(pitch), "--f0-method", "rmvpe", "--export-format", "WAV"],
                       cwd=APPLIO_DATA, capture_output=True, text=True, env={**os.environ, "APPLIO_ROOT": str(APPLIO_DATA), "PYTHONDONTWRITEBYTECODE": "1"})
    require(r.returncode == 0 and target.is_file() and peak(target) > 0, f"Applio made no sound: {(r.stderr or r.stdout).strip()[-500:]}")


def shift(heard, x):
    """Semitones that bring a reader to the usual pitch of a voice."""
    require(x.get("pitch_hz"), f"Applio does not say how high voice {x['id']} is: choose with --pitch")
    return max(APPLIO_PITCH[0], min(APPLIO_PITCH[1], round(12 * math.log2(x["pitch_hz"] / heard))))


# ---------------------------------------------------------------- the voice file

def within(value, limits):
    if limits is None:
        return isinstance(value, bool)
    return isinstance(value, (int, float)) and not isinstance(value, bool) and limits[0] <= value <= limits[1]


def load(path):
    path = Path(path).resolve()
    require(path.is_file(), f"No voice file: {path}")
    try:
        v = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise Fault(f"{path.name} is not valid JSON: {e}")
    bad = []

    def known(where, d, allowed):
        bad.extend(f"{where}: unknown field {k!r}" for k in d if k not in allowed)

    def ranged(where, d, limits):
        bad.extend(f"{where}.{k}: {d[k]!r} is out of range {limits[k] or 'true or false'}" for k in d if k in limits and not within(d[k], limits[k]))

    known("file", v, {"version", "film", "fps", "model", "cast", "lines", "lead", "gap", "tail"})
    if v.get("version") != 1: bad.append("version must be 1")
    if not isinstance(v.get("film"), str) or not v["film"]: bad.append("film is missing")
    f = v.get("fps")
    if not (isinstance(f, list) and len(f) == 2 and all(type(x) is int and x > 0 for x in f)): bad.append("fps must be like the plan's: [24, 1]")
    for k, usual in (("lead", .5), ("gap", .35), ("tail", 1.0)):
        if not within(v.setdefault(k, usual), (0, 60)): bad.append(f"{k} must be seconds, 0 to 60")
    cast = v.get("cast") if isinstance(v.get("cast"), dict) else {}
    if not cast: bad.append("cast is empty")
    for who, c in cast.items():
        at = f"cast.{who}"; known(at, c, {"name", "applio", "voice_id", "settings", "change", "note"})
        if "applio" in c:
            a = c["applio"] if isinstance(c["applio"], dict) else {}; known(at + ".applio", a, {"voice", "pitch"})
            if type(a.get("voice")) is not int: bad.append(f"{at}.applio.voice is missing: a number from `applio`")
            if "pitch" in a and not (type(a["pitch"]) is int and within(a["pitch"], APPLIO_PITCH)): bad.append(f"{at}.applio.pitch must be whole semitones, {APPLIO_PITCH[0]} to {APPLIO_PITCH[1]}")
            if set(c) & {"voice_id", "settings", "change"}: bad.append(f"{at}: {sorted(set(c) & {'voice_id', 'settings', 'change'})} belong to ElevenLabs. Give applio or voice_id, not both")
            continue
        if not re.fullmatch(r"[A-Za-z0-9]+", str(c.get("voice_id") or "")): bad.append(f"{at}: no voice. Give applio, or a voice_id from `voices`")
        known(at + ".settings", c.get("settings", {}), SETTINGS); ranged(at + ".settings", c.get("settings", {}), SETTINGS)
        ch = c.get("change", {}); known(at + ".change", ch, {"model", "settings", "remove_background_noise", *V2_ONLY}); ranged(at + ".change", ch, {**V2_ONLY, "remove_background_noise": None})
        usable = {k: x for k, x in SETTINGS.items() if k != "speed"}
        known(at + ".change.settings", ch.get("settings", {}), usable); ranged(at + ".change.settings", ch.get("settings", {}), usable)
        if ch.get("model", CHANGER) != CHANGER and set(ch) & set(V2_ONLY): bad.append(f"{at}.change: {sorted(set(ch) & set(V2_ONLY))} need {CHANGER}")
    seen, scenes = set(), []
    if not v.get("lines"): bad.append("lines is empty")
    for i, x in enumerate(v.get("lines") or []):
        at = f"line {x.get('id') or i + 1}"; known(at, x, {"id", "scene", "who", "text", "say", "after", "take"})
        if not NAME.fullmatch(str(x.get("id") or "")): bad.append(f"{at}: id may hold letters, digits, - and _")
        if x.get("id") in seen: bad.append(f"{at}: the id is used twice")
        seen.add(x.get("id"))
        if x.get("who") not in cast: bad.append(f"{at}: {x.get('who')!r} is not in the cast")
        if not str(x.get("text") or "").strip(): bad.append(f"{at}: text is empty")
        if "{{" in str(x.get("text")) + str(x.get("say")): bad.append(f"{at}: an unfilled place {{{{...}}}}")
        if "after" in x and not within(x["after"], (0, 60)): bad.append(f"{at}: after must be seconds, 0 to 60")
        if "take" in x and Path(str(x["take"])).name != x["take"]: bad.append(f"{at}: take is a file name in takes/")
        if not x.get("scene"): bad.append(f"{at}: scene is missing")
        elif not scenes or scenes[-1] != x["scene"]:
            if x["scene"] in scenes: bad.append(f"{at}: scene {x['scene']} comes back after another scene")
            scenes.append(x["scene"])
    require(not bad, "\n".join(bad))
    v["_folder"] = path.parent
    return v


def voice_of(c):
    """What a take remembers of its voice."""
    return f"applio:{c['applio']['voice']}" if "applio" in c else c["voice_id"]


def the_line(v, name):
    found = [x for x in v["lines"] if x["id"] == name]
    require(found, f"No line {name!r}. There are: {', '.join(x['id'] for x in v['lines'])}")
    return found[0]


# ---------------------------------------------------------------- takes

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def takes(v, line):
    """Every take of a line, oldest first."""
    out = []
    for f in (v["_folder"] / "takes").glob(line["id"] + "_r*.json"):
        m = re.fullmatch(re.escape(line["id"]) + r"_r(\d+)", f.stem)
        if m:
            t = json.loads(f.read_text(encoding="utf-8")); t["_file"] = f.parent / t["file"]; out.append((int(m[1]), t))
    return [t for _, t in sorted(out, key=lambda x: x[0])]


def out_of_date(v, line, t):
    """Why a take no longer belongs to its line, or nothing."""
    if t["text"] != line["text"]: return "the text has changed"
    if t["kind"] == "spoken" and t["said"] != line.get("say", line["text"]): return "what is said has changed"
    if t["kind"] != "recorded" and t["voice_id"] != voice_of(v["cast"][line["who"]]): return "the voice has changed"
    return None


def choose(v, line):
    """The pinned take, else the newest one that still fits. None if there is nothing yet."""
    have = takes(v, line)
    if "take" in line:
        t = next((t for t in have if t["file"] == line["take"]), None)
        require(t, f"{line['id']}: the chosen take {line['take']} is not in takes/")
        why = out_of_date(v, line, t); require(not why, f"{line['id']}: {why} since the chosen take {line['take']}")
    else:
        t = next((t for t in reversed(have) if not out_of_date(v, line, t)), None)
    if t:
        require(t["_file"].is_file() and digest(t["_file"]) == t["sha256"], f"{line['id']}: {t['file']} is missing or was changed")
    return t


def keep(v, line, suffix, write, **facts):
    """Save a take under the next number, sound first and its facts last. Nothing is overwritten."""
    folder = v["_folder"] / "takes"; folder.mkdir(exist_ok=True)
    used = [int(m[1]) for f in folder.iterdir() for m in [re.fullmatch(re.escape(line["id"]) + r"_r(\d+)", f.stem)] if m]
    base = f"{line['id']}_r{max(used, default=0) + 1:02d}"; sound = folder / (base + suffix)
    write(sound)
    record(folder / (base + ".json"), sound, line=line["id"], who=line["who"], text=line["text"], **facts)
    return sound


def record(path, sound, **facts):
    facts = {"version": 1, "file": sound.name, "sha256": digest(sound), "seconds": round(length(sound), 3), "made": datetime.now().astimezone().isoformat(timespec="seconds"), **facts}
    with open(path, "x", encoding="utf-8") as f: f.write(json.dumps(facts, ensure_ascii=False, indent=1) + "\n")


# ---------------------------------------------------------------- sound

FILL = "aresample=async=1:first_pts=0"   # Phone and browser recordings leave holes in time. Without this, later sounds move forward.


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *map(str, args)], capture_output=True)
    require(r.returncode == 0, f"ffmpeg: {r.stderr.decode('utf-8', 'replace').strip()[:400]}")
    return r.stdout


def length(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "format=duration:stream=index", "-of", "json", str(path)], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    require(r.returncode == 0 and d.get("streams"), f"No sound in {path}")
    return float(d["format"]["duration"])


def samples(path):
    a = array.array("h"); a.frombytes(ffmpeg("-i", path, "-map", "0:a:0", "-af", FILL, "-f", "s16le", "-ac", 1, "-ar", RATE, "-"))
    if sys.byteorder == "big": a.byteswap()
    return a


def peak(path):
    a = samples(path); return max(max(a), -min(a)) / 32768 if a else 0


def usual_pitch(path):
    """The middle pitch of a voice in Hz, from its loudest moments."""
    rate, size, least, most = 8000, 480, 18, 133   # 60 to 444 Hz.
    a = array.array("h"); a.frombytes(ffmpeg("-i", path, "-map", "0:a:0", "-af", "highpass=f=70,lowpass=f=900", "-f", "s16le", "-ac", 1, "-ar", rate, "-"))
    if sys.byteorder == "big": a.byteswap()
    spots = sorted(range(0, len(a) - size - most, 160), key=lambda i: -sum(x * x for x in a[i:i + size:4]))
    found = []
    for i in spots[:max(1, min(400, len(spots) * 2 // 5))]:
        base = a[i:i + size]; power = sum(x * x for x in base)
        if not power: continue
        fit = [sum(x * y for x, y in zip(base, a[i + lag:i + lag + size])) / math.sqrt(power * (sum(y * y for y in a[i + lag:i + lag + size]) or 1)) for lag in range(least, most + 1)]
        best = max(fit)
        if best < .7: continue   # Not a voiced sound.
        k = next(k for k in range(len(fit)) if fit[k] >= .9 * best and (not k or fit[k] >= fit[k - 1]) and (k + 1 == len(fit) or fit[k] >= fit[k + 1]))
        found.append(rate / (k + least))
    require(len(found) >= 10, "Too little clear speech in this recording to find its pitch")
    return sorted(found)[len(found) // 2]


def loud(a, quiet=-40):
    """Stretches of sound as (start, end) in samples. `quiet` is in dB below the loudest moment."""
    step = RATE // 100
    level = [max(max(a[i:i + step]), -min(a[i:i + step])) for i in range(0, len(a), step)]
    line = max(level, default=0) * 10 ** (quiet / 20); out = []
    for i, x in enumerate(level):
        if x > line:
            if out and out[-1][1] == i * step: out[-1][1] = (i + 1) * step
            else: out.append([i * step, (i + 1) * step])
    return [(s, min(e, len(a))) for s, e in out]


def phrases(a, gap, quiet):
    out = []
    for s, e in loud(a, quiet):
        if out and s - out[-1][1] < gap * RATE: out[-1][1] = e
        else: out.append([s, e])
    return out


def cut(source, target, start, end):
    """A stretch of any sound or video file, as a WAV."""
    source = Path(source); require(source.is_file(), f"No file: {source}")
    whole = length(source); end = whole if end is None else end; start = start or 0
    require(0 <= start < end <= whole + .05, f"{start} to {end} s is not inside the file of {whole:.3f} s")
    ffmpeg("-i", source, "-map", "0:a:0", "-af", f"{FILL},atrim=start={start}:end={end},asetpts=PTS-STARTPTS", "-ac", 1, "-ar", RATE, "-n", target)


def words(alignment):
    """Word times from character times. Directions in [brackets] are not words."""
    if not alignment: return None
    out, now, inside = [], None, False
    for c, s, e in zip(alignment["characters"], alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]):
        if c == "[": inside = True
        if inside or c.isspace():
            now = None; inside = inside and c != "]"; continue
        if now: now["text"] += c; now["end"] = round(e, 3)
        else: now = {"text": c, "start": round(s, 3), "end": round(e, 3)}; out.append(now)
    return out


# ---------------------------------------------------------------- commands that cost credits, except with Applio

def afford(cost, spend, what):
    """Shows the price. True only when the user's limit covers it."""
    tier, left, _ = account()
    print(f"{what}: about {cost} credits. Plan {tier}, {left} credits left.")
    require(cost <= left, "Not enough credits. Nothing was sent.")
    if spend is None:
        print(f"Nothing was sent. After the user's yes, run it again with --spend {cost}"); return False
    require(cost <= spend, f"That is more than the agreed {spend}. Nothing was sent.")
    return True


def warn_voice(who, c, tier_checked=[None]):
    if tier_checked[0] is None: tier_checked[0] = account()[0]
    d, _ = call(f"/v1/voices/{c['voice_id']}")
    if tier_checked[0] == "free" and d.get("category") not in OWN:
        print(f"warning  {who}: {d['name']} comes from the Voice Library, which the free plan may not use through the API")


def speak(args):
    v = load(args.file); require(v.get("model"), "The voice file names no speaking model: see `models`"); model = models().get(v["model"])
    require(model and model.get("can_do_text_to_speech"), f"{v['model']} is not a speaking model of this account: see `models`")
    wanted = [the_line(v, x) for x in dict.fromkeys(args.line)] if args.line else v["lines"]; todo = []
    for x in wanted:
        require("applio" not in v["cast"][x["who"]] or choose(v, x) and not args.line, f"{x['id']}: {x['who']} has an Applio voice, which changes a recording and does not read text")
        if choose(v, x) and not args.again:
            require(not args.line, f"{x['id']} has a take. A new one costs again: --again"); continue
        todo.append(x)
    if not todo: print("Every line has a take. Nothing to do."); return
    for who in dict.fromkeys(x["who"] for x in todo): warn_voice(who, v["cast"][who])
    each = float((model.get("model_rates") or {}).get("character_cost_multiplier", 1)); cost = 0
    for x in todo:
        n = math.ceil(len(x.get("say", x["text"])) * each); cost += n
        print(f"  {x['id']:<8} {x['who']:<12} {n:>5}  {x.get('say', x['text'])}")
    if not afford(cost, args.spend, f"{len(todo)} lines with {v['model']}"): return
    for x in todo:
        c, said = v["cast"][x["who"]], x.get("say", x["text"]); body = {"text": said, "model_id": v["model"]}
        if c.get("settings"): body["voice_settings"] = c["settings"]
        if v["model"] == "eleven_multilingual_v2":   # Needs its neighbours for an even tone.
            i = v["lines"].index(x); near = lambda k: v["lines"][k]["text"] if 0 <= k < len(v["lines"]) and v["lines"][k]["who"] == x["who"] else None
            body.update({k: t for k, t in (("previous_text", near(i - 1)), ("next_text", near(i + 1))) if t})
        answer, head = call(f"/v1/text-to-speech/{c['voice_id']}/with-timestamps", {"output_format": FORMAT}, body, paid=True)
        sound = base64.b64decode(answer["audio_base64"])
        f = keep(v, x, ".mp3", lambda p: p.write_bytes(sound), kind="spoken", said=said, voice_id=c["voice_id"], voice=c.get("name"), model=v["model"], settings=c.get("settings"), credits=head.get("character-cost"), words=words(answer.get("alignment")))
        print(f"saved    {f}")


def change(args):
    v = load(args.file)
    require(bool(args.line) != bool(args.out), "Give --line for a take of a line, or --out for a separate file")
    line = the_line(v, args.line) if args.line else None
    who = line["who"] if line else args.who
    require(who in v["cast"], "Say whose voice it becomes: --who NAME, one of the cast")
    if line: require(args.who in (None, who), f"{line['id']} belongs to {who}")
    else:
        out = Path(args.out).resolve(); require(out.suffix in (".mp3", ".wav") and out.parent.is_dir(), "--out must be an .mp3 or .wav in a folder that exists")
        require(not out.exists() and not out.with_suffix(".json").exists(), f"{out} is there already. Choose a new name")
    c = v["cast"][who]; source = {"file": str(Path(args.recording).resolve()), "start": args.start or 0}
    if "applio" in c:
        python, voices = applio(); x = applio_voice(c["applio"]["voice"], voices)
        require("pitch" in c["applio"], f"cast.{who}.applio has no pitch: `audition` the reader's recording with --voice {x['id']} finds it")
    how = c.get("change", {}); name = how.get("model", CHANGER)
    model = None if "applio" in c else models().get(name)
    require("applio" in c or model and model.get("can_do_voice_conversion"), f"{name} cannot change voices: see `models`")
    with tempfile.TemporaryDirectory() as t:
        piece = Path(t) / "piece.wav"; cut(args.recording, piece, args.start, args.end); seconds = length(piece)
        require(seconds <= CHANGE_LIMIT, f"{seconds:.1f} s is too long. One request takes {CHANGE_LIMIT} s: cut it in a pause with --from and --to")
        source.update(sha256=digest(args.recording), seconds=round(seconds, 3))
        if "applio" in c:
            came = Path(t) / "came.wav"; applio_change(python, piece, came, x["id"], c["applio"]["pitch"])
            facts = dict(kind="changed", voice_id=voice_of(c), voice=x["name"], model=Path(APPLIO_MODEL).stem, change=c["applio"], source=source)
            if line: out = keep(v, line, ".wav", lambda p: ffmpeg("-i", came, "-ar", RATE, "-n", p), words=None, **facts)
            else: ffmpeg("-i", came, "-ar", RATE, "-n", out); record(out.with_suffix(".json"), out, who=who, **facts)
            changed(out, seconds); return
        warn_voice(who, c)
        if not afford(math.ceil(seconds / 60 * CHANGE_CREDITS), args.spend, f"{seconds:.1f} s to {c.get('name') or c['voice_id']} with {name}"): return
        form = {"audio": piece, "model_id": name, **{k: x for k, x in how.items() if k in V2_ONLY}}
        if how.get("settings"): form["voice_settings"] = json.dumps(how["settings"])
        if how.get("remove_background_noise"): form["remove_background_noise"] = "true"
        sound, head = call(f"/v1/voice-changer/{c['voice_id']}", {"output_format": FORMAT}, form=form, paid=True)
        require(isinstance(sound, bytes) and sound, f"ElevenLabs sent no sound: {str(sound)[:200]}")
        facts = dict(kind="changed", voice_id=c["voice_id"], voice=c.get("name"), model=name, change=how, credits=head.get("character-cost"), source=source)
        if line: out = keep(v, line, ".mp3", lambda p: p.write_bytes(sound), words=None, **facts)
        else:
            if out.suffix == ".mp3": out.write_bytes(sound)
            else:
                came = Path(t) / "came.mp3"; came.write_bytes(sound); ffmpeg("-i", came, "-ar", RATE, "-n", out)
            record(out.with_suffix(".json"), out, who=who, **facts)
    changed(out, seconds)


def changed(out, seconds):
    print(f"saved    {out}")
    if abs(length(out) - seconds) > .05: print(f"warning  it lasts {length(out):.3f} s, the recording {seconds:.3f} s: check the lips and the cut")


# ---------------------------------------------------------------- free commands

def audition(args):
    """One recording in several Applio voices, to choose from."""
    python, voices = applio(); chosen = [applio_voice(n, voices) for n in dict.fromkeys(args.voice)]
    folder = Path(args.out).resolve(); require(folder.is_dir(), f"No folder: {folder}")
    if args.pitch is None: [shift(100, x) for x in chosen]   # A fault before the work, not in the middle.
    with tempfile.TemporaryDirectory() as t:
        piece = Path(t) / "piece.wav"; cut(args.recording, piece, args.start, args.end)
        require(length(piece) <= 60, "Choose with a minute or less: --from and --to")
        top = peak(piece); require(top > 0, "The recording is silent"); heard = usual_pitch(piece)
        print(f"The reader's usual pitch is {heard:.0f} Hz.")
        if top < .1: print("warning  the recording is very quiet; lifting it also lifts its noise. Record closer to the microphone")
        for x in chosen:
            pitch = shift(heard, x) if args.pitch is None else args.pitch; out = folder / f"{Path(args.recording).stem}_{x['id']}_{pitch:+d}.wav"
            if out.exists(): print(f"there    {out}")
            else: applio_change(python, piece, out, x["id"], pitch); print(f"saved    {out}")
            print(f'         {x["name"]}, {terms(x)}: "applio": {{"voice": {x["id"]}, "pitch": {pitch}}}')


def show_applio(args):
    python, voices = applio(model=False)
    if args.download:
        r = subprocess.run([str(python), "-I", "-B", "-c", "import sys; from pathlib import Path; from hsvc.hub import PRETRAINED_MODELS as m, download_file as d; d(m['v5'][1], Path(sys.argv[1]), m['v5'][2])", str(APPLIO_DATA / APPLIO_MODEL)], capture_output=True, text=True)
        require(r.returncode == 0, f"The download failed: {r.stderr.strip()[-300:]}")
    print("Applio is here, " + ("with its base voice model." if (APPLIO_DATA / APPLIO_MODEL).is_file() else "without its base voice model: after the user's yes, `applio --download`"))
    found = [x for x in voices.values() if args.low <= x.get("pitch_hz", args.low) <= args.high and all(w.lower() in [x["name"].lower(), *x["name"].lower().split("_"), *x["languages"]] for w in args.words)]
    shown = [x for x in found if args.all or terms(x).startswith("commercial")]
    print("voice  pitch  language  name")
    for x in sorted(shown, key=lambda x: x.get("pitch_hz", 0)): print(f"{x['id']:>5}  {format(x['pitch_hz'], '.0f') if 'pitch_hz' in x else '?':>3} Hz  {','.join(x['languages']):<8}  {x['name']}" + (f"  | {terms(x)}" if args.all else ""))
    if len(found) > len(shown): print(f"{len(found) - len(shown)} more come from recordings that are not for commercial use, or whose terms are unknown: --all")


def add(args):
    v = load(args.file); line = the_line(v, args.line); source = Path(args.recording); require(source.is_file(), f"No file: {source}")
    facts, made = {"kind": "recorded"}, source.with_suffix(".json")   # `change --out` leaves its facts beside the sound.
    if made.is_file():
        m = json.loads(made.read_text(encoding="utf-8"))
        if m.get("kind") == "changed" and m.get("sha256") == digest(source):
            require(m["voice_id"] == voice_of(v["cast"][line["who"]]), f"{source.name} is in the voice of {m['who']}, and {line['id']} belongs to {line['who']}")
            facts = {k: m[k] for k in ("kind", "voice_id", "voice", "model", "change")}
    f = keep(v, line, ".wav", lambda p: cut(source, p, args.start, args.end), words=None, source={"file": str(source.resolve()), "sha256": digest(source), "start": args.start or 0}, **facts)
    print(f"saved    {f}")


def pauses(args):
    a = samples(args.recording); print("phrase   start      end  seconds")
    for i, (s, e) in enumerate(phrases(a, args.gap, args.quiet), 1): print(f"{i:>6} {s / RATE:>7.2f}  {e / RATE:>7.2f}  {(e - s) / RATE:>7.2f}")


def clock(t):
    ms = round(t * 1000); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def cues(line, total):
    """Subtitle pieces of one line. It is divided only where word times are known."""
    known, text = line["words"], line["text"].split()
    if len(line["text"]) <= 80 or not known or [w["text"] for w in known] != text: return [[line["start_s"], line["end_s"], line["text"]]]
    out = []
    for w in known:
        now = out[-1] if out else None
        full = now and (len(now[2]) + 1 + len(w["text"]) > 80 or len(now[2]) >= 40 and now[2][-1] in ".!?,;:।॥…—")
        if not now or full: out.append([w["start"], w["end"], w["text"]])
        else: now[1] = w["end"]; now[2] += " " + w["text"]
    return out


def build(args):
    v = load(args.file); fps = Fraction(*v["fps"]); at = round(v["lead"] * RATE); track, lines, notes, level = array.array("h", bytes(2 * at)), [], [], []
    missing = [x["id"] for x in v["lines"] if not choose(v, x)]
    require(not missing, f"No take that fits the text: {', '.join(missing)}")
    for i, x in enumerate(v["lines"]):
        t = choose(v, x); a = samples(t["_file"]); heard = loud(a); require(heard, f"{x['id']}: {t['file']} is silent")
        s, e = max(0, heard[0][0] - RATE // 20), min(len(a), heard[-1][1] + RATE * 12 // 100)   # Keep a breath on both sides.
        a = a[s:e]; start = len(track); track.extend(a); end = len(track); near = lambda w: min(max(start + w * RATE - s, start), end) / RATE
        lines.append({"id": x["id"], "scene": x["scene"], "who": x["who"], "text": x["text"], "start_s": round(start / RATE, 3), "end_s": round(end / RATE, 3),
                      "start_frame": round(Fraction(start, RATE) * fps), "end_frame": round(Fraction(end, RATE) * fps), "take": t["file"], "take_sha256": t["sha256"],
                      "words": [{"text": w["text"], "start": round(near(w["start"]), 3), "end": round(near(w["end"]), 3)} for w in t["words"]] if t.get("words") else None})
        level.append(20 * math.log10(max(1, math.sqrt(sum(n * n for n in a[::8]) / len(a[::8]))) / 32768))
        if max(max(a), -min(a)) >= 32700: notes.append(f"{x['id']}: the take reaches full level and may be distorted")
        if i + 1 < len(v["lines"]): track.extend(array.array("h", bytes(2 * round(x.get("after", v["gap"]) * RATE))))
    middle = sorted(level)[len(level) // 2]
    notes += [f"{x['id']}: {n - middle:+.0f} dB against the other lines" for x, n in zip(lines, level) if abs(n - middle) > 4]
    frames = math.ceil((Fraction(len(track), RATE) + Fraction(str(v["tail"]))) * fps); size = round(Fraction(frames) / fps * RATE)
    track.extend(array.array("h", bytes(2 * (size - len(track)))))
    first = [i for i, x in enumerate(lines) if not i or x["scene"] != lines[i - 1]["scene"]]   # A scene changes in the middle of the pause.
    edge = [0] + [round(Fraction(str(lines[i - 1]["end_s"] + lines[i]["start_s"])) / 2 * fps) for i in first[1:]] + [frames]
    scenes = [{"id": lines[i]["scene"], "start_frame": a, "end_frame": b, "frames": b - a, "seconds": round(float((b - a) / fps), 3)} for i, a, b in zip(first, edge, edge[1:])]
    if sys.byteorder == "big": track.byteswap()
    timing = {"version": 1, "film": v["film"], "fps": v["fps"], "frames": frames, "seconds": round(float(frames / fps), 3), "audio": "narration.wav",
              "audio_sha256": hashlib.sha256(track.tobytes()).hexdigest(), "scenes": scenes, "lines": lines}
    subs = [c for x in lines for c in cues(x, frames)]
    for i, c in enumerate(subs): c[1] = min(max(c[1], c[0] + 1), subs[i + 1][0] if i + 1 < len(subs) else timing["seconds"])
    notes += [f"subtitle at {c[0]:.1f} s has {len(c[2])} characters: divide the line" for c in subs if len(c[2]) > 84]
    notes += [f"subtitle at {c[0]:.1f} s stays for only {c[1] - c[0]:.2f} s" for c in subs if c[1] - c[0] < .8]
    srt = "\n".join(f"{i}\n{clock(s)} --> {clock(e)}\n" + "\n".join(textwrap.wrap(t, max(42, math.ceil(len(t) / 2) + 6))) + "\n" for i, (s, e, t) in enumerate(subs, 1))
    old = sorted((v["_folder"] / "build").glob("r[0-9]*"), key=lambda p: int(p.name[1:]))
    text = json.dumps(timing, ensure_ascii=False, indent=1) + "\n"
    if old and (old[-1] / "timing.json").is_file() and (old[-1] / "timing.json").read_text(encoding="utf-8") == text: folder = old[-1]; print("Nothing has changed.")
    else:
        folder = v["_folder"] / "build" / f"r{int(old[-1].name[1:]) + 1 if old else 1:03d}"; folder.mkdir(parents=True)
        with wave.open(str(folder / "narration.wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(track.tobytes())
        (folder / "narration.srt").write_text(srt, encoding="utf-8"); (folder / "timing.json").write_text(text, encoding="utf-8")
    print(f"{folder}\n{frames} frames, {timing['seconds']} s")
    for s in scenes: print(f"  {s['id']:<10} frames {s['start_frame']:>5} to {s['end_frame'] - 1:<5} {s['frames']:>5} frames  {s['seconds']:>7.2f} s")
    for n in notes: print("warning ", n)


def check(args):
    v = load(args.file); n = 0
    for x in v["lines"]:
        t = choose(v, x); n += bool(t); last = takes(v, x)
        state = f"{t['file']} ({t['kind']}, {t['seconds']} s)" if t else f"no take: {out_of_date(v, x, last[-1])} since {last[-1]['file']}" if last else "no take yet"
        print(f"  {x['id']:<8} {x['scene']:<8} {x['who']:<12} {state}")
    print(f"{n} of {len(v['lines'])} lines have a take. Text still to speak: {sum(len(x.get('say', x['text'])) for x in v['lines'] if not choose(v, x))} characters.")


def show_account(_):
    tier, left, again = account()
    print(f"Key from {find_key()[1]}. Plan {tier}, {left} credits left" + (f", renewed {datetime.fromtimestamp(again):%d %B %Y}" if again else ""))
    if tier == "free": print("The free plan has no commercial licence and may not use Voice Library voices through the API.")


def show_voices(args):
    q = " ".join(args.words)
    if args.library:
        found, _ = call("/v1/shared-voices", {"page_size": 20, **({"search": q} if q else {})})
    else: found, _ = call("/v2/voices", {"page_size": 100, **({"search": q} if q else {})})
    for x in found["voices"]: print(f"{x['voice_id']}  {x['name']}  | {x.get('category')}")
    if found.get("has_more"): print("There are more. Add words to narrow the search.")


def show_models(_):
    for name, m in models().items():
        does = "speaks" if m.get("can_do_text_to_speech") else "changes voices" if m.get("can_do_voice_conversion") else None
        if does: print(f"{name:<30} {does}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = p.add_subparsers(dest="do", required=True)

    def command(name, run, text, file=True, recording=False, credits=False):
        c = sub.add_parser(name, help=text, description=text); c.set_defaults(run=run)
        if file: c.add_argument("file", help="the film's audio/voice.json")
        if recording: c.add_argument("recording", help="a sound or video file"); c.add_argument("--from", dest="start", type=float, metavar="S"); c.add_argument("--to", dest="end", type=float, metavar="S")
        if credits: c.add_argument("--spend", type=int, metavar="N", help="ElevenLabs: the most credits the user agreed to; without it nothing is sent")
        return c

    c = command("applio", show_applio, "voices that run on this computer, lowest first", file=False); c.add_argument("words", nargs="*", help="a language code or part of a name: hi, ta, vctk"); c.add_argument("--low", type=float, default=0, metavar="HZ"); c.add_argument("--high", type=float, default=999, metavar="HZ")
    c.add_argument("--all", action="store_true", help="also voices that are not for commercial use"); c.add_argument("--download", action="store_true", help="fetch the base voice model, 87 MB")
    c = command("audition", audition, "hear one recording in several Applio voices", file=False, recording=True); c.add_argument("--voice", type=int, action="append", required=True, metavar="N"); c.add_argument("--pitch", type=int, metavar="SEMITONES", choices=range(APPLIO_PITCH[0], APPLIO_PITCH[1] + 1), help="instead of the one that fits the voice"); c.add_argument("--out", required=True, metavar="FOLDER")
    command("account", show_account, "ElevenLabs: plan and credits left", file=False)
    c = command("voices", show_voices, "ElevenLabs: voices of the account, or of the public library", file=False); c.add_argument("words", nargs="*"); c.add_argument("--library", action="store_true")
    command("models", show_models, "ElevenLabs: models that change voices or speak", file=False)
    command("check", check, "check the voice file and show which lines have a take")
    c = command("change", change, "turn a recording into a voice of the cast", recording=True, credits=True); c.add_argument("--line"); c.add_argument("--who"); c.add_argument("--out")
    c = command("add", add, "use a recording as it is", recording=True); c.add_argument("--line", required=True)
    c = sub.add_parser("pauses", help="where phrases start and end in a recording"); c.set_defaults(run=pauses); c.add_argument("recording"); c.add_argument("--gap", type=float, default=.35, help="shortest pause, seconds"); c.add_argument("--quiet", type=float, default=-40, help="dB below the loudest moment that counts as silence")
    c = command("speak", speak, "speak the lines that have no take", credits=True); c.add_argument("--line", action="append"); c.add_argument("--again", action="store_true", help="make another take")
    command("build", build, "join the takes and write the timing and subtitles")
    args = p.parse_args()
    try: args.run(args)
    except Fault as e: print(f"FAIL {e}", file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
