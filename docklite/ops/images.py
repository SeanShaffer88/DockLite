"""Images: list images as a table."""

from __future__ import annotations

from ..core import list_images, print_table


def run() -> None:
    rows = list_images()
    if not rows:
        print("no images")
        return
    print_table(("REPOSITORY", "TAG", "ID", "SIZE"), rows)
