"""Local picture/APNG and video processing. No network calls or in-place writes."""
import argparse
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from fractions import Fraction
from pathlib import Path

from PIL import Image, ImageChops

VIDEO = {".mp4", ".mov", ".mkv", ".m4v"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def tool(name):
    path = os.getenv(name.upper()) or shutil.which(name)
    if not path and name == "ffmpeg":
        import imageio_ffmpeg
        path = imageio_ffmpeg.get_ffmpeg_exe()
    require(path, f"Install {name} or set {name.upper()}")
    return path


def ff(*args, data=None):
    result = subprocess.run([tool("ffmpeg"), "-v", "error", "-xerror", "-nostdin", "-n",
                             *map(str, args)], input=data, stdout=subprocess.PIPE, check=True)
    return result.stdout


def probe(path, *args):
    return json.loads(subprocess.check_output([tool("ffprobe"), "-v", "error",
                                               "-of", "json", *args, str(path)]))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def info(path):
    result = dict(name=path.name, size=path.stat().st_size, sha256=digest(path))
    if path.suffix.lower() in VIDEO:
        streams = probe(path, "-show_streams")["streams"]
        videos = [s for s in streams if s["codec_type"] == "video"]
        require(len(videos) == 1, "Expected a single video track")
        v = videos[0]
        frames = probe(path, "-select_streams", "v:0", "-show_frames", "-show_entries",
                       "frame=best_effort_timestamp,duration,pkt_duration")["frames"]
        tb = Fraction(v["time_base"])
        pts = [Fraction(f["best_effort_timestamp"]) * tb for f in frames]
        rate = Fraction(v["avg_frame_rate"])
        require(pts and rate > 0, "Missing frame timestamps or rate")
        last = frames[-1]
        duration = last.get("duration") or last.get("pkt_duration")
        end = pts[-1] + (int(duration)*tb if duration else 1/rate)
        uniform = all(abs(t - i/rate) <= tb/2 for i, t in enumerate(pts + [end]))
        tracks = []
        for s in streams:
            if s["codec_type"] == "video":
                continue
            kind = s["codec_type"]
            require(kind in {"audio", "subtitle"}, f"Unsupported stream: {kind}")
            packets = probe(path, "-select_streams", str(s["index"]), "-show_packets",
                            "-show_entries", "packet=pts,data_hash", "-show_data_hash", "sha256")["packets"]
            clock = Fraction(s["time_base"])
            payload = [(str(int(p["pts"])*clock), p["data_hash"]) for p in packets]
            tracks.append([kind, s["codec_name"], len(packets),
                           hashlib.sha256(json.dumps(payload).encode()).hexdigest()])
        rotations = [item.get("rotation", 0) for item in v.get("side_data_list", [])]
        result.update(kind="video", width=v["width"], height=v["height"], frames=len(pts),
                      frame_rate=str(rate), zero_based_cfr=uniform, end=str(end), tracks=tracks,
                      rotation=next((i for i in rotations if i), 0), pix_fmt=v["pix_fmt"],
                      timeline_sha256=hashlib.sha256(json.dumps(list(map(str, pts))).encode()).hexdigest())
    else:
        with Image.open(path) as im:
            n = getattr(im, "n_frames", 1)
            require(n == 1 or im.format == "PNG", "Only APNG is supported for animation")
            require(not im.info.get("default_image"), "Separate APNG poster frame not supported")
            delay, alpha = [], []
            loop = im.info.get("loop", 0)
            for i in range(n):
                im.seek(i)
                alpha.append(hashlib.sha256(im.convert("RGBA").getchannel("A").tobytes()).hexdigest())
                if n > 1:
                    delay.append(im.info["duration"])
            result.update(kind="apng" if n > 1 else "image", width=im.width, height=im.height,
                          frames=n, delay_ms=delay, loop=loop, alpha_sha256=alpha)
    return result


def compare(before, after):
    a, b = info(before), info(after)
    keys = ["kind", "width", "height", "frames", "delay_ms", "loop", "alpha_sha256",
            "rotation", "timeline_sha256", "end", "tracks"]
    differences = [k for k in keys if a.get(k) != b.get(k)]
    report = dict(before=a, after=b, differences=differences,
                  technical_match=not differences, watermark_verdict="not_tested")
    if a["kind"] != "video" and a["kind"] == b["kind"] and not any(
            k in differences for k in ("width", "height", "frames")):
        boxes = []
        with Image.open(before) as src, Image.open(after) as dst:
            for i in range(a["frames"]):
                src.seek(i)
                dst.seek(i)
                boxes.append(ImageChops.difference(src.convert("RGBA"), dst.convert("RGBA"))
                             .getbbox(alpha_only=False))
        report["changed_boxes_xyxy"] = boxes
    return report


def chunk(tag, body):
    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag+body))


def write_png(path, frames, spec):
    # Emit full, independent frames. Pillow's save_all can coalesce identical holds.
    with path.open("xb") as f:
        seq = 0
        for index, frame in enumerate(frames):
            stream = io.BytesIO()
            frame.convert("RGBA").save(stream, format="PNG")
            stream.seek(8)
            if not index:
                f.write(b"\x89PNG\r\n\x1a\n")
            while raw := stream.read(4):
                size = int.from_bytes(raw, "big")
                tag, body = stream.read(4), stream.read(size)
                stream.read(4)
                if not index and tag == b"IHDR":
                    f.write(chunk(tag, body))
                    if spec["frames"] > 1:
                        f.write(chunk(b"acTL", struct.pack(">II", spec["frames"], spec["loop"])))
                if tag != b"IDAT":
                    continue
                if spec["frames"] > 1 and frame is not None:
                    delay = Fraction(spec["delay_ms"][index]/1000).limit_denominator(65535)
                    require(delay.numerator <= 65535, "Delay cannot be represented")
                    f.write(chunk(b"fcTL", struct.pack(">IIIIIHHBB", seq, spec["width"], spec["height"],
                                                       0, 0, delay.numerator, delay.denominator, 0, 0)))
                    seq += 1
                    frame = None
                if index:
                    f.write(chunk(b"fdAT", struct.pack(">I", seq)+body))
                    seq += 1
                else:
                    f.write(chunk(tag, body))
        f.write(chunk(b"IEND", b""))


