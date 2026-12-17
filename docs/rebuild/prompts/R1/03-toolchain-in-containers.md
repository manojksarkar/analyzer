# 1.3 Toolchain in containers

**Release:** R1 · **Depends on:** 1.1, 0.4 · **Covers:** O-03 · **Estimate:** 2 days

## Goal
Let the worker container use the customer's compiler (armclang) and its headers from the host, read-only,
so the parse sees the same headers and macros as the real build.

## Context — read first
- `deploy/compose.yaml`, `deploy/worker.Dockerfile`, `analyzer/parse/compiler.py`, `analyzer/config/models.py` (`arm_compiler`)

## Files
- edit `deploy/compose.yaml`, `deploy/README.md`, `config/config.local.json.example`
- create `deploy/compose.toolchain.yaml` (an override file that adds the mount)

## Steps
1. `compose.toolchain.yaml` mounts `${ARM_COMPILER_DIR}` read-only at `/opt/armclang` in the worker only.
2. The example server config sets `arm_compiler.path` to `/opt/armclang/bin/armclang`.
3. If the compiler is a Windows build, document in `deploy/README.md` that a Linux build of the same version is
   needed in the container, and that without it the parse runs with libclang's headers only (and `doctor` warns).
4. `doctor` (task 1.2) already checks the path; make sure its message names the mount variable when the path is missing.

## Do not
- copy the compiler into the image.
- mount it writable.

## Passing criteria
1. `docker compose -f deploy/compose.yaml -f deploy/compose.toolchain.yaml config` shows the read-only mount on the worker only.
2. With a Linux armclang available, `analyzer doctor` in the worker reports the compiler OK; without it, the warning names `ARM_COMPILER_DIR` (show both, or explain which one you could not run).
3. A run of the sample's armclang core on staging (or locally with compose) logs the compiler's include directories in the parse summary.
