"""Build: build an image from a directory with a Dockerfile."""

from __future__ import annotations

import subprocess
from pathlib import Path

from ..core import require_docker
from ..errors import DockLiteError


def run(directory: str, tag: str, quiet: bool = False) -> None:
    root = Path(directory)
    if not root.is_dir():
        raise DockLiteError(f"directory not found: {directory}")
    if not (root / "Dockerfile").is_file():
        raise DockLiteError(f"no Dockerfile in: {directory}")
    exe = require_docker()
    proc = subprocess.run(
        [exe, "build", "-t", tag, str(root)],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip()
        raise DockLiteError(
            f"build failed: {detail}" if detail else "build failed"
        )
    if not quiet:
        if proc.stdout.strip():
            print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n")
        print(f"built {tag}")
