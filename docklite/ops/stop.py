"""Stop: stop a container."""

from __future__ import annotations

from ..core import run_docker


def run(target: str) -> None:
    run_docker(["stop", target])
    print(f"stopped {target}")
