"""Run: start a container in the background, print its id."""

from __future__ import annotations

from ..core import run_docker


def run_container(
    image: str,
    name: str | None,
    ports: list[str],
    envs: list[str],
    remove: bool,
) -> str:
    args = ["run", "-d"]
    if name:
        args += ["--name", name]
    for port in ports:
        args += ["-p", port]
    for env in envs:
        args += ["-e", env]
    if remove:
        args.append("--rm")
    args.append(image)
    container_id = run_docker(args).stdout.strip()
    print(container_id)
    return container_id
