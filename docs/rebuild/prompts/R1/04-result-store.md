# 1.4 Result store and cache keys

**Release:** R1 · **Depends on:** 0.3 · **Covers:** F-05 · **Estimate:** 3 days

## Goal
One place to store every derived result under a hash of its inputs, and pictures and Word files by
content hash, so any task whose inputs did not change is skipped.

## Context — read first
- `docs/rebuild/GROUND_RULES.md`, rows "Storage" and "Cache key"
- `analyzer/db/schema.py`, `analyzer/db/setup.py`, `analyzer/config/models.py` (`paths.workspaces`)

## Files
- create `analyzer/store/__init__.py`, `analyzer/store/keys.py`, `analyzer/store/results.py`, `analyzer/store/blobs.py`
- create migration `0003_results_blobs.py` (tables `results`, `blobs`, `version_results`)
- create `tests/unit/test_store.py`

## Steps
1. `keys.py`: `canonical_json(value) -> bytes` (sorted keys, no spaces, UTF-8, floats rejected unless finite);
   `input_key(kind: str, *parts: object) -> str` = sha256 hex of canonical JSON of `[kind, parts...]`.
2. `results` table: (kind, key) primary key, value JSON, created_at. `ResultStore.get(kind, key) -> dict | None`;
   `put(kind, key, value) -> bool` (False when it already existed; never overwrites).
3. `version_results`: (version_id, kind, item_id) -> key. `link(version_id, kind, item_id, key)` and
   `items(version_id, kind) -> dict[item_id, value]`: a version is a set of pointers to results.
4. `blobs.py`: `BlobStore(root: Path)`: `put(data: bytes, media_type: str) -> str` writes to
   `root/aa/bb/<sha256>` atomically (temp file then rename) and records the row; `open(sha) -> BinaryIO`; `path(sha) -> Path`.
5. All writes are idempotent; two processes putting the same key at once both succeed (catch the unique-key error).

## Do not
- include time, paths of the machine, or the version id in an input key.
- delete results; clean-up comes in task 7.4.

## Passing criteria
1. `pytest tests/unit/test_store.py -q` passes with tests for: key independent of dict order; different kinds give different keys;
   put twice returns False the second time and keeps the first value; concurrent puts (two threads) both succeed; a blob
   written twice is stored once; a crash between write and rename leaves no partial blob (simulate by raising).
2. The same tests pass on PostgreSQL when `TEST_DATABASE_URL` is set (report whether run).
3. `mypy analyzer` passes.
