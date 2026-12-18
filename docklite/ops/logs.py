"""Logs: print a container's logs."""

from __future__ import annotations

import subprocess
import sys

from ..core import require_docker
from ..errors import DockLiteError


def run(target: str, tail: int | None) -> None:
    args = ["logs"]
    if tail is not None:
        args += ["--tail", str(tail)]
    args.append(target)
    exe = require_docker()
    proc = subprocess.run([exe, *args], capture_output=True, text=True)
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip()
        raise DockLiteError(
            f"docker failed: {detail}" if detail else "docker failed"
        )
    sys.stdout.write(proc.stdout)
    if proc.stderr:
        print(proc.stderr, end="" if proc.stderr.endswith("\n") else "\n",
              file=sys.stderr)
