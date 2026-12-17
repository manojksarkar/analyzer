# 7.1 Offline bundle

**Release:** R7 · **Depends on:** 0.4, 1.3 · **Covers:** O-02 · **Estimate:** 2 days

## Goal
One bundle that installs the whole application on a machine with no network.

## Context — read first
- `deploy/*`, `OLD_REPO/docs/SETUP.md` section "Without internet"

## Files
- create `deploy/bundle/make_bundle.sh`, `deploy/bundle/install.sh`, `deploy/bundle/README.md`

## Steps
1. `make_bundle.sh <tag>`: `docker save` of every image at that tag (api, worker, broker, postgres), the compose files, config
   examples, the install script, and a SHA256SUMS file, into `analyzer-<tag>.tar.gz`.
2. `install.sh`: verify checksums, `docker load`, copy compose and configs to an install folder (never overwriting an existing
   `config.local.json`), run setup, start, run `analyzer doctor` in the worker and print its result.
3. Nothing in the running system downloads at run time (Mermaid, fonts, tiktoken data: all inside images).

## Do not
- include secrets or a filled `config.local.json`.

## Passing criteria
1. On a machine or VM with the network disabled (`docker network` none for the test or a firewall rule), `install.sh` completes and `doctor` reports OK except the LLM endpoints (report how you isolated the network).
2. `shellcheck deploy/bundle/*.sh` reports nothing.
3. Running `install.sh` twice keeps the existing `config.local.json`.
