# Media Watermark Workflow

[繁體中文](README.md) · **English** · [Download ZIP](https://github.com/ian94305/media-watermark-workflow/archive/refs/heads/main.zip)

A Codex skill and local CLI for repairing fixed overlays on media you can edit, rebuilding transparent APNGs, and checking video timing, audio and subtitles. It also supports layered redraws through Krita MCP. Your original stays intact.

| Synthetic input | After repair |
| --- | --- |
| ![Test landscape with a PREVIEW badge in the top right](docs/original.png) | ![Landscape with the sky restored in the top right](docs/repaired.png) |

The demo draws its own test scene with a temporary badge over a flat sky. Reconstructing hidden details on complex backgrounds is approximate. Prefer a layered original for moving labels and obscured faces.

## Install and try it

Use **Python 3.11+** with venv and pip. Download and extract the ZIP, then open a terminal in the folder containing `install.py`. Alternatively, clone the repository.

```sh
git clone https://github.com/ian94305/media-watermark-workflow.git
cd media-watermark-workflow
```

**Windows**

```powershell
py -3 install.py --demo
```

**macOS / Linux**

```sh
python3 install.py --demo
```

The installer creates an isolated environment, installs Pillow and imageio-ffmpeg via pip, checks FFmpeg and copies the skill into `~/.agents/skills/media-watermark-workflow/`. It detects an existing legacy Codex installation and reuses its location. The first run needs access to the package index. No administrator privileges are required.

Look for **PASS** and open the printed `work/demo-…/` directory. Each run writes its own original, repaired image, `check.json` and `versions.json`.

## Use in Codex

Start a new Codex session. Try one of these prompts with files you are authorized to edit.

> Use $media-watermark-workflow on docs/original.png. Repair the badge at x=488, y=17, width=136, height=50. Save a new file and report the changed region and any transparency differences. Work locally.

> Use $media-watermark-workflow to extract my transparent APNG into full frames. Faithfully redraw the selected frames in Krita MCP, then rebuild the animation with its original delays and loop count. Keep the layered files and verification report.

## Use from a terminal

Use the Python command for your system. These examples assume the default installation in PowerShell or a POSIX shell. For other locations, substitute the absolute path to `run.py` printed at installation. Pick fresh output filenames each time.

```sh
python "$HOME/.agents/skills/media-watermark-workflow/run.py" inspect docs/original.png
python "$HOME/.agents/skills/media-watermark-workflow/run.py" repair docs/original.png work/result.png --box 488 17 136 50 --report work/check.json
python "$HOME/.agents/skills/media-watermark-workflow/run.py" matrix docs/original.png --A work/result.png --report work/versions.json
```

The four numbers after `--box` are X, Y, width and height in source pixels from the top-left corner. Measure your own file and leave a sampling border on all four sides.

| Task | Method and limits |
| --- | --- |
| A · Fixed overlay | `repair` uses FFmpeg delogo for stills and opaque areas of APNGs. Output is 8-bit RGBA PNG. Some metadata may change. |
| B / C / D · Layered artwork | Choose a style change, a faithful redraw or a new drawing from a brief. Requires Krita, a compatible MCP bridge and Node.js 22.15+. See the [layer example](skills/media-watermark-workflow/references/krita.md) in Traditional Chinese. |
| Animation and video | `extract` exports full frames. `rebuild` reassembles them. Video needs FFprobe and FFmpeg with libx264. Automatic video encoding accepts one upright, zero-based, constant-rate yuv420p video stream. It re-encodes video and copies audio and separate subtitle tracks. |
| Verification | `compare` checks two files. `matrix` associates versions and external observations by SHA-256. Exit code 3 indicates technical differences. See the [evidence schema](skills/media-watermark-workflow/references/checks.md). |

Use the `FFMPEG` and `FFPROBE` environment variables to select compatible executables. The installer does not download models, set up Krita or submit media to a detector. **technical_match covers structural checks only.** Inspect quality visually. The built-in checks cannot verify SynthID or determine whether AI was used.

## Updates, removal and tests

- For a project installation use `python install.py --project "path/to/project" --demo`. Keep the environment and backups under that project's `.agents/media-watermark-workflow/` out of source control.
- To update, refresh the checkout and run `python install.py --update` with the same project option if applicable. The prior skill is backed up in `.agents/media-watermark-workflow/backup-…` or its legacy equivalent.
- To uninstall, save any backups you want to keep. Remove only the installed `skills/media-watermark-workflow/` and the associated `media-watermark-workflow/` environment folder under the same base. Keep the parent `.agents` or `.codex` folder.
- For development, install FFprobe, run `python -m pip install -r requirements.txt` in a test environment and run `python -m unittest discover -s tests -v`.

## License

The [Personal Use License](LICENSE) permits personal, non-commercial use. Commercial use, redistribution and sublicensing require prior permission. Third-party tools, models, services and user media retain their respective terms. Keep provenance records and only edit authorized material.
