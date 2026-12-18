# Changelog

## [Unreleased]

## [1.0.0] - 2026-12-18

### Added
- `ps` command: list containers in a table (id, name, image, status, ports); running only by default, `--all` for every container.
- `images` command: list images in a table (repository, tag, id, size).
- `build` command: build an image from a directory with a Dockerfile; `-t NAME` is required.
- `run` command: start a container in the background with `--name`, repeatable `-p HOST:CONTAINER` and `-e KEY=VALUE`, and `--rm`; prints the new container id.
- `stop` command: stop a container by name or id.
- `rm` command: remove a container by name or id; refuses a running container unless `--force` is given.
- `logs` command: print container logs, with `--tail N` for the last N lines.
- `info` command: report whether docker is found, its version, and whether the daemon answers.
- Safety by design: no prune commands, no volume removal, and no force flags except the explicit `rm --force`.
- Global `--quiet`.
- Plain error on stderr with a non-zero exit code when docker is missing; no tracebacks for expected errors.
- Python standard library only at runtime; docker is driven as an external binary via subprocess.

### Changed
-

### Deprecated
-

### Removed
-

### Fixed
-

### Security
-
