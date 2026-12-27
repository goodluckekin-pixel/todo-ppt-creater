"""Find the matching Todo PPT runtime and run WorkBuddy's startup check."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


MARKET_ROOT = Path(__file__).resolve().parents[1]


def read_version(root):
    return json.loads((root / "version.json").read_text(encoding="utf-8"))["version"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, help="Path to the unpacked skill runtime directory")
    parser.add_argument("--cloud", action="store_true", help="Verify the existing Todo Studio login")
    args = parser.parse_args()
    default = Path.home() / ".todo-ppt/runtime/todo-ppt-creater"
    configured = args.runtime or os.environ.get("TODO_PPT_RUNTIME_ROOT") or default
    root = Path(configured).expanduser().resolve()
    try:
        version = read_version(MARKET_ROOT)
        if not (root / "core/ppt-master/SKILL.md").is_file():
            raise ValueError(f"Unpack the Todo PPT Creator {version} runtime and set TODO_PPT_RUNTIME_ROOT.")
        runtime_version = read_version(root)
        if runtime_version != version:
            raise ValueError(f"WorkBuddy version {version} needs the matching runtime. Found {runtime_version}.")
        executable = root / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
        if not executable.is_file():
            executable = Path(sys.executable)
        command = [str(executable), "-X", "utf8", str(root / "scripts/todo_preflight.py"), "--no-update"]
        if args.cloud:
            command.append("--cloud")
        status = subprocess.run(command, check=True, capture_output=True, encoding="utf-8")
        payload = json.loads(status.stdout)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps({"runtime": str(root), "skill_file": str(root / "SKILL.md"),
                      "python": str(executable), **payload}, ensure_ascii=False))


if __name__ == "__main__":
    main()
