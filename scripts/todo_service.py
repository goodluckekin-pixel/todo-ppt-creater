"""Locate and call the existing Todo Studio service CLI."""

import os
from pathlib import Path
import subprocess
import sys


def service_script(explicit):
    root = Path(__file__).resolve().parents[1]
    home = Path.home()
    configured = explicit or os.environ.get("TODO_SERVICE_SCRIPT")
    candidates = [Path(configured).expanduser()] if configured else [
        root.parent / "todo-video-editor/skills/todo-video-editor/scripts/service.py",
        home / ".agents/skills/todo-video-editor/scripts/service.py",
        home / ".codex/skills/todo-video-editor/scripts/service.py",
        home / ".workbuddy/skills/todo-video-editor/scripts/service.py",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise ValueError("Todo service.py unavailable. Set TODO_SERVICE_SCRIPT or pass --service.")


def service(script, *arguments, capture=False):
    result = subprocess.run(
        [sys.executable, "-X", "utf8", str(script), *map(str, arguments)],
        capture_output=capture, encoding="utf-8" if capture else None, check=False,
    )
    if result.returncode:
        if capture:
            print(result.stdout, end="", file=sys.stderr)
            print(result.stderr, end="", file=sys.stderr)
        raise ValueError(f"Todo service command {arguments[0]} failed. Keep the original request for recovery.")
    return result.stdout
