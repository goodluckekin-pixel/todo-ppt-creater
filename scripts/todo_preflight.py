"""Check Todo PPT Creator releases, login, and local runtime before creating a deck."""

import argparse
from hashlib import sha256
import importlib.metadata
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import re
import shutil
import subprocess
import sys
from threading import Thread
import time
from urllib.parse import urlsplit
from urllib.request import urlopen

from todo_service import service_script


ROOT = Path(__file__).resolve().parents[1]
CHECK_INTERVAL = 24 * 60 * 60
MANIFEST_LIMIT = 64 * 1024
MIN_PYTHON = (3, 10)
REQUIREMENTS = ROOT / "core/ppt-master/requirements.txt"
EDITPPT_CLI = ROOT / "extensions/image-to-editable-ppt/cli"

AUTH_PROBE = """
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
import sys


def probe(path, verify):
    sys.path.insert(0, str(Path(path).parent))
    with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
        adapter = runpy.run_path(path, run_name="todo_preflight_adapter")
        settings = adapter["settings_snapshot"]()
        if not settings["platform_plain"]:
            if settings["signin_plain"]:
                return "refresh_needed"
            if settings["platform_sealed"] or settings["signin_sealed"]:
                return "desktop_only"
            return "not_signed_in"
        if not verify:
            return "refresh_needed" if settings["platform_expired"] else "credentials_present"
        valid, rejected, _ = adapter["check_platform_key"](timeout=5)
        if valid:
            return "verified"
        if rejected:
            return "refresh_needed" if settings["signin_plain"] else "authorization_rejected"
        return "unverified"


print(json.dumps({"status": probe(sys.argv[1], sys.argv[2] == "cloud")}))
"""

ENV_PROBE = """
import importlib.metadata, json, sys
dists = {}
for dist in importlib.metadata.distributions():
    name = dist.metadata.get("Name")
    if name:
        dists[name] = dist.version
print(json.dumps({"version": ".".join(str(part) for part in sys.version_info[:3]),
                  "distributions": dists}))
"""


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,9}){2}", value):
        raise ValueError("Version must use major.minor.patch.")
    return tuple(int(part) for part in value.split("."))


def manifest_location(value):
    if "://" not in value:
        return str(Path(value).expanduser().resolve())
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a local file or an HTTPS release manifest without credentials.")
    return value


def read_remote_version(source):
    opener = (lambda: urlopen(source, timeout=4)) if source.startswith("https://") else (
        lambda: Path(source).open("rb")
    )
    with opener() as stream:
        data = stream.read(MANIFEST_LIMIT + 1)
    if len(data) > MANIFEST_LIMIT:
        raise ValueError("The release manifest is too large.")
    version = json.loads(data)["version"]
    version_tuple(version)
    return version


def check_remote_version(source):
    if not source.startswith("https://"):
        return read_remote_version(source)
    result = Queue(maxsize=1)

    def worker():
        try:
            result.put(read_remote_version(source))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            result.put(exc)

    Thread(target=worker, daemon=True).start()
    try:
        value = result.get(timeout=5)
    except Empty:
        raise TimeoutError("Release check timed out.") from None
    if isinstance(value, Exception):
        raise value
    return value


def try_lock(stream):
    if os.name == "nt":
        import msvcrt

        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
    else:
        import fcntl

        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
    return True


def write_state(path, state):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def read_state(path, source):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("source") == source:
            return data
    except (OSError, ValueError):
        pass
    return {"source": source}


def update_status(local, source, cache):
    result = {"local_version": local}
    if not source:
        return {**result, "status": "no_source"}
    try:
        source = manifest_location(source)
    except ValueError:
        return {**result, "status": "invalid_source"}
    source_id = sha256(source.encode("utf-8")).hexdigest()
    try:
        cache.mkdir(parents=True, exist_ok=True)
        path = cache / "update.json"
        with (cache / "update.lock").open("a+b") as lock:
            if not try_lock(lock):
                return {**result, "status": "busy"}
            state = read_state(path, source_id)
            now = time.time()
            last = state.get("last_attempt")
            cached = type(last) in (int, float) and math.isfinite(last) and 0 <= now - last < CHECK_INTERVAL
            if not cached:
                state = {"source": source_id, "last_attempt": now, "remote_version": None}
                write_state(path, state)
                try:
                    state["remote_version"] = check_remote_version(source)
                except (OSError, ValueError, KeyError, TypeError):
                    return {**result, "status": "unavailable", "cached": False}
                write_state(path, state)
            remote = state.get("remote_version")
            if remote is None:
                return {**result, "status": "unavailable", "cached": cached}
            comparison = version_tuple(remote) > version_tuple(local)
            return {**result, "status": "available" if comparison else "up_to_date",
                    "remote_version": remote, "cached": cached}
    except (OSError, ValueError):
        return {**result, "status": "check_unavailable"}


def login_status(explicit, mode):
    try:
        adapter = service_script(explicit)
    except ValueError:
        return {"status": "adapter_missing"}
    try:
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "-c", AUTH_PROBE, str(adapter), mode],
            capture_output=True, encoding="utf-8", check=True, timeout=8,
        )
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        return {"status": "unverified"}
    except (OSError, subprocess.CalledProcessError, ValueError):
        return {"status": "adapter_unavailable"}


def marker_matches(marker):
    if not marker:
        return True
    text = marker.replace('"', "").replace("'", "")
    match = re.fullmatch(r"python_version\s*(>=|<=|>|<|==|!=)\s*([0-9.]+)", text)
    if not match:
        return True
    operator, value = match.groups()
    current = sys.version_info[:2]
    parts = tuple(int(part) for part in value.split("."))[:2]
    target = (parts + (0,))[:2]
    return {
        ">=": current >= target,
        "<=": current <= target,
        ">": current > target,
        "<": current < target,
        "==": current == target,
        "!=": current != target,
    }[operator]


