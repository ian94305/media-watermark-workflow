"""Install a private Python environment and one Codex skill. No admin needed."""
import argparse
import datetime
import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

NAME = "media-watermark-workflow"
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "skills" / NAME
FILES = ("SKILL.md", "run.py", "agents/openai.yaml", "references/checks.md",
         "references/krita.md", "scripts/demo.py", "scripts/dry-nib.cjs",
         "scripts/krita-draw.cjs", "scripts/matrix.py", "scripts/media.py")


def install(dest, state, update):
    if dest.is_symlink() or (dest.exists() and not (dest / "SKILL.md").is_file()):
        raise SystemExit(f"Refusing to replace an unrelated directory or link: {dest}")
    if dest.exists() and not update:
        if not (dest / ".managed").is_file() or not (dest / "LICENSE").is_file() or any(
                not (dest / f).is_file() or (dest / f).read_bytes() != (SOURCE / f).read_bytes()
                for f in FILES):
            raise SystemExit(f"Existing installation at {dest}. Use --update to back it up and replace it.")
    state.mkdir(parents=True, exist_ok=True)
    env = state / "venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if env.is_symlink() or (env.exists() and not (env / "pyvenv.cfg").is_file()):
        raise SystemExit(f"Unexpected environment at {env}")
    if not python.exists():
        venv.EnvBuilder(with_pip=True).create(env)
    subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check",
                    "--only-binary=:all:", "-r", ROOT / "requirements.txt"], check=True)
    subprocess.run([python, SOURCE / "scripts/demo.py", "--check"], check=True)
    if dest.exists() and not update:
        print(f"Already installed: {dest}")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=state) as tmp:
        stage = Path(tmp) / NAME
        for f in FILES:
            (stage / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(SOURCE / f, stage / f)
        shutil.copy2(ROOT / "LICENSE", stage / "LICENSE")
        (stage / ".managed").write_text(NAME + "\n", encoding="utf-8")
        backup = None
        if dest.exists():
            backup = state / datetime.datetime.now().strftime("backup-%Y%m%d-%H%M%S-%f")
            dest.rename(backup)
            print(f"Previous version: {backup}")
        try:
            stage.rename(dest)
        except OSError:
            if backup and not dest.exists():
                backup.rename(dest)
            raise
    print(f"Installed: {dest}")


def main():
    if sys.version_info < (3, 11):
        sys.exit("Use Python 3.11 or later.")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--project", type=Path, help="Install into this project's .agents/skills")
    cli.add_argument("--update", action="store_true", help="Keep a dated backup before replacing an installation")
    cli.add_argument("--demo", action="store_true", help="Run a synthetic repair and verify it")
    args = cli.parse_args()
    base = (args.project.expanduser().resolve() if args.project else Path.home()) / ".agents"
    if not args.project:
        old = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex")
        if (old / "skills" / NAME).is_dir() and not (base / "skills" / NAME).exists():
            base = old
    dest = base / "skills" / NAME
    install(dest, base / NAME, args.update)
    if args.demo:
        subprocess.run([sys.executable, dest / "run.py", "demo"], check=True)
    print(f'CLI: "{sys.executable}" "{dest / "run.py"}" --help')
    print("Open a new Codex session and invoke $" + NAME)


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Installation or demo failed: {exc}")
