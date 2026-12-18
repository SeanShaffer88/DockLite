"""Info: report docker presence, version, and daemon status."""

from __future__ import annotations

from ..core import find_docker, get_version, server_version


def run() -> int:
    path = find_docker()
    if path is None:
        print("docker: not found on PATH")
        return 1
    print(f"docker: {path}")
    print(f"version: {get_version()}")
    server = server_version()
    if server is None:
        print("daemon: not answering (is Docker running?)")
    else:
        print(f"daemon: running (server {server})")
    return 0
