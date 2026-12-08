#!/usr/bin/env python3
"""Run one Pi RPC process in a pane; exchange JSONL through a private run directory."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid


def send(root, command):
    if not isinstance(command, dict) or not isinstance(command.get("type"), str):
        raise ValueError("expected a JSON command object with a type")
    command.setdefault("id", uuid.uuid4().hex)
    if (root / "exit").exists() or not (root / "ready").exists():
        raise RuntimeError("worker is not ready or has exited")
    # Publish one complete command atomically; only the worker consumes inbox.
    name = f"{time.time_ns():020d}-{uuid.uuid4().hex}"
    temp = root / "inbox" / (name + ".tmp")
    temp.write_text(json.dumps(command, ensure_ascii=True) + "\n", encoding="utf-8")
    temp.rename(temp.with_suffix(".json"))
    print(command["id"])


def run(root, args):
    os.umask(0o077)
    root.mkdir(mode=0o700, parents=False, exist_ok=False)
    (root / "inbox").mkdir()
    rc = 1
    child = None
    try:
        with (root / "events.jsonl").open("wb", buffering=0) as events, (root / "stderr.log").open("wb", buffering=0) as errors:
            child = subprocess.Popen(["pi", "--mode", "rpc", *args], stdin=subprocess.PIPE, stdout=events, stderr=errors)
            (root / "ready").touch()
            print(f"Pi RPC worker: {root}", flush=True)
            print("Events are recorded in events.jsonl; commands go through send.", flush=True)
            while child.poll() is None:
                for path in sorted((root / "inbox").glob("*.json")):
                    child.stdin.write(path.read_bytes())
                    child.stdin.flush()
                    path.unlink()
                if (root / "shutdown").exists():
                    child.stdin.close()
                    break
                time.sleep(0.15)
            rc = child.wait()
    except KeyboardInterrupt:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                rc = child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                rc = child.wait()
        else:
            rc = 130
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        (root / "exit.tmp").write_text(str(rc) + "\n")
        (root / "exit.tmp").rename(root / "exit")
    return rc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["run", "send"])
    p.add_argument("directory", type=Path)
    p.add_argument("args", nargs=argparse.REMAINDER)
    a = p.parse_args()
    root = a.directory.resolve()
    if a.action == "run":
        return run(root, a.args[1:] if a.args[:1] == ["--"] else a.args)
    os.umask(0o077)
    send(root, json.loads(a.args[0] if a.args else sys.stdin.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
