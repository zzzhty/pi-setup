#!/usr/bin/env python3
"""Apply only the Pi settings owned by this setup; preserve user models and never load credential stores."""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import stat
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def merge(current, desired, prefix=()):
    result = copy.deepcopy(current)
    changed = []
    for key, value in desired.items():
        path = (*prefix, key)
        if isinstance(value, dict) and isinstance(current.get(key), dict):
            result[key], fields = merge(current[key], value, path)
            changed.extend(fields)
        elif key not in current or current[key] != value:
            if key == "extensions":
                previous = current.get(key, [])
                if not isinstance(previous, list) or not all(isinstance(x, str) for x in previous):
                    raise ValueError("settings.extensions is not a string array")
                # Preserve user-installed extensions; disable only the built-in MCP entry.
                value = [x for x in previous if x not in ("builtin:mcp", "+builtin:mcp", "-builtin:mcp")] + value
                if current.get(key) == value:
                    continue
            result[key] = copy.deepcopy(value)
            changed.append(".".join(path))
    return result, changed


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def reject_constant(_value):
    raise ValueError("non-finite JSON number")


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def read_object(path):
    if path.is_symlink():
        raise ValueError(f"refusing symlink: {path.name}")
    if not path.exists():
        return {}
    if not path.is_file():
        raise ValueError(f"not a regular file: {path.name}")
    data = json.loads(path.read_text(encoding="utf-8"),
                      object_pairs_hook=unique_object, parse_constant=reject_constant,
                      parse_float=finite_float)
    if not isinstance(data, dict):
        raise ValueError(f"expected a JSON object: {path.name}")
    return data


def plan(agent_dir, workflow_dir=None):
    if agent_dir.is_symlink() or (agent_dir.exists() and not agent_dir.is_dir()):
        raise ValueError("agent directory must be a real directory")
    path = agent_dir / "settings.json"
    before = read_object(path)
    after, fields = merge(before, read_object(ROOT / "config" / "settings.json"))
    entries = [(path, before, after, fields)]
    path = agent_dir / "models.json"
    before = read_object(path)
    # The official schema requires a providers object. Never replace a user's
    # provider configuration, even when it has an invalid shape.
    if "providers" in before and not isinstance(before["providers"], dict):
        raise ValueError("models.json providers must be an object")
    after, fields = merge(before, read_object(ROOT / "config" / "models.json"))
    entries.append((path, before, after, fields))
    if workflow_dir is not None:
        if workflow_dir.is_symlink() or (workflow_dir.exists() and not workflow_dir.is_dir()):
            raise ValueError("workflow directory must be a real directory")
        path = workflow_dir / "settings.json"
        before = read_object(path)
        after, fields = merge(before, read_object(ROOT / "config" / "workflows" / "settings.json"))
        entries.append((path, before, after, fields))
    return entries


def write_object(path, before, after):
    if read_object(path) != before:
        raise ValueError(f"changed since planning: {path.name}")
    # Restrict new files; preserve stricter existing modes, never widen permissions.
    mode = (stat.S_IMODE(path.stat().st_mode) & 0o600) if path.exists() else 0o600
    fd, temp = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(after, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        os.chmod(temp, mode)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("plan", "apply", "check"))
    parser.add_argument("--agent-dir", type=Path, default=None)
    parser.add_argument("--workflows", action="store_true", help="apply optional Dynamic Workflows preferences; does not install the extension")
    args = parser.parse_args()
    try:
        custom_dir = args.agent_dir or os.environ.get("PI_CODING_AGENT_DIR")
        agent_dir = Path(custom_dir).expanduser() if custom_dir else Path.home() / ".pi" / "agent"
        workflow_dir = (agent_dir / "workflows" if custom_dir else Path.home() / ".pi" / "workflows") if args.workflows else None
        entries = plan(agent_dir, workflow_dir)
        for path, _, _, fields in entries:
            label = path.name
            if workflow_dir is not None and path.parent == workflow_dir:
                label = "workflows/settings.json" if args.operation == "apply" else str(path.absolute())
            print(f"{label}: {', '.join(fields) if fields else 'unchanged'}")
        if args.operation == "check":
            return int(any(fields for _, _, _, fields in entries))
        if args.operation == "apply":
            for path, before, after, fields in entries:
                if fields:
                    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    write_object(path, before, after)
        return 0
    except (OSError, ValueError, TypeError, AttributeError) as error:
        # JSONDecodeError can include line/column but never file contents.
        print(f"setup stopped: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
