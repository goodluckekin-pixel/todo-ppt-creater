"""Check Todo PPT Creator releases and shared login before creating a deck."""

import argparse
from hashlib import sha256
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import re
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
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
