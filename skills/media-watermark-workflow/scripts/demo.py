"""Generate a small test fixture and verify one local repair end to end."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont
from media import digest, tool, require


def doctor():
    exe = tool("ffmpeg")
    for arg, token in [("-filters", "delogo"), ("-encoders", "libx264")]:
        listing = subprocess.check_output([exe, "-hide_banner", arg], stderr=subprocess.STDOUT)
        if token.encode() not in listing:
            if token == "delogo":
                raise SystemExit("Missing delogo. Set FFMPEG to a compatible build.")
            print("Video encoding unavailable: FFmpeg lacks libx264.")
    print(f"FFmpeg: {exe}")
    probe = os.getenv("FFPROBE") or shutil.which("ffprobe")
    if probe and subprocess.run([probe, "-version"], stdout=subprocess.DEVNULL).returncode == 0:
        print(f"FFprobe: {probe}")
    else:
        print("Video checks need FFprobe. Still images and APNG are ready.")


def fixture(path):
    # A synthetic scene with a constant sky under the temporary label.
    img = Image.new("RGB", (640, 360), "#f8dcc1")
    d = ImageDraw.Draw(img)
    d.ellipse((358, 69, 488, 199), fill="#ed7756")
    d.polygon([(0,180),(85,116),(183,176),(305,110),(470,210),(640,98),(640,300),(0,300)],
              fill="#b89186")
    d.polygon([(0,97),(124,199),(192,160),(327,245),(434,172),(488,194),(640,131),(640,300),(0,300)],
              fill="#46626b")
    d.rectangle((0,229,640,360),fill="#70a6a2")
    for i in range(11):
        x, y = 425 + (i*23)%21, 238+i*7
        d.line((x-55+i*4,y,x+53-i*4,y), fill="#ffdbaf",width=3)
    d.polygon([(0,191),(95,238),(239,277),(0,303)], fill="#254753")
    d.polygon([(640,246),(538,277),(473,318),(364,360),(640,360)], fill="#183846")
    for x, y, h in [(45,226,131),(96,244,95),(126,253,65),(585,295,111),(543,306,69)]:
        for j in range(3):
            top = y-h + j*h//5
            r = h//7+j*5
            d.polygon([(x,top),(x-r,top+h//2),(x+r,top+h//2)], fill="#183846")
        d.rectangle((x-3,y-h//5,x+3,y+10),fill="#183846")
    d.rounded_rectangle((494,23,617,60),radius=7,fill="#263d48")
    d.text((556,42),"PREVIEW",font=ImageFont.load_default(size=21),anchor="mm",fill="#ffffff")
    img.save(path)


def demo(folder):
    source, out = folder/"original.png", folder/"repaired.png"
    fixture(source)
    original_hash = digest(source)
    scripts = Path(__file__).resolve().parent
    for script, args in [("media", ["repair", source, out, "--box", "488", "17", "136", "50",
                                     "--report", folder/"check.json"]),
                         ("matrix", [source, "--A", out, "--report", folder/"versions.json"])]:
        subprocess.run([sys.executable, scripts/(script+".py"), *args],
                       stdout=subprocess.DEVNULL, check=True)
    report = json.loads((folder/"check.json").read_text(encoding="utf-8"))
    require(report["technical_match"] and digest(source)==original_hash, "Source or structure mismatch")
    with Image.open(source) as a, Image.open(out) as b:
        box = ImageChops.difference(a, b.convert("RGB")).getbbox()
        require(box and box[0]>=488 and box[1]>=17 and box[2]<=624 and box[3]<=67,
                "Unexpected change outside the box")
        patch = b.convert("RGB").crop((494,23,618,61))
        require(all(lo>155 and hi-lo<12 for lo,hi in patch.getextrema()), "Label still visible")
    print(f"PASS: original preserved, repaired region verified. Files: {folder}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    doctor()
    if not args.check:
        Path("work").mkdir(exist_ok=True)
        demo(Path(tempfile.mkdtemp(prefix="demo-", dir="work")).resolve())
