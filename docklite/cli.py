"""Command line entry point. Parsing only; work lives in docklite.ops."""

from __future__ import annotations

import argparse
import sys

from .errors import DockLiteError
from .ops import build as build_op
from .ops import images, info, logs, ps, rm, stop
from .ops import run as run_op


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="docklite",
        description="Small, fast Docker workbench driving the docker binary.",
    )
    p.add_argument("--quiet", action="store_true", help="less output")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("ps", help="list containers")
    s.add_argument("--all", action="store_true", help="all containers, not just running")

    sub.add_parser("images", help="list images")

    b = sub.add_parser("build", help="build an image from a directory")
    b.add_argument("directory")
    b.add_argument("-t", "--tag", required=True, help="image name to build")

    r = sub.add_parser("run", help="run a container in the background")
    r.add_argument("image")
    r.add_argument("--name", help="container name")
    r.add_argument("-p", "--publish", action="append", default=[],
                   metavar="HOST:CONTAINER", help="port mapping (repeatable)")
    r.add_argument("-e", "--env", action="append", default=[],
                   metavar="KEY=VALUE", help="environment variable (repeatable)")
    r.add_argument("--rm", action="store_true",
                   help="remove the container when it exits")

    st = sub.add_parser("stop", help="stop a container")
    st.add_argument("target")

    rm_p = sub.add_parser("rm", help="remove a container")
    rm_p.add_argument("target")
    rm_p.add_argument("--force", action="store_true",
                      help="remove even when the container is running")

    lg = sub.add_parser("logs", help="print container logs")
    lg.add_argument("target")
    lg.add_argument("--tail", type=int, help="show only the last N lines")

    sub.add_parser("info", help="show docker version and daemon status")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "ps":
            ps.run(args.all)
        elif args.command == "images":
            images.run()
        elif args.command == "build":
            build_op.run(args.directory, args.tag, quiet=args.quiet)
        elif args.command == "run":
            run_op.run_container(
                args.image, args.name, args.publish, args.env, args.rm
            )
        elif args.command == "stop":
            stop.run(args.target)
        elif args.command == "rm":
            rm.run(args.target, args.force)
        elif args.command == "logs":
            logs.run(args.target, args.tail)
        elif args.command == "info":
            return info.run()
    except DockLiteError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
