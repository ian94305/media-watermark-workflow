import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/media-watermark-workflow/scripts/media.py"
sys.path.insert(0, str(SCRIPT.parent))
from media import digest, ff, info, write_png


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)

    def cli(self, *args, code=0):
        p = subprocess.run([sys.executable, SCRIPT, *args], cwd=self.base,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"),
                           text=True, capture_output=True, encoding="utf-8")
        self.assertEqual(p.returncode, code, p.stderr + p.stdout[:500])
        return json.loads(p.stdout) if p.stdout else None

    def art(self):
        img = Image.new("RGBA", (160, 120), "#226699")
        ImageDraw.Draw(img).rectangle((34, 34, 59, 46), fill="white")
        img.putpixel((1, 1), (46, 26, 77, 0))
        return img

    def test_repair_and_guardrails(self):
        src = self.base/"測試.png"
        self.art().save(src)
        original = digest(src)
        opts = ["--box", "30", "30", "36", "20"]
        out = self.cli("repair", src.name, "out.png", *opts, "--report", "checks.json")
        self.assertTrue(out["technical_match"])
        with Image.open(self.base/"out.png") as im:
            self.assertLess(max(im.getpixel((42, 42))[:3]), 190)
            self.assertEqual(im.getpixel((1, 1)), (46, 26, 77, 0))
        self.cli("repair", src.name, "out.png", *opts, code=1)
        self.cli("repair", src.name, "bad.png", "--box", "0", "1", "4", "5", code=1)
        self.assertFalse((self.base/"bad.png").exists())
        self.assertEqual(digest(src), original)

    def test_animation(self):
        a = self.art()
        b = a.copy()
        b.putpixel((0, 0), (10, 20, 30, 0))
        source = self.base/"sticker.png"
        write_png(source, [a, a, b], dict(frames=3, width=160, height=120,
                                          loop=2, delay_ms=[400, 100, 500]))
        self.cli("extract", source.name, "frames")
        report = self.cli("rebuild", source.name, "out.png", "--frames", "frames")
        self.assertEqual(report["after"]["delay_ms"], [400, 100, 500])
        self.assertEqual(report["after"]["loop"], 2)
        self.assertEqual(report["changed_boxes_xyxy"], [None]*3)
        self.cli("repair", source.name, "repaired.png", "--box", "30", "30", "36", "20")
        a.save(self.base/"frames/000002.png")
        report = self.cli("rebuild", source.name, "bad.png", "--frames", "frames", code=3)
        self.assertIn("alpha_sha256", report["differences"])
        self.assertFalse((self.base/"bad.png").exists())
        redraw = self.cli("rebuild", source.name, "draw.png", "--frames", "frames",
                          "--allow-alpha-change")
        self.assertFalse(redraw["technical_match"])
        self.assertTrue(redraw["accepted_alpha_change"] and redraw["saved"])

    def test_evidence_binding(self):
        from matrix import build
        original, other = self.base/"before.png", self.base/"after.png"
        img = self.art()
        img.save(original)
        img.putpixel((88, 55), (0, 0, 0, 255))
        img.save(other)
        ev = dict(sha256=digest(other), tool="fixture", date="2026-01-01",
                  signal="visible", scope="file", result="example")
        rows = build(original, {"A": other}, [ev])
        self.assertEqual(rows[0]["evidence_status"], "not_tested")
        self.assertEqual(rows[1]["observations"], [ev])
        with self.assertRaises(ValueError):
            build(original, {}, [ev])

    def test_video(self):
        path = self.base/"clip.mp4"
        sub = self.base/"test.srt"
        sub.write_text("1\n00:00:00,100 --> 00:00:00,900\nTest\n\n", encoding="utf-8")
        ff("-f", "lavfi", "-i", "color=c=blue:size=160x120:rate=12:d=1",
           "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-i", sub,
           "-vf", "drawbox=30:30:30:15:white:fill", "-c:v", "libx264",
           "-c:a", "aac", "-c:s", "mov_text", path)
        spec = info(path)
        self.assertEqual([t[0] for t in spec["tracks"]], ["audio", "subtitle"])
        report = self.cli("repair", "clip.mp4", "out.mp4", "--box", "28", "28", "36", "20")
        self.assertEqual(report["before"]["tracks"], report["after"]["tracks"])
        self.cli("extract", "clip.mp4", "seq")
        result = self.cli("rebuild", "clip.mp4", "new.mp4", "--frames", "seq")
        self.assertEqual(result["after"]["frames"], 12)
        self.assertEqual(result["after"]["timeline_sha256"], spec["timeline_sha256"])


if __name__ == "__main__":
    unittest.main()
