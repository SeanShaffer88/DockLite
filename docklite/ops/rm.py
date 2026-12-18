"""Rm: remove a container.

A running container is refused unless --force is given. This is the
only force flag in DockLite.
"""

from __future__ import annotations

from ..core import container_running, run_docker
from ..errors import DockLiteError


def run(target: str, force: bool) -> None:
    if container_running(target) and not force:
        raise DockLiteError(
            f"container is running: {target} "
            "(stop it first, or use --force)"
        )
    args = ["rm"]
    if force:
        args.append("--force")
    args.append(target)
    run_docker(args)
    print(f"removed {target}")