def version_key(value):
    parts = [int(part) for part in re.findall(r"\d+", value)]
    return tuple(parts[:4]) or (0,)


def requirement_entries():
    if not REQUIREMENTS.is_file():
        return []
    entries = []
    for raw in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        marker = ""
        if ";" in line:
            line, marker = line.split(";", 1)
            line, marker = line.strip(), marker.strip()
        if not marker_matches(marker):
            continue
        match = re.match(r"^([A-Za-z0-9._-]+)\s*(?:>=\s*([0-9][0-9.]*))?\s*$", line)
        if match:
            entries.append((match.group(1), match.group(2)))
    return entries


def normalize_name(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_interpreter():
    for relative in (".venv/Scripts/python.exe", ".venv/bin/python"):
        path = ROOT / relative
        if path.is_file():
            return str(path)
    return sys.executable


def runtime_probe(python):
    if Path(python).resolve() == Path(sys.executable).resolve():
        dists = {}
        for dist in importlib.metadata.distributions():
            name = dist.metadata.get("Name")
            if name:
                dists[normalize_name(name)] = dist.version
        return {"version": ".".join(str(part) for part in sys.version_info[:3]),
                "distributions": dists}
    try:
        result = subprocess.run([python, "-X", "utf8", "-c", ENV_PROBE],
                                capture_output=True, encoding="utf-8", timeout=15)
        if result.returncode == 0:
            data = json.loads(result.stdout)
            return {"version": data["version"],
                    "distributions": {normalize_name(k): v for k, v in data["distributions"].items()}}
    except (OSError, ValueError, subprocess.TimeoutExpired, KeyError, TypeError):
        pass
    return {"version": None, "distributions": {}}


def dependency_status(distributions):
    missing = []
    entries = requirement_entries()
    for name, minimum in entries:
        installed = distributions.get(normalize_name(name))
        if installed is None or (minimum and version_key(installed) < version_key(minimum)):
            missing.append({
                "package": name,
                "required": f">={minimum}" if minimum else "",
                "installed": installed,
            })
    return {
        "status": "ready" if not missing else "missing",
        "requirements_file": "core/ppt-master/requirements.txt",
        "checked": len(entries),
        "missing": missing,
    }


def probe_command(command, timeout=8):
    try:
        result = subprocess.run(command, capture_output=True, timeout=timeout)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def editppt_status():
    candidates = []
    found = shutil.which("editppt")
    if found:
        candidates.append(found)
    for relative in (".venv/Scripts/editppt.exe", ".venv/bin/editppt"):
        path = ROOT / relative
        if path.is_file():
            candidates.append(str(path))
    for path in candidates:
        if probe_command([path, "--help"]):
            return {"status": "ready", "path": path}
    if probe_command([sys.executable, "-m", "editppt", "--help"]):
        return {"status": "ready", "path": f"{sys.executable} -m editppt"}
    return {"status": "missing" if not candidates else "unavailable",
            "path": candidates[0] if candidates else None}


def media_status():
    return {
        "ffmpeg": "ready" if shutil.which("ffmpeg") else "missing",
        "ffprobe": "ready" if shutil.which("ffprobe") else "missing",
        "required": False,
        "note": "Only needed for narration synthesis, video-slot binding, and preview; not required for static decks.",
    }


def environment_status():
    python = runtime_interpreter()
    probe = runtime_probe(python)
    version = probe["version"]
    python_ok = bool(version and version_key(version) >= MIN_PYTHON)
    dependencies = dependency_status(probe["distributions"])
    editppt = editppt_status()
    media = media_status()
    issues = []
    commands = []
    if not python_ok:
        issues.append("Python 3.10+ runtime is required.")
    else:
        executable = f'"{python}"' if " " in python else python
        if dependencies["missing"]:
            issues.append(f'{len(dependencies["missing"])} Python dependencies are missing or outdated.')
            commands.append(f"{executable} -m pip install -r core/ppt-master/requirements.txt")
        if editppt["status"] != "ready":
            issues.append("EditPPT CLI is not available.")
            commands.append(f"{executable} -m pip install {EDITPPT_CLI.as_posix()}")
    return {
        "status": "ready" if not issues else "action_required",
        "python": {
            "interpreter": python,
            "version": version,
            "required": ">=3.10",
            "status": "ready" if python_ok else "missing",
        },
        "dependencies": dependencies,
        "editppt": editppt,
        "media": media,
        "issues": issues,
        "install_commands": commands,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud", action="store_true", help="Verify the cached Studio key with Todo")
    parser.add_argument("--no-update", action="store_true", help="Skip release checks in a managed distribution")
    parser.add_argument("--service", help="Path to the shared Todo service.py")
    parser.add_argument("--release-manifest", help="PPT Creator release JSON path or HTTPS URL")
    args = parser.parse_args()
    metadata = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
    local = metadata["version"]
    version_tuple(local)
    source = args.release_manifest or os.environ.get("TODO_PPT_RELEASE_MANIFEST") or metadata.get("release_manifest")
    cache = Path(os.environ.get("TODO_PPT_RUNTIME", str(ROOT / ".todo-ppt"))).expanduser()
    print(json.dumps({
        "update": {"local_version": local, "status": "managed"}
        if args.no_update else update_status(local, source, cache),
        "login": login_status(args.service, "cloud" if args.cloud else "local"),
        "environment": environment_status(),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
