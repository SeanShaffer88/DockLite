"""DockLite tests: a fake docker shell script on PATH.

No real docker is needed. The fake mimics the real CLI for the
subcommands DockLite uses (ps, images, build, run, stop, rm, logs,
inspect, info, --version) with canned output and simple state: one
file per container in $DOCKLITE_FAKE_STATE/containers, so rm can
refuse a "running" container the way the real daemon does.
"""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest

from docklite import cli

FAKE_DOCKER = r"""#!/bin/sh
state="${DOCKLITE_FAKE_STATE:?DOCKLITE_FAKE_STATE is not set}"
containers="$state/containers"
mkdir -p "$containers"

cmd="$1"
if [ $# -gt 0 ]; then shift; fi

field() {
  sed -n "s/^$2=//p" "$1"
}

find_container() {
  for f in "$containers"/*; do
    [ -f "$f" ] || continue
    if [ "$1" = "$(basename "$f")" ] || [ "$1" = "$(field "$f" id)" ]; then
      echo "$f"
      return 0
    fi
  done
  return 1
}

case "$cmd" in
  --version)
    echo "Docker version 27.0.3, build 7d4bcd863a"
    ;;
  info)
    if [ -f "$state/daemon_down" ]; then
      echo "Cannot connect to the Docker daemon at unix:///var/run/docker.sock" >&2
      exit 1
    fi
    echo "27.0.3"
    ;;
  ps)
    all=0
    for a in "$@"; do
      if [ "$a" = "--all" ] || [ "$a" = "-a" ]; then all=1; fi
    done
    for f in "$containers"/*; do
      [ -f "$f" ] || continue
      status="$(field "$f" status)"
      if [ "$all" = "0" ] && [ "$status" != "running" ]; then continue; fi
      if [ "$status" = "running" ]; then
        status_text="Up 2 hours"
      else
        status_text="Exited (0) 3 days ago"
      fi
      echo "$(field "$f" id)|$(basename "$f")|$(field "$f" image)|$status_text|$(field "$f" ports)"
    done
    ;;
  images)
    echo "nginx|latest|a1b2c3d4e5f6|187MB"
    echo "alpine|3.20|b2c3d4e5f6a7|7.8MB"
    ;;
  build)
    tag=""
    dir=""
    prev=""
    for a in "$@"; do
      if [ "$prev" = "-t" ]; then tag="$a"; prev=""; continue; fi
      case "$a" in
        -t|--tag) prev="-t" ;;
        *) dir="$a" ;;
      esac
    done
    if [ ! -f "$dir/Dockerfile" ]; then
      echo "Cannot locate specified Dockerfile: $dir/Dockerfile" >&2
      exit 1
    fi
    echo "Successfully built 0123456789ab"
    echo "Successfully tagged $tag"
    ;;
  run)
    name=""
    image=""
    ports=""
    prev=""
    for a in "$@"; do
      if [ "$prev" = "--name" ]; then name="$a"; prev=""; continue; fi
      if [ "$prev" = "-p" ]; then ports="${ports:+$ports,}$a"; prev=""; continue; fi
      if [ "$prev" = "-e" ]; then prev=""; continue; fi
      case "$a" in
        -d|--detach|--rm) ;;
        --name) prev="--name" ;;
        -p|--publish) prev="-p" ;;
        -e|--env) prev="-e" ;;
        *) image="$a" ;;
      esac
    done
    count=0
    if [ -f "$state/count" ]; then count=$(cat "$state/count"); fi
    count=$((count + 1))
    echo "$count" > "$state/count"
    id=$(printf 'f00d%060d' "$count")
    if [ -z "$name" ]; then name="fake$count"; fi
    {
      echo "id=$id"
      echo "image=$image"
      echo "status=running"
      echo "ports=$ports"
    } > "$containers/$name"
    echo "$id"
    ;;
  stop)
    f=$(find_container "$1") || { echo "Error: No such container: $1" >&2; exit 1; }
    sed -i 's/^status=.*/status=exited/' "$f"
    basename "$f"
    ;;
  rm)
    force=0
    target=""
    for a in "$@"; do
      case "$a" in
        --force|-f) force=1 ;;
        *) target="$a" ;;
      esac
    done
    f=$(find_container "$target") || { echo "Error: No such container: $target" >&2; exit 1; }
    if [ "$(field "$f" status)" = "running" ] && [ "$force" = "0" ]; then
      echo "Error response from daemon: You cannot remove a running container $target" >&2
      exit 1
    fi
    name=$(basename "$f")
    rm "$f"
    echo "$name"
    ;;
  inspect)
    target=""
    for a in "$@"; do target="$a"; done
    f=$(find_container "$target") || { echo "Error: No such object: $target" >&2; exit 1; }
    if [ "$(field "$f" status)" = "running" ]; then
      echo "true"
    else
      echo "false"
    fi
    ;;
  logs)
    tailn=""
    target=""
    prev=""
    for a in "$@"; do
      if [ "$prev" = "--tail" ]; then tailn="$a"; prev=""; continue; fi
      if [ "$a" = "--tail" ]; then prev="--tail"; continue; fi
      target="$a"
    done
    f=$(find_container "$target") || { echo "Error: No such object: $target" >&2; exit 1; }
    name=$(basename "$f")
    printf 'line one from %s\nline two from %s\nline three from %s\n' "$name" "$name" "$name" > "$state/lastlogs"
    if [ -n "$tailn" ]; then
      tail -n "$tailn" "$state/lastlogs"
    else
      cat "$state/lastlogs"
    fi
    ;;
  *)
    echo "docker: '$cmd' is not a docker command" >&2
    exit 1
    ;;
esac
exit 0
"""

WEB_ID = "aaaabbbbccccddddeeeeffff00001111222233334444555566667777"
OLD_ID = "1111222233334444555566667777888899990000aaaabbbbccccdddd"


def write_container(containers: Path, name: str, cid: str, image: str,
                    status: str, ports: str) -> None:
    (containers / name).write_text(
        f"id={cid}\nimage={image}\nstatus={status}\nports={ports}\n"
    )


@pytest.fixture()
def fake_docker(tmp_path, monkeypatch):
    """Put the fake docker on PATH with two seeded containers.

    Returns the fake state dir. Containers: `web` (running, nginx)
    and `old` (exited, alpine).
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "docker"
    script.write_text(FAKE_DOCKER)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    state = tmp_path / "state"
    containers = state / "containers"
    containers.mkdir(parents=True)
    write_container(containers, "web", WEB_ID, "nginx", "running",
                    "0.0.0.0:8080->80/tcp")
    write_container(containers, "old", OLD_ID, "alpine", "exited", "")
    monkeypatch.setenv(
        "PATH", str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
    )
    monkeypatch.setenv("DOCKLITE_FAKE_STATE", str(state))
    return state


@pytest.fixture()
def no_docker(tmp_path, monkeypatch):
    """PATH with nothing on it: docker cannot be found."""
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    return empty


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

def test_python_m_docklite(fake_docker):
    env = dict(os.environ)
    proc = subprocess.run(
        ["python3", "-m", "docklite", "info"],
        capture_output=True, text=True, env=env,
        cwd=str(Path(__file__).resolve().parent.parent),
    )
    assert proc.returncode == 0, proc.stderr
    assert "Docker version 27.0.3" in proc.stdout
