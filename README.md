# DockLite

A small, fast, CLI-first Docker workbench. It is a purpose-built slice of Docker Desktop: list, build, run, stop, remove, and read logs, without a GUI and without ceremony.

DockLite drives the real `docker` binary. It does not reimplement containers, and it has no runtime dependencies beyond Python itself.

## Install

```sh
pip install .
```

You also need Docker on your PATH, with the daemon running:

- Windows / macOS: Docker Desktop
- Linux: the `docker` package from your distro or Docker's repositories

## Commands

### ps — list containers

```sh
docklite ps
docklite ps --all
```

Prints a table: id, name, image, status, ports. Running containers only by default; `--all` includes stopped ones.

### images — list images

```sh
docklite images
```

Prints a table: repository, tag, id, size.

### build — build an image

```sh
docklite build ./myapp -t myapp
docklite build ./myapp -t myapp:v2
```

The directory must contain a `Dockerfile`, and `-t` (the image name) is required. Build output is shown, and failures are reported plainly.

### run — run a container

```sh
docklite run nginx
docklite run --name api -p 8080:80 -e MODE=prod nginx
docklite run --rm alpine
```

Runs the container in the background and prints the new container id. `-p HOST:CONTAINER` and `-e KEY=VALUE` are repeatable. `--rm` removes the container when it exits.

### stop — stop a container

```sh
docklite stop api
```

### rm — remove a container

```sh
docklite rm api
docklite rm --force api
```

A running container is refused unless `--force` is given. This is the only force flag in DockLite.

### logs — read container logs

```sh
docklite logs api
docklite logs api --tail 50
```

### info — check the Docker install

```sh
docklite info
```

Reports whether docker was found, its version, and whether the daemon answers.

## Global options

- `--quiet`: less output.

## Scope and safety notes

- DockLite only wraps everyday container work: ps, images, build, run, stop, rm, logs, info.
- No prune commands. No volume removal. Nothing deletes data in bulk.
- The only force flag is the explicit `rm --force`, and `rm` refuses a running container without it.
- The only external program it runs is `docker`.
- Errors are plain messages on stderr with a non-zero exit code. No tracebacks for expected failures, such as a missing docker or a missing container.

## Known limits

- One Docker host: the default docker context and socket. No remote hosts, no Compose, no swarm.
- `run` covers the common options only (name, ports, env, auto-remove). Anything richer belongs in the full `docker` CLI.

## Design rules

- Small: one job, the everyday container loop.
- Fast: one docker call per command, no startup weight.
- Scriptable: tables on stdout, `--quiet`, non-zero exit codes, errors on stderr.

## License

MIT, copyright Sean Shaffer.
