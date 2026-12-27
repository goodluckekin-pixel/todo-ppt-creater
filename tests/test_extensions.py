import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches


ROOT = Path(__file__).resolve().parents[1]


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)

    def script(self, name, *args, expect=0):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "scripts" / name), *map(str, args)],
            capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return result

    def test_todo_image_requires_approval_and_reuses_existing_png(self):
        fake_service = self.project / "service.py"
        fake_service.write_text(
            """from pathlib import Path
import sys
from PIL import Image
args = sys.argv[1:]
if args[0] == "models":
    print('models:\\n{"image":["gpt-image-2"]}')
else:
    assert args[0] == "get" and args[3] == "image"
    with Path(__file__).with_name("calls.txt").open("a") as log:
        log.write("get\\n")
    Image.new("RGB", (64, 36), "navy").save(args[args.index("--out") + 1])
""",
            encoding="utf-8",
        )
        prompt = self.project / "prompt.txt"
        prompt.write_text("A blue diagram", encoding="utf-8")
        args = ("--service", fake_service, "generate", self.project, "--model", "gpt-image-2",
                "--ratio", "16:9", "--prompt-file", prompt, "--out", "images/diagram.png")
        self.script("todo_image.py", *args, expect=1)
        calls = self.project / "calls.txt"
        self.assertFalse(calls.exists())
        self.script("todo_image.py", *args, "--approved")
        self.script("todo_image.py", *args)
        self.assertEqual(calls.read_text().splitlines(), ["get"])
        prompt.write_text("A different diagram", encoding="utf-8")
        self.script("todo_image.py", *args, "--approved", expect=1)
        self.assertEqual(calls.read_text().splitlines(), ["get"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe are required")
    def test_todo_narration_uses_slide_notes_and_reuses_completed_pages(self):
        fixture = self.project / "fixture.mp3"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
             "-t", "1", "-c:a", "libmp3lame", str(fixture)],
            check=True,
        )
        notes = self.project / "notes"
        slides = self.project / "svg_output"
        notes.mkdir()
        slides.mkdir()
        for stem in ("01_cover", "02_lesson"):
            (slides / f"{stem}.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        (notes / "01_cover.md").write_text("# Slide 1\n\nHello world.", encoding="utf-8")
        fake_service = self.project / "service.py"
        fake_service.write_text(
            """import json
from pathlib import Path
import shutil
import sys
args = sys.argv[1:]
assert args[:2] == ["get", "--project"] and args[3] == "tts"
assert args[args.index("--voice") + 1] == "todo-voice"
text = args[args.index("--text") + 1]
root = Path(__file__).parent
with (root / "tts-calls.txt").open("a", encoding="utf-8") as log:
    log.write(text + "\\n")
target = Path(args[args.index("--out") + 1])
shutil.copyfile(root / "fixture.mp3", target)
if text != "No timings.":
    words = [{"token": word, "start": i * 0.2, "end": (i + 1) * 0.2}
             for i, word in enumerate(text.split())]
    target.with_suffix(".words.json").write_text(json.dumps({"words": words}), encoding="utf-8")
""",
            encoding="utf-8",
        )
        args = ("--service", fake_service, "generate", self.project,
                "--model", "seed-tts-2.0", "--voice", "todo-voice")
        calls = self.project / "tts-calls.txt"
        self.script("todo_narration.py", *args, "--approved", expect=1)
        self.assertFalse(calls.exists())

        second = notes / "02_lesson.md"
        second.write_text("No timings.", encoding="utf-8")
        self.script("todo_narration.py", *args, "--approved", "--require-subtitles", expect=1)
        audio = self.project / "audio"
        self.assertFalse((audio / "manifest.json").exists())
        result = json.loads(self.script("todo_narration.py", *args).stdout)
        self.assertEqual((result["audio_pages"], result["subtitle_pages"]), (2, 1))
        self.assertIn("Hello world.", (audio / "01_cover.srt").read_text(encoding="utf-8"))
        self.assertFalse((audio / "02_lesson.srt").exists())

        second.write_text("Learn more.", encoding="utf-8")
        result = json.loads(self.script("todo_narration.py", *args, "--approved", "--require-subtitles").stdout)
        self.assertEqual(result["subtitle_pages"], 2)
        self.assertEqual(calls.read_text(encoding="utf-8").splitlines(),
                         ["Hello world.", "No timings.", "Learn more."])
        manifest = json.loads((audio / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["provider"], "todo-studio")
        self.assertEqual(manifest["subtitles"]["pages"], ["01_cover", "02_lesson"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg and FFprobe are required")
    def test_video_replaces_only_ready_slot_and_keeps_text_editable(self):
        deck = Presentation()
        deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        title = slide.shapes.add_textbox(Inches(1), Inches(0.5), Inches(8), Inches(0.6))
        title.text = "Water cycle"
        for key, left in (("ready", 1), ("later", 6)):
            shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(2), Inches(4), Inches(2.25))
            shape.name = f"todo-video-{key}"
        base = self.project / "base.pptx"
        deck.save(base)

        slots = [{"id": key, "slide": 1, "aspect_ratio": "16:9", "status": "pending"}
                 for key in ("ready", "later")]
        manifest = self.project / "video_slots.json"
        manifest.write_text(json.dumps({"version": 1, "slots": slots}), encoding="utf-8")
        brief = json.loads(self.script("video_slots.py", "brief", self.project, "ready").stdout)
        self.assertEqual(brief["provider"], "todo-video-editor")
        self.assertEqual(brief["deliverables"][0], "MP4 H.264 / AAC")
        self.assertIn("voiceover", brief["delegation"])
        clip = self.project / "test.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=160x90:rate=24",
             "-t", "0.25", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)],
            check=True,
        )
        out = self.project / "out.pptx"
        self.script("video_slots.py", "bind", self.project, "ready", clip)
        result = json.loads(self.script("video_slots.py", "embed", self.project, base, out).stdout)
        self.assertEqual(result["embedded"], ["todo-video-ready"])
        self.assertEqual(result["pending"], ["later"])
        slide = Presentation(out).slides[0]
        self.assertEqual(slide.shapes[0].text, "Water cycle")
        self.assertTrue(slide.shapes[1]._element.xpath(".//a:videoFile"))
        self.assertFalse(slide.shapes[2]._element.xpath(".//a:videoFile"))


if __name__ == "__main__":
    unittest.main()
