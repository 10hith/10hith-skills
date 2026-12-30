"""Reading, writing and checking the shape of the skill's JSON files."""
import json
import os
from pathlib import Path
import re
import sys

SKILL = Path(__file__).resolve().parents[1]


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, where, text): self.errors.append(f"{where}: {text}")
    def warn(self, where, text): self.warnings.append(f"{where}: {text}")

    def show(self, name):
        for e in self.errors: print("ERROR  ", e)
        for w in self.warnings: print("warning", w)
        print(f"{name}: {'FAILED' if self.errors else 'ok'}, {len(self.errors)} errors, {len(self.warnings)} warnings")
        return not self.errors


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except json.JSONDecodeError as e:
        sys.exit(f"{path}: not valid JSON, line {e.lineno}: {e.msg}")
    except OSError as e:
        sys.exit(f"{path}: {e.strerror}")


def as_text(data): return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def save(path, data):
    """Replace a file in one step, so that a crash leaves the old one."""
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(path.name + ".new"); new.write_text(as_text(data)); os.replace(new, path)


# ---------- schemas: the small part of JSON Schema that the files in schemas/ use

_schemas = {}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}


def schema(name):
    if name not in _schemas: _schemas[name] = load(SKILL / "schemas" / name)
    return _schemas[name]


def norm(x): return re.sub(r"\W+", " ", x.lower()).strip()


def is_type(v, t):
    if isinstance(t, list): return any(is_type(v, x) for x in t)
    if t == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if t == "number": return isinstance(v, (int, float)) and not isinstance(v, bool)
    return isinstance(v, TYPES[t])


def conform(v, rule, file, where, r):
    if "$ref" in rule:
        name, _, path = rule["$ref"].partition("#")
        file = name or file
        rule = schema(file)
        for part in path.strip("/").split("/"): rule = rule[part]
        return conform(v, rule, file, where, r)
    if "const" in rule and v != rule["const"]: return r.error(where, f"must be {rule['const']!r}, found {v!r}")
    if "enum" in rule and v not in rule["enum"]: return r.error(where, f"{v!r} is not one of {', '.join(map(str, rule['enum']))}")
    if "type" in rule and not is_type(v, rule["type"]):
        want = rule["type"] if isinstance(rule["type"], str) else " or ".join(rule["type"])
        return r.error(where, f"must be {want}, found {type(v).__name__}")
    if isinstance(v, dict):
        props = rule.get("properties", {})
        for k in rule.get("required", []):
            if k not in v: r.error(where, f"missing field {k!r}")
        for k, x in v.items():
            if k in props: conform(x, props[k], file, f"{where}.{k}", r)
            elif rule.get("additionalProperties") is False: r.error(where, f"unknown field {k!r}")
            elif isinstance(rule.get("additionalProperties"), dict): conform(x, rule["additionalProperties"], file, f"{where}.{k}", r)
            elif rule.get("x-unknown") == "warn": r.warn(where, f"unknown field {k!r} is kept but not used")
    elif isinstance(v, list):
        if len(v) < rule.get("minItems", 0): r.error(where, f"needs at least {rule['minItems']} entries")
        if len(v) > rule.get("maxItems", len(v)): r.error(where, f"allows at most {rule['maxItems']} entries")
        for i, x in enumerate(v):
            label = x["id"] if isinstance(x, dict) and isinstance(x.get("id"), str) else i
            if "items" in rule: conform(x, rule["items"], file, f"{where}[{label}]", r)
    elif isinstance(v, str):
        if len(v.strip()) < rule.get("minLength", 0): r.error(where, "must not be empty")
        if "pattern" in rule and not re.search(rule["pattern"], v): r.error(where, f"{v!r} does not match {rule['pattern']}")
    elif is_type(v, "number"):
        if v < rule.get("minimum", v): r.error(where, f"{v} is below {rule['minimum']}")
        if v > rule.get("maximum", v): r.error(where, f"{v} is above {rule['maximum']}")


def shape_ok(data, name, r):
    before = len(r.errors)
    conform(data, schema(name), name, name.split(".")[0], r)
    return len(r.errors) == before


def doubles(items, where, r):
    seen = set()
    for x in items:
        if x["id"] in seen: r.error(f"{where}[{x['id']}].id", "duplicate id")
        seen.add(x["id"])
    return seen
