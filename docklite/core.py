"""Docker wrapper: find the binary, run it, parse its tables.

DockLite drives the real `docker` binary. It does not reimplement
containers. All expected failures raise DockLiteError with a plain
message.
"""

from __future__ import annotations

import shutil
import subprocess

from .errors import DockLiteError

SEP = "|"


def find_docker() -> str | None:
    """Path to the docker binary, or None when it is not on PATH."""
    return shutil.which("docker")


def require_docker() -> str:
    path = find_docker()
    if path is None:
        raise DockLiteError(
            "docker not found on PATH. Install Docker first "
            "(Docker Desktop, or the docker package on Linux)."
        )
    return path


def run_docker(args: list[str]) -> subprocess.CompletedProcess[str]:
    """Run docker with args; a non-zero exit becomes a DockLiteError."""
    exe = require_docker()
    proc = subprocess.run([exe, *args], capture_output=True, text=True)
    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip()
        raise DockLiteError(
            f"docker failed: {detail}" if detail else "docker failed"
        )
    return proc


def get_version() -> str:
    """First line of `docker --version`, e.g. 'Docker version 27.0.3, ...'."""
    proc = run_docker(["--version"])
    for line in proc.stdout.splitlines():
        if line.strip():
            return line.strip()
    raise DockLiteError("could not read docker version")


def server_version() -> str | None:
    """Server version from `docker info`, or None when the daemon is down."""
    exe = require_docker()
    proc = subprocess.run(
        [exe, "info", "--format", "{{.ServerVersion}}"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip() or None


def _parse_table(text: str, width: int) -> list[tuple[str, ...]]:
    rows = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split(SEP)
        parts += [""] * (width - len(parts))
        rows.append(tuple(parts[:width]))
    return rows


def list_containers(all_containers: bool) -> list[tuple[str, ...]]:
    """(id, name, image, status, ports) per container."""
    fmt = SEP.join(["{{.ID}}", "{{.Names}}", "{{.Image}}", "{{.Status}}", "{{.Ports}}"])
    args = ["ps"]
    if all_containers:
        args.append("--all")
    args += ["--format", fmt]
    return _parse_table(run_docker(args).stdout, 5)


def list_images() -> list[tuple[str, ...]]:
    """(repository, tag, id, size) per image."""
    fmt = SEP.join(["{{.Repository}}", "{{.Tag}}", "{{.ID}}", "{{.Size}}"])
    return _parse_table(run_docker(["images", "--format", fmt]).stdout, 4)


def container_running(target: str) -> bool:
    """True when the container exists and is running.

    Raises DockLiteError when the container does not exist.
    """
    exe = require_docker()
    proc = subprocess.run(
        [exe, "inspect", "--format", "{{.State.Running}}", target],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise DockLiteError(f"no such container: {target}")
    return proc.stdout.strip() == "true"


def print_table(headers: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt_row(row: tuple[str, ...]) -> str:
        return "  ".join(
            cell.ljust(widths[i]) for i, cell in enumerate(row)
        ).rstrip()

    print(fmt_row(headers))
    for row in rows:
        print(fmt_row(row))
