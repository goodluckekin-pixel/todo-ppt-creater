"""Synthesize PPT Master speaker notes through the shared Todo TTS service."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from todo_service import service, service_script


PPT_MASTER_SCRIPTS = Path(__file__).resolve().parents[1] / "core/ppt-master/scripts"
TICKS_PER_SECOND = 10_000_000


def request_key(text, voice, model):
    request = json.dumps([text, voice, model], ensure_ascii=False)
    return sha256(request.encode("utf-8")).hexdigest()


def ensure_mp3(source, destination):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_name:format=format_name,duration", "-of", "json", str(source)],
        capture_output=True, encoding="utf-8", check=True,
    )
    info = json.loads(probe.stdout)
    streams = info.get("streams", [])
    duration = float(info.get("format", {}).get("duration", 0))
    if len(streams) != 1 or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Todo returned no playable audio.")
    if streams[0].get("codec_name") == "mp3" and info["format"].get("format_name") == "mp3":
        shutil.copyfile(source, destination)
    else:
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-i", str(source), "-map", "0:a:0",
             "-c:a", "libmp3lame", str(destination)],
            check=True,
        )


def fetch_audio(script, project, cache, key, text, voice, model):
    audio = cache / f"{key}.mp3"
    words = cache / f"{key}.words.json"
    if audio.is_file() and audio.stat().st_size:
        return audio, words
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".todo-tts-", dir=cache) as scratch:
        temp = Path(scratch)
        download = temp / "download.mp3"
        service(script, "get", "--project", project, "tts", "--model", model,
                "--text", text, "--voice", voice, "--out", download)
        ensure_mp3(download, temp / "ready.mp3")
        metadata = download.with_suffix(".words.json")
        if metadata.is_file():
            os.replace(metadata, words)
        os.replace(temp / "ready.mp3", audio)
    return audio, words


def word_boundaries(path):
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    result = []
    last_start = -1
    for word in payload.get("words", []):
        token, start, end = word["token"], float(word["start"]), float(word["end"])
        if not isinstance(token, str) or not math.isfinite(start) or not math.isfinite(end):
            raise ValueError("Invalid Todo word timing.")
        start, end = round(start * TICKS_PER_SECOND), round(end * TICKS_PER_SECOND)
        if start < 0 or end <= start or start < last_start:
            raise ValueError("Todo word timings must be ordered and have positive duration.")
        result.append({"text": token, "offset": start, "duration": end - start})
        last_start = start
    return result


def generate(args):
    # Consume the vendored exporter's exact page roster and subtitle contract.
    sys.path.insert(0, str(PPT_MASTER_SCRIPTS))
    from notes_to_audio import _expected_note_roster, _prepare_audio_jobs
    from notes_to_audio import _publish_manifest, _remove_stale_audio_variants
    from tts_backends.backend_common import publish_audio_bytes, publish_audio_subtitle
    from tts_backends.backend_edge import format_word_timed_srt

    project = args.project.resolve(strict=True)
    output = (project / "audio").resolve()
    if not project.is_dir() or not output.is_relative_to(project):
        raise ValueError("Use a PPT Master project with its own audio directory.")
    roster = _expected_note_roster(project)
    if not roster:
        raise ValueError("No per-slide notes found. Complete the owning PPT Master notes step first.")
    jobs = _prepare_audio_jobs(roster, output, ".mp3")
    if (not args.voice.strip() or args.voice.startswith("--") or not args.model.strip()
            or args.model.startswith("--") or args.subtitle_max_chars < 1):
        raise ValueError("Select a valid Todo model and voice, with a positive subtitle length.")

    cache = (output / ".todo-cache").resolve()
    if not cache.is_relative_to(output):
        raise ValueError("The Todo narration cache must be inside the audio directory.")
    requests = [(job, request_key(job.text, args.voice, args.model)) for job in jobs]
    missing = [
        job for job, key in requests
        if not (cache / f"{key}.mp3").is_file() or not (cache / f"{key}.mp3").stat().st_size
    ]
    script = None
    if missing:
        if any(job.text.startswith("--") for job in missing):
            raise ValueError("The Todo CLI cannot read a note starting with '--'. Check the speaker notes.")
        if not args.approved:
            raise ValueError("New cloud narration requires approved pricing and budget before --approved.")
        if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
            raise ValueError("Install FFprobe and FFmpeg before requesting narration.")
        script = service_script(args.service)

    staged = []
    for job, key in requests:
        audio, words_path = fetch_audio(script, project, cache, key, job.text, args.voice, args.model)
        subtitle = None
        try:
            boundaries = word_boundaries(words_path)
            if not boundaries:
                raise ValueError("Todo returned no word timestamps.")
            subtitle = format_word_timed_srt(
                job.text, boundaries, args.subtitle_max_chars, provider_label="Todo TTS",
            )
        except (OSError, ValueError, RuntimeError, TypeError, KeyError) as exc:
            if args.require_subtitles:
                raise ValueError(f"{job.note_path.name}: {exc}") from exc
            print(f"{job.note_path.name}: audio only ({exc})", file=sys.stderr)
        staged.append((job.output_path, audio, subtitle))

    (output / "manifest.json").unlink(missing_ok=True)
    (output / "total.srt").unlink(missing_ok=True)
    subtitle_count = 0
    for destination, audio, subtitle in staged:
        subtitle_path = destination.with_suffix(".srt")
        if subtitle:
            publish_audio_subtitle(audio.read_bytes(), destination, subtitle, subtitle_path)
            subtitle_count += 1
        else:
            publish_audio_bytes(audio.read_bytes(), destination)
            subtitle_path.unlink(missing_ok=True)
        _remove_stale_audio_variants(destination)

    manifest = {
        "schema": "ppt-master.narration.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "provider": "todo-studio",
        "model": args.model,
        "voice_ref": f"sha256:{sha256(args.voice.encode('utf-8')).hexdigest()}",
        "audio_format": "mp3",
    }
    if subtitle_count:
        manifest["subtitles"] = {
            "format": "srt", "timing": "word", "max_visible_chars": args.subtitle_max_chars,
            "pages": [path.stem for path, _, subtitle in staged if subtitle],
        }
    _publish_manifest(output / "manifest.json", manifest)
    print(json.dumps({"audio_pages": len(staged), "subtitle_pages": subtitle_count,
                      "manifest": str(output / "manifest.json")}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", help="Path to the existing Todo service.py")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("voices", help="Query the authenticated Todo voice catalog")
    narration = commands.add_parser("generate")
    narration.add_argument("project", type=Path)
    narration.add_argument("--voice", required=True)
    narration.add_argument("--model", required=True)
    narration.add_argument("--approved", action="store_true")
    narration.add_argument("--require-subtitles", action="store_true")
    narration.add_argument("--subtitle-max-chars", type=int, default=20)
    args = parser.parse_args()
    try:
        if args.command == "voices":
            service(service_script(args.service), "get", "voice")
        else:
            generate(args)
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
