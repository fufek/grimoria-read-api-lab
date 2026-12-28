# Grimoria Read API Lab

Isolated, read-only compatibility laboratory for Grimoria ResearchMemory schema v1.

This package does not modify the existing `hyperversal-v` or `hv5-quantum-lab` repositories and does not migrate any real ResearchMemory database. Tests build temporary synthetic SQLite databases from the schema observed in `hv5/grimoria_memory.py`.

## Scope

- Open an existing ResearchMemory database using SQLite URI `mode=ro`.
- Verify schema version without running DDL or creating directories.
- Read source, asset, transformation and research-event records.
- Preserve the existing `AssetRecord` field shape and `verify_assets() -> list[dict[str, str]]` behavior.
- Read content-addressed asset bytes and verify SHA-256/byte length.
- Provide deterministic keyset pagination and duplicate lookups.
- Replay and verify AnnotationHistory records without write methods.

## Run locally

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

## Explicit non-goals

- No migration, schema initialization, writes, deletes, or repair.
- No automatic merging of duplicate sources or assets.
- No claims that hash chaining proves authorship, trusted time, or historical truth.
- No import of real manuscript data or existing user databases.

See [docs/READ_API_CONTRACT.md](docs/READ_API_CONTRACT.md) and [docs/COMPATIBILITY_NOTES.md](docs/COMPATIBILITY_NOTES.md).
