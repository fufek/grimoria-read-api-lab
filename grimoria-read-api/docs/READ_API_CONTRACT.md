# Read API Contract v1.0

Status: isolated experimental implementation target; not a production API commitment.

## Safety boundary

1. Open only an existing SQLite file with URI `mode=ro`.
2. Never invoke `ResearchMemory.__init__`, `_initialize`, DDL, migrations, or object-store creation.
3. Reject absent, malformed, or unsupported schema versions.
4. Do not write to the database or object store.
5. Keep original identifiers and all duplicate matches. Never merge by locator or digest.
6. Treat asset SHA-256 as byte identity, not proof of source authenticity.
7. Annotation replay reconstructs the recorded process, not historical truth.

## API

- `get_source(source_id)`
- `get_asset(asset_id)` -> existing `AssetRecord` field shape
- `get_transformation(transformation_id)`
- `get_event(event_id)`
- `list_sources/list_assets/list_transformations(limit, after_id)`
- `list_events(limit, after=(created_at,event_id))`
- `find_sources_by_locator(locator)`
- `find_assets_by_sha256(sha256)`
- `get_asset_with_source(asset_id)`
- `read_asset_bytes(asset_id)`
- `verify_asset(asset_id)`
- `verify_assets()` -> `list[dict[str,str]]`, preserving existing return shape
- `export_manifest()` -> `grimoria.research_memory.v1`
- `ReadOnlyAnnotationHistory.verify_integrity()` and `replay(as_of_event_id=...)`

Pagination uses deterministic keyset ordering. Source, asset and transformation pages sort by their primary identifiers; event pages sort by `(created_at,event_id)`. A next cursor is returned only when another page exists.

## Compatibility details

The source implementation stores JSON columns as `*_json`; read results expose decoded keys without the suffix, matching `export_manifest()`. Source, transformation and event records remain dictionaries. Asset records retain the `AssetRecord` dataclass shape.

The annotation adapter reads the same manifest ordering and event-selection fields as the existing `AnnotationHistory`. It intentionally exposes no append methods.
