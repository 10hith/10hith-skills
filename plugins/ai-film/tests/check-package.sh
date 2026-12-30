#!/bin/bash
# Static package checks: script syntax, no machine-specific paths, links stay inside the plugin.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 1
export PYTHONDONTWRITEBYTECODE=1
fail=0
check() { if "$@"; then echo "ok   $*"; else echo "FAIL $*"; fail=1; fi; }

for f in tests/*.sh skills/film-editor/scripts/edit.sh; do check /bin/bash -n "$f"; done
for f in skills/issue-muse-job/scripts/muse/*.sh; do check /bin/zsh -n "$f"; check test -x "$f"; done
check test -x skills/film-editor/scripts/edit.sh

paths=$(grep -rnIE '/Users/[a-z]|\.(agents|claude)/skills/(cinematic-director|film-|issue-muse)' skills)
if [ -z "$paths" ]; then echo "ok   no machine-specific paths"; else echo "FAIL machine-specific paths:"; echo "$paths"; fail=1; fi

if python3 - <<'P'
import ast, re, sys
from pathlib import Path
root, bad = Path.cwd(), []
for p in root.rglob("*.py"): ast.parse(p.read_text(), str(p))
for p in (root / "skills").rglob("*.md"):
    for link in re.findall(r"\]\(([^)#\s]+)", p.read_text()):
        if "://" in link: continue
        to = (p.parent / link).resolve()
        if not to.exists() or root not in to.parents: bad.append(f"{p.relative_to(root)}: {link}")
print("\n".join(bad)); sys.exit(bool(bad))
P
then echo "ok   Python parses and links stay inside the plugin"; else echo "FAIL Python or links"; fail=1; fi

[ "$fail" -eq 0 ] && echo "package checks passed"
exit "$fail"
