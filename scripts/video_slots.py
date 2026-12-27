"""Import local video assets and fill named PPT Master placeholders."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile


def atomic_json(path, payload, scratch):
    temp = scratch / "manifest.json"
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def slot_name(slot):
    return f"todo-video-{slot['id']}"


def ratio(value):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9]\d*:[1-9]\d*", value):
        raise ValueError("Use a positive aspect ratio such as 16:9.")
    return Fraction(*map(int, value.split(":")))


def aspect_matches(left, right):
    return math.isclose(left, right, rel_tol=0.015)


def project_file(root, value):
    if not isinstance(value, str) or Path(value).is_absolute():
        raise ValueError("Manifest asset paths must be project-relative.")
    path = (root / value).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Manifest assets must be files inside the project.")
    return path


def load_manifest(root):
    path = root / "video_slots.json"
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict) or payload.get("version") != 1 or not isinstance(payload.get("slots"), list):
        raise ValueError("video_slots.json requires version 1 and a slots list.")
    seen = set()
    for slot in payload["slots"]:
        if not isinstance(slot, dict):
            raise ValueError("Each video slot must be an object.")
        key = slot.get("id", "")
        if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", key) or key in seen:
            raise ValueError("Video slot IDs must be unique lowercase identifiers.")
        seen.add(key)
        if type(slot.get("slide")) is not int or slot["slide"] < 1:
            raise ValueError(f"{key}: slide must be a positive one-based index.")
        ratio(slot.get("aspect_ratio"))
        if slot.get("playback", "click") != "click":
            raise ValueError(f"{key}: this exporter supports click playback.")
        state = slot.get("status", "pending")
        ready = state == "ready" and slot.get("video_path") and slot.get("poster_path")
        pending = state == "pending" and not (slot.get("video_path") or slot.get("poster_path"))
        if not (ready or pending):
            raise ValueError(f"{key}: use pending with no assets, or ready with MP4 and poster.")
        if ready:
            for field in ("video_path", "poster_path"):
                project_file(root, slot[field])
    return path, payload


def run_media(command):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ValueError(f"{command[0]} failed: {detail}")
    return result.stdout


def validate_video(path, expected_ratio):
    if path.suffix.lower() != ".mp4":
        raise ValueError("A local MP4 file is required.")
    raw = run_media(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    data = json.loads(raw)
    streams = data.get("streams", [])
    pictures = [item for item in streams if item.get("codec_type") == "video"]
    audio = [item for item in streams if item.get("codec_type") == "audio"]
    if ("mp4" not in data.get("format", {}).get("format_name", "").split(",")
            or len(pictures) != 1 or pictures[0].get("codec_name") != "h264"
            or any(item.get("codec_name") != "aac" for item in audio)):
        raise ValueError("Use an MP4 with one H.264 video stream and optional AAC audio.")
    picture = pictures[0]
    size = Fraction(picture["width"], picture["height"])
    sar = picture.get("sample_aspect_ratio")
    if sar and sar not in ("N/A", "0:1"):
        size *= ratio(sar)
    rotation = next((entry["rotation"] for entry in picture.get("side_data_list", [])
                     if "rotation" in entry), 0)
    if int(rotation) % 180 == 90:
        size = 1 / size
    if not aspect_matches(size, expected_ratio):
        raise ValueError("The video aspect ratio does not match the slot.")


def bind(root, manifest, payload, args):
    from PIL import Image, ImageOps

    slot = next((item for item in payload["slots"] if item["id"] == args.slot), None)
    if slot is None:
        raise ValueError(f"Unknown slot: {args.slot}")
    if slot.get("status") == "ready" and not args.replace:
        raise ValueError("This slot already has media. Use --replace to change it.")
    video = args.video.resolve(strict=True)
    expected_ratio = ratio(slot["aspect_ratio"])
    validate_video(video, expected_ratio)
    assets = (root / "media" / slot_name(slot)).resolve()
    if not assets.is_relative_to(root):
        raise ValueError("The media directory must be inside the project.")
    assets.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".slot-", dir=assets) as tmp:
        scratch = Path(tmp)
        poster = args.poster
        if poster is None:
            poster = scratch / "frame.png"
            run_media(["ffmpeg", "-v", "error", "-nostdin", "-i", str(video),
                       "-vf", "scale=trunc(iw*sar/2)*2:ih,setsar=1",
                       "-frames:v", "1", "-threads", "1", str(poster)])
        normalized = scratch / "poster.png"
        with Image.open(poster) as image:
            display = ImageOps.exif_transpose(image)
            if not aspect_matches(Fraction(display.width, display.height), expected_ratio):
                raise ValueError("The poster aspect ratio does not match the slot.")
            display.convert("RGB").save(normalized)
        staged = scratch / "video.mp4"
        shutil.copyfile(video, staged)
        final = {}
        for role, source in (("video", staged), ("poster", normalized)):
            with source.open("rb") as stream:
                digest = sha256()
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            destination = assets / f"{digest.hexdigest()}{source.suffix}"
            os.replace(source, destination)
            final[f"{role}_path"] = destination.relative_to(root).as_posix()
        slot.update(status="ready", **final)
        atomic_json(manifest, payload, scratch)
    print(f"{slot['id']}: ready")


def embed(root, payload, args):
    from pptx import Presentation

    base = args.base.resolve(strict=True)
    out = args.out.resolve()
    if base == out or out.suffix.lower() != ".pptx" or not out.is_relative_to(root):
        raise ValueError("Use a separate output .pptx under the project directory.")
    if out.exists() and not args.replace:
        raise ValueError("The output already exists. Use --replace to publish over it.")
    deck = Presentation(base)
    slides = list(deck.slides)
    filled = []
    for slot in payload["slots"]:
        index = slot["slide"] - 1
        name = slot_name(slot)
        if index >= len(slides):
            raise ValueError(f"{name}: slide {slot['slide']} is missing.")
        slide = slides[index]
        matches = [shape for shape in slide.shapes if shape.name == name]
        if len(matches) != 1:
            raise ValueError(f"{name}: expected exactly one named top-level placeholder on slide {slot['slide']}.")
        placeholder = matches[0]
        box = (placeholder.left, placeholder.top, placeholder.width, placeholder.height)
        x, y, width, height = box
        if (min(x, y) < 0 or min(width, height) <= 0
                or x + width > deck.slide_width + 1 or y + height > deck.slide_height + 1
                or not aspect_matches(Fraction(width, height), ratio(slot["aspect_ratio"]))):
            raise ValueError(f"{name}: placeholder geometry is outside the slide or has the wrong aspect ratio.")
        if slot.get("status") != "ready":
            continue
        element = placeholder._element
        animated_targets = slide._element.xpath(".//p:spTgt/@spid")
        connector_targets = slide._element.xpath(".//a:stCxn/@id | .//a:endCxn/@id")
        if (element.xpath(".//a:videoFile") or placeholder.rotation
                or str(placeholder.shape_id) in animated_targets + connector_targets):
            raise ValueError(f"{name}: use a static, unrotated placeholder with no connectors.")
        video = project_file(root, slot["video_path"])
        poster = project_file(root, slot["poster_path"])
        if slide._element.xpath("./p:timing") and not slide._element.xpath(
                "./p:timing/p:tnLst/p:par/p:cTn/p:childTnLst"):
            raise ValueError(f"{name}: this slide's timing tree cannot safely accept a video.")
        movie = slide.shapes.add_movie(str(video), *box, poster_frame_image=str(poster), mime_type="video/mp4")
        movie.name = name
        element.addprevious(movie._element)
        element.getparent().remove(element)
        filled.append((index, name))
    if not filled:
        raise ValueError("No ready slots. Deliver the PPT Master export with its existing placeholders.")

    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".todo-ppt-", dir=out.parent) as tmp:
        staged = Path(tmp) / "deck.pptx"
        deck.save(staged)
        with ZipFile(staged) as package:
            bad_member = package.testzip()
            if bad_member:
                raise ValueError(f"Invalid PPTX package member: {bad_member}")
        reloaded = list(Presentation(staged).slides)
        for index, name in filled:
            slide = reloaded[index]
            movies = [shape for shape in slide.shapes if shape.name == name]
            links = movies[0]._element.xpath(".//a:videoFile/@r:link") if len(movies) == 1 else []
            targets = slide._element.xpath(".//p:video/p:cMediaNode/p:tgtEl/p:spTgt/@spid")
            if (len(links) != 1 or slide.part.related_part(links[0]).content_type != "video/mp4"
                    or str(movies[0].shape_id) not in targets):
                raise ValueError(f"{name}: the output has no embedded movie.")
        os.replace(staged, out)
    print(json.dumps({"output": str(out), "embedded": [name for _, name in filled],
                      "pending": [slot["id"] for slot in payload["slots"] if slot.get("status") != "ready"]},
                     ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("brief", "bind", "embed"):
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        if name != "embed":
            command.add_argument("slot")
        if name == "bind":
            command.add_argument("video", type=Path)
            command.add_argument("--poster", type=Path)
        if name == "embed":
            command.add_argument("base", type=Path)
            command.add_argument("out", type=Path)
        if name != "brief":
            command.add_argument("--replace", action="store_true")
    args = parser.parse_args()
    try:
        root = args.project.resolve(strict=True)
        manifest, payload = load_manifest(root)
        if args.command == "brief":
            slot = next((item for item in payload["slots"] if item["id"] == args.slot), None)
            if slot is None:
                raise ValueError(f"Unknown slot: {args.slot}")
            hidden = {"status", "video_path", "poster_path"}
            brief = {key: value for key, value in slot.items() if key not in hidden}
            print(json.dumps({**brief, "type": "video_slot", "provider": "todo-video-editor",
                              "delegation": "Produce the complete video, including any requested voiceover and captions.",
                              "review": "Preview the full clip and resolve picture, sound and sync issues before rendering the final MP4.",
                              "deliverables": ["MP4 H.264 / AAC", "PNG poster (optional)"]},
                             ensure_ascii=False, indent=2))
        elif args.command == "bind":
            bind(root, manifest, payload, args)
        else:
            embed(root, payload, args)
    except (OSError, ValueError, ImportError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
