#!/usr/bin/env python3
"""Create the local FunASR runtime used by this skill."""

from __future__ import annotations

import subprocess
import sys
import venv
from pathlib import Path


PACKAGES = [
    "funasr==1.3.9",
    "modelscope==1.37.1",
    "torch",
    "torchaudio",
    "imageio-ffmpeg",
    "opencc-python-reimplemented",
]


def main() -> None:
    skill_dir = Path(__file__).resolve().parent.parent
    venv_dir = skill_dir / "tools" / "funasr" / "venv"
    if not venv_dir.exists():
        venv.EnvBuilder(with_pip=True).create(venv_dir)

    python = venv_dir / "bin" / "python"
    subprocess.run([str(python), "-m", "pip", "install", "--upgrade", "pip"], check=True)
    subprocess.run([str(python), "-m", "pip", "install", *PACKAGES], check=True)
    print(f"FunASR runtime ready: {venv_dir}")


if __name__ == "__main__":
    main()