def extract(path, folder, spec):
    folder.mkdir(parents=True, exist_ok=False)
    if spec["kind"] == "video":
        require(not spec["rotation"], "Use an upright source")
        ff("-i", path, "-map", "0:v:0", "-fps_mode", "passthrough",
           "-start_number", 0, folder/"%06d.png")
    else:
        with Image.open(path) as im:
            for i in range(spec["frames"]):
                im.seek(i)
                im.convert("RGBA").save(folder/f"{i:06}.png")
    require(len(list(folder.glob("*.png"))) == spec["frames"], "Frame count mismatch")


def render(path, target, spec, rect, folder):
    w, h, count = spec["width"], spec["height"], spec["frames"]
    if rect:
        x, y, dx, dy = rect
        require(min(rect) > 0 and x+dx < w and y+dy < h, "Box needs a border on all four sides")
        filt = f"delogo=x={x}:y={y}:w={dx}:h={dy}:show=0"
    else:
        names = {f"{i:06}.png" for i in range(count)}
        require({p.name for p in folder.glob("*.png")} == names, "Missing or extra frames")
        for name in names:
            with Image.open(folder/name) as im:
                require(im.size == (w, h) and getattr(im, "n_frames", 1) == 1, "Wrong frame: "+name)
    if spec["kind"] == "video":
        require(target.suffix.lower() == path.suffix.lower(), "Keep original container")
        require(spec["zero_based_cfr"] and not spec["rotation"] and spec["pix_fmt"] == "yuv420p",
                "Automatic encode requires upright zero-based CFR yuv420p")
        args = ["-i", path]
        if rect:
            args += ["-map", "0:v:0", "-vf", filt]
        else:
            args += ["-framerate", spec["frame_rate"], "-start_number", 0, "-i",
                     folder/"%06d.png", "-map", "1:v:0"]
        ff(*args, "-map", "0:a?", "-map", "0:s?", "-map_metadata", 0, "-map_chapters", 0,
           "-c", "copy", "-c:v", "libx264", "-crf", 16, "-pix_fmt", "yuv420p",
           "-fps_mode", "passthrough", target)
        return
    require(target.suffix.lower() == ".png", "Use .png for stills and APNG")
    def images():
        with Image.open(path) as src:
            for i in range(count):
                if folder:
                    with Image.open(folder/f"{i:06}.png") as im:
                        yield im.convert("RGBA")
                    continue
                src.seek(i)
                frame = src.convert("RGBA")
                box = (x, y, x+dx, y+dy)
                require(frame.getchannel("A").crop((x-1, y-1, x+dx+1, y+dy+1)).getextrema() == (255,255),
                        "For marks over transparency use layered artwork")
                raw = ff("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "pipe:0",
                         "-vf", "format=gbrp,"+filt, "-frames:v", 1, "-pix_fmt", "rgb24",
                         "-f", "rawvideo", "pipe:1", data=frame.convert("RGB").tobytes())
                frame.paste(Image.frombytes("RGB", (w, h), raw).crop(box), box)
                yield frame
    write_png(target, images(), spec)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("inspect", "compare", "extract", "repair", "rebuild"):
        p = commands.add_parser(name)
        p.add_argument("source", type=Path)
        if name != "inspect":
            p.add_argument("target", type=Path)
        if name == "repair":
            p.add_argument("--box", type=int, required=True, nargs=4, metavar=("X","Y","W","H"))
        if name == "rebuild":
            p.add_argument("--frames", type=Path, required=True)
            p.add_argument("--allow-alpha-change", action="store_true",
                           help="Allow only intentional silhouette changes in a redraw")
        p.add_argument("--report", type=Path)
    args = parser.parse_args()
    path = args.source.resolve(strict=True)
    dst = getattr(args, "target", None)
    if dst:
        dst = dst.resolve()
    if args.report:
        require(not args.report.exists() and args.report.resolve() != dst, "Use a new report path")
    if args.action == "compare":
        report = compare(path, dst)
    elif args.action == "inspect":
        report = info(path)
    elif args.action == "extract":
        report = info(path)
        extract(path, dst, report)
    else:
        require(not dst.exists(), "Output exists")
        spec = info(path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dst.parent) as temp:
            candidate = Path(temp)/dst.name
            render(path, candidate, spec, getattr(args, "box", None), getattr(args, "frames", None))
            report = compare(path, candidate)
            require(report["before"]["sha256"] == spec["sha256"], "Source changed")
            accepted = (getattr(args, "allow_alpha_change", False)
                        and report["differences"] == ["alpha_sha256"])
            report["accepted_alpha_change"] = accepted
            if report["technical_match"] or accepted:
                with candidate.open("rb") as a, dst.open("xb") as b:
                    shutil.copyfileobj(a, b)
            report["saved"] = report["technical_match"] or accepted
    data = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        with args.report.open("x", encoding="utf-8") as f:
            f.write(data+"\n")
    print(data)
    return 0 if report.get("saved", report.get("technical_match", True)) else 3


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError, ImportError) as exc:
        sys.exit(f"Error: {exc}")
