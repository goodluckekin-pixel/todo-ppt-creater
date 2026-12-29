"""Regression tests for the zero-FFmpeg HTML preview generator."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import html_preview  # noqa: E402


class HtmlPreviewTests(unittest.TestCase):
    def test_mp3_duration_mpeg2_cbr(self):
        # MPEG-2 Layer III, 48 kbps, 24000 Hz (edge-tts output profile)
        frame = bytes([0xFF, 0xF3, 0x64, 0xC4]) + b"\x00" * 4796
        duration, rate = html_preview.mp3_duration(frame)
        self.assertEqual(rate, 24000)
        self.assertAlmostEqual(duration, 0.8, places=2)

    def test_parse_srt(self):
        text = ("1\n00:00:00,100 --> 00:00:02,675\n你好\n\n"
                "2\n00:00:02,675 --> 00:00:04,000\n世界\n")
        cues = html_preview.parse_srt(text)
        self.assertEqual(len(cues), 2)
        self.assertAlmostEqual(cues[0]["start"], 0.1)
        self.assertAlmostEqual(cues[1]["end"], 4.0)
        self.assertEqual(cues[1]["text"], "世界")

    def test_absolute_anims_accumulate_after_previous(self):
        config = {"slides": {"s1": {"groups": {
            "a": {"effect": "entrance_fade", "order": 1, "delay": 0.5, "duration": 0.4},
            "b": {"effect": "entrance_zoom", "order": 2, "delay": 0.0, "duration": 0.6},
            "c": {"effect": "entrance_fade", "order": 3, "delay": 1.0, "duration": 0.5},
        }}}}
        anims = html_preview.absolute_anims(config, "s1")
        self.assertEqual([(a["id"], a["start"]) for a in anims],
                         [("a", 0.5), ("b", 0.9), ("c", 2.5)])


if __name__ == "__main__":
    unittest.main()
