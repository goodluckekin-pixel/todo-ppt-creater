"""Request a GPT Image PNG through the shared Todo service CLI."""

import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from todo_service import service, service_script


def generate(args, script):
    from PIL import Image

    project = args.project.resolve(strict=True)
    images = (project / "images").resolve()
    out = (project / args.out).resolve()
    if not project.is_dir() or not images.is_relative_to(project):
        raise ValueError("Use a local PPT Master project with its own images directory.")
    if not out.is_relative_to(images) or out.suffix.lower() != ".png":
        raise ValueError("--out must refer to a PNG under the project's images directory.")
    prompt = args.prompt_file.read_text(encoding="utf-8-sig").strip()
    if not prompt or prompt.startswith("--"):
        raise ValueError("Provide a nonempty prompt that does not start with '--'.")
    if not re.search(r"gpt[-_. ]?image", args.model, re.IGNORECASE):
        raise ValueError("Select a GPT Image model from the Todo models command.")
    request = {"provider": "todo-studio", "model": args.model, "ratio": args.ratio, "prompt": prompt}
    receipt = out.with_suffix(".todo.json")
    if receipt.exists() and json.loads(receipt.read_text(encoding="utf-8")) != request:
        raise ValueError("This output is reserved for another request. Choose a new output path.")
    if out.exists():
        if not receipt.is_file():
            raise ValueError("The output already exists without a matching Todo request.")
        with Image.open(out) as image:
            if image.format != "PNG":
                raise ValueError("The existing output is not a PNG.")
            image.verify()
        print(out)
        return
    if not args.approved:
        raise ValueError("Cloud generation requires approved pricing and budget before --approved.")

    output = service(script, "models", capture=True)
    marker = re.search(r"^models:[ \t]*$", output, re.MULTILINE)
    if marker is None:
        raise ValueError("Todo returned no model directory.")
    models, _ = json.JSONDecoder().raw_decode(output[marker.end():].lstrip())
    if args.model not in models.get("image", []):
        raise ValueError("This GPT Image model is unavailable for the Todo image operation.")

    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        with receipt.open("x", encoding="utf-8") as stream:
            json.dump(request, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    except FileExistsError:
        if json.loads(receipt.read_text(encoding="utf-8")) != request:
            raise ValueError("This output was reserved by a different request.")
    with tempfile.TemporaryDirectory(prefix="todo-image-", dir=out.parent) as scratch:
        temp = Path(scratch)
        download = temp / "download.png"
        service(script, "get", "--project", project, "image", "--model", args.model,
                "--ratio", args.ratio, "--prompt", prompt, "--out", download)
        with Image.open(download) as image:
            has_alpha = "A" in image.getbands() or "transparency" in image.info
            image.convert("RGBA" if has_alpha else "RGB").save(temp / "output.png")
        os.replace(temp / "output.png", out)
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", help="Path to the existing Todo service.py")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("models")
    commands.add_parser("login").add_argument("--no-browser", action="store_true")
    image = commands.add_parser("generate")
    image.add_argument("project", type=Path)
    image.add_argument("--model", required=True)
    image.add_argument("--ratio", required=True, choices=["1:1", "16:9", "9:16", "4:3", "3:4", "3:2", "2:3"])
    image.add_argument("--prompt-file", type=Path, required=True)
    image.add_argument("--out", required=True)
    image.add_argument("--approved", action="store_true")
    args = parser.parse_args()
    try:
        script = service_script(args.service)
        if args.command == "generate":
            generate(args, script)
        elif args.command == "login":
            service(script, "login", *(["--no-browser"] if args.no_browser else []))
        else:
            service(script, "models")
    except (ValueError, OSError, ImportError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
