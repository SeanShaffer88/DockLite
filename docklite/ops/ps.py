"""Ps: list containers as a table."""

from __future__ import annotations

from ..core import list_containers, print_table


def run(all_containers: bool) -> None:
    rows = list_containers(all_containers)
    if not rows:
        print("no containers" if all_containers else "no running containers")
        return
    print_table(("ID", "NAME", "IMAGE", "STATUS", "PORTS"), rows)
