"""DockLite CLI tests. The fake Docker transport never starts a process."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from docklite import cli, core
from docklite.ops import build as build_op, logs

WEB_ID = "aaaabbbbccccddddeeeeffff00001111222233334444555566667777"
OLD_ID = "1111222233334444555566667777888899990000aaaabbbbccccdddd"
FAKE = "docklite-test-fixture-not-an-executable"


@pytest.fixture(autouse=True)
def no_real_docker(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("The suite must not invoke real Docker.")
    monkeypatch.setattr(core, "shutil", SimpleNamespace(which=lambda name: None))
    for module in (core, build_op, logs):
        monkeypatch.setattr(module, "subprocess", SimpleNamespace(run=forbidden))


@pytest.fixture()
def fake_docker(tmp_path, monkeypatch):
    """Return a marker directory and seed two fake containers."""
    state = tmp_path / "state"
    state.mkdir()
    containers = {
        "web": [WEB_ID, "nginx", True, "0.0.0.0:8080->80/tcp"],
        "old": [OLD_ID, "alpine", False, ""],
    }
    counter = 0

    def fake_run(argv, **kwargs):
        nonlocal counter
        assert argv[0] == FAKE
        cmd, *args = argv[1:]

        def ok(text):
            return subprocess.CompletedProcess(argv, 0, text + "\n", "")

        def error(text):
            return subprocess.CompletedProcess(argv, 1, "", text + "\n")

        def target(value):
            return next((name for name, row in containers.items()
                         if name == value or row[0] == value), None)

        if cmd == "--version":
            return ok("Docker version 27.0.3, build 7d4bcd863a")
        if cmd == "info":
            if (state / "daemon_down").exists():
                return error("Cannot connect to the Docker daemon")
            return ok("27.0.3")
        if cmd == "ps":
            rows = []
            for name, (cid, image, running, ports) in sorted(containers.items()):
                if running or "--all" in args:
                    status = "Up 2 hours" if running else "Exited (0) 3 days ago"
                    rows.append("|".join((cid, name, image, status, ports)))
            return ok("\n".join(rows))
        if cmd == "images":
            return ok("nginx|latest|a1b2c3d4e5f6|187MB\nalpine|3.20|b2c3d4e5f6a7|7.8MB")
        if cmd == "build":
            assert (Path(args[-1]) / "Dockerfile").is_file()
            return ok(f"Successfully built 0123456789ab\nSuccessfully tagged {args[1]}")
        if cmd == "run":
            counter += 1
            name = args[args.index("--name") + 1] if "--name" in args else f"fake{counter}"
            ports = ",".join(args[i + 1] for i, arg in enumerate(args) if arg == "-p")
            cid = f"f00d{counter:060d}"
            containers[name] = [cid, args[-1], True, ports]
            return ok(cid)
        if cmd == "rm":
            name = target(args[-1])
            if not name:
                return error(f"Error: No such container: {args[-1]}")
            if containers[name][2] and "--force" not in args:
                return error(f"Cannot remove a running container {name}")
            del containers[name]
            return ok(name)
        if cmd in ("stop", "inspect", "logs"):
            name = target(args[-1])
            if not name:
                kind = "container" if cmd == "stop" else "object"
                return error(f"Error: No such {kind}: {args[-1]}")
            if cmd == "stop":
                containers[name][2] = False
                return ok(name)
            if cmd == "inspect":
                return ok("true" if containers[name][2] else "false")
            lines = [f"line {i} from {name}" for i in ("one", "two", "three")]
            if "--tail" in args:
                count = int(args[args.index("--tail") + 1])
                lines = lines[-count:] if count else []
            return ok("\n".join(lines))
        pytest.fail(f"Unknown fake Docker command: {cmd}")

    monkeypatch.setattr(core, "shutil", SimpleNamespace(which=lambda name: FAKE))
    for module in (core, build_op, logs):
        monkeypatch.setattr(module, "subprocess", SimpleNamespace(run=fake_run))
    return state


@pytest.fixture()
def no_docker(tmp_path):
    return tmp_path


# ---------- ps ----------

def test_ps_running_only(fake_docker, capsys):
    assert cli.main(["ps"]) == 0
    out = capsys.readouterr().out
    assert "web" in out and "nginx" in out
    assert "0.0.0.0:8080->80/tcp" in out
    assert "old" not in out


def test_ps_all(fake_docker, capsys):
    assert cli.main(["ps", "--all"]) == 0
    out = capsys.readouterr().out
    assert "web" in out and "nginx" in out
    assert "old" in out and "alpine" in out


# ---------- images ----------

def test_images(fake_docker, capsys):
    assert cli.main(["images"]) == 0
    out = capsys.readouterr().out
    assert "nginx" in out and "latest" in out and "187MB" in out
    assert "alpine" in out and "3.20" in out


# ---------- build ----------

def test_build_ok(fake_docker, tmp_path, capsys):
    ctx = tmp_path / "ctx"
    ctx.mkdir()
    (ctx / "Dockerfile").write_text("FROM alpine\n")
    assert cli.main(["build", str(ctx), "-t", "myimg"]) == 0
    out = capsys.readouterr().out
    assert "Successfully built" in out
    assert "built myimg" in out


def test_build_no_dockerfile(fake_docker, tmp_path, capsys):
    ctx = tmp_path / "ctx"
    ctx.mkdir()
    assert cli.main(["build", str(ctx), "-t", "myimg"]) == 1
    assert "no Dockerfile" in capsys.readouterr().err


def test_build_missing_dir(fake_docker, tmp_path, capsys):
    assert cli.main(["build", str(tmp_path / "ghost"), "-t", "myimg"]) == 1
    assert "directory not found" in capsys.readouterr().err


# ---------- run ----------

def test_run_prints_id_and_appears_in_ps(fake_docker, capsys):
    assert cli.main(["run", "nginx", "--name", "api",
                     "-p", "9090:80", "-e", "MODE=test"]) == 0
    new_id = capsys.readouterr().out.strip()
    assert len(new_id) == 64
    assert cli.main(["ps"]) == 0
    out = capsys.readouterr().out
    assert "api" in out and "nginx" in out and "9090:80" in out


def test_run_with_rm_flag(fake_docker, capsys):
    assert cli.main(["run", "alpine", "--rm"]) == 0
    assert len(capsys.readouterr().out.strip()) == 64


# ---------- stop ----------

def test_stop(fake_docker, capsys):
    assert cli.main(["stop", "web"]) == 0
    assert "stopped web" in capsys.readouterr().out
    assert cli.main(["ps"]) == 0
    assert "web" not in capsys.readouterr().out
    assert cli.main(["ps", "--all"]) == 0
    out = capsys.readouterr().out
    assert "web" in out and "Exited" in out


def test_stop_missing(fake_docker, capsys):
    assert cli.main(["stop", "ghost"]) == 1
    assert "No such container" in capsys.readouterr().err


# ---------- rm ----------

def test_rm_exited(fake_docker, capsys):
    assert cli.main(["rm", "old"]) == 0
    assert "removed old" in capsys.readouterr().out
    assert cli.main(["ps", "--all"]) == 0
    assert "old" not in capsys.readouterr().out


def test_rm_running_refused(fake_docker, capsys):
    assert cli.main(["rm", "web"]) == 1
    err = capsys.readouterr().err
    assert "running" in err and "--force" in err
    assert cli.main(["ps", "--all"]) == 0
    assert "web" in capsys.readouterr().out


def test_rm_running_force(fake_docker, capsys):
    assert cli.main(["rm", "web", "--force"]) == 0
    assert "removed web" in capsys.readouterr().out
    assert cli.main(["ps", "--all"]) == 0
    assert "web" not in capsys.readouterr().out


def test_rm_missing(fake_docker, capsys):
    assert cli.main(["rm", "ghost"]) == 1
    assert "no such container" in capsys.readouterr().err


def test_rm_by_id(fake_docker, capsys):
    assert cli.main(["rm", OLD_ID]) == 0
    assert "removed" in capsys.readouterr().out


# ---------- logs ----------

def test_logs(fake_docker, capsys):
    assert cli.main(["logs", "web"]) == 0
    out = capsys.readouterr().out
    assert "line one from web" in out
    assert "line three from web" in out


def test_logs_tail(fake_docker, capsys):
    assert cli.main(["logs", "web", "--tail", "1"]) == 0
    out = capsys.readouterr().out
    assert "line three from web" in out
    assert "line one" not in out


def test_logs_missing(fake_docker, capsys):
    assert cli.main(["logs", "ghost"]) == 1
    assert "No such object" in capsys.readouterr().err


# ---------- info ----------

def test_info(fake_docker, capsys):
    assert cli.main(["info"]) == 0
    out = capsys.readouterr().out
    assert "Docker version 27.0.3" in out
    assert "daemon: running (server 27.0.3)" in out


def test_info_daemon_down(fake_docker, capsys):
    (fake_docker / "daemon_down").write_text("")
    assert cli.main(["info"]) == 0
    assert "not answering" in capsys.readouterr().out


# ---------- missing binary ----------

def test_missing_binary_ps(no_docker, capsys):
    assert cli.main(["ps"]) == 1
    err = capsys.readouterr().err
    assert "docker not found" in err
    assert "Traceback" not in err


def test_missing_binary_info(no_docker, capsys):
    assert cli.main(["info"]) == 1
    assert "not found" in capsys.readouterr().out


# ---------- module entry point ----------

def test_python_m_docklite():
    env = dict(os.environ)
    env.pop("DOCKER_CONTEXT", None)
    env["DOCKER_HOST"] = "tcp://127.0.0.1:1"
    env["PATH"] = str(Path(sys.executable).parent)
    proc = subprocess.run(
        [sys.executable, "-m", "docklite", "--help"],
        capture_output=True, text=True, env=env, timeout=10,
        cwd=str(Path(__file__).resolve().parent.parent),
    )
    assert proc.returncode == 0, proc.stderr
    assert "Small, fast Docker workbench" in proc.stdout
