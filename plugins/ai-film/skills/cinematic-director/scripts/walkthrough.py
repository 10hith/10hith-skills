#!/usr/bin/env python3
"""Run every example of references/library-commands.md in an empty temporary folder and compare the output. Needs no network, compiler or video model."""
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

from records import SKILL


def run(show=True):
    faults = []
    text = (SKILL / "references" / "library-commands.md").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        env = {k: v for k, v in os.environ.items() if k != "CINEMATIC_LIBRARY"} | {"SKILL": str(SKILL), "PYTHONDONTWRITEBYTECODE": "1"}
        for title, block in re.findall(r"^## (.*?)\n.*?```console\n(.*?)```", text, re.M | re.S):
            if show: print(f"\n## {title}")
            for step in re.split(r"^\$ ", block, flags=re.M)[1:]:
                command, *want = step.strip().splitlines()
                r = sp.run(["bash", "-c", f'cine() {{ "{sys.executable}" "$SKILL/scripts/cine.py" "$@"; }}\n{command}'], capture_output=True, text=True, cwd=tmp, env=env)
                out = r.stdout + r.stderr
                if show: print(f"$ {command}\n{out.rstrip()}")
                faults += [f"{command}: {x!r} is not in the output:\n{out}" for x in want if x.strip() not in out]
                if r.returncode: faults.append(f"{command}: ended with {r.returncode}:\n{out}")
    return faults


if __name__ == "__main__":
    bad = run()
    print("\n" + ("\n".join(bad) if bad else "All examples gave the documented output."))
    sys.exit(bool(bad))
