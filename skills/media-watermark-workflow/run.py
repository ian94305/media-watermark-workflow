"""Run the installed skill without activating its Python environment."""
import os
import subprocess
import sys
from pathlib import Path


def main():
    here = Path(__file__).resolve().parent
    args = sys.argv[1:]
    command = args.pop(0) if args and args[0] in ("matrix", "demo") else "media"
    executable = Path(sys.executable)
    if (here / ".managed").is_file():
        env = here.parents[1] / here.name / "venv"
        executable = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not executable.is_file():
            raise SystemExit("Missing environment. Run install.py from the checkout again.")
    return subprocess.call([str(executable), str(here / "scripts" / (command + ".py")), *args])


if __name__ == "__main__":
    sys.exit(main())
