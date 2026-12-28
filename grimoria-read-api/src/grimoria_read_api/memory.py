"""Strictly read-only access to the Grimoria ResearchMemory v1 SQLite store.

The schema and AssetRecord shape mirror hv5/grimoria_memory.py. This module
never initializes a schema, creates directories, or opens a writable handle.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any
from urllib.parse import quote

SCHEMA_VERSION = 1
SCHEMA_NAME = "grimoria.research_memory.v1"


class SchemaVersionError(RuntimeError):
    """The database is not a supported ResearchMemory v1 database."""


@dataclass(frozen=True)
class AssetRecord:
    asset_id: str
    source_id: str
    sha256: str
    byte_length: int
    media_type: str
    original_uri: str
    repository: str
    shelfmark: str
    folio: str
    side: str
    retrieved_at: str
    rights: str
    verification_status: str
    width: int | None = None
    height: int | None = None
    metadata: dict[str, Any] | None = None


def _decode_json(value: str, field: str) -> Any:
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON stored in {field}") from exc


class ReadOnlyResearchMemory:
    """Read-only reader for a ResearchMemory root directory.

    Opening the reader has no schema or filesystem side effects. The database
    must already exist and have exactly one schema_info row with version 1.
    """

    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        self.database = self.root / "grimoria-memory.sqlite3"
        self.objects = self.root / "objects" / "sha256"
        if not self.database.is_file():
            raise FileNotFoundError(self.database)
        # pathlib.as_uri performs correct path escaping, including spaces.
        self._uri = self.database.as_uri() + "?mode=ro"
        self._validate_schema()

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._uri, uri=True)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def close(self) -> None:
        """Compatibility no-op: connections are scoped to each operation."""

    def __enter__(self) -> "ReadOnlyResearchMemory":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _validate_schema(self) -> None:
        try:
            with self._connect() as db:
                tables = {row["name"] for row in db.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )}
                required = {"schema_info", "sources", "assets", "transformations", "research_events"}
                missing = required - tables
                if missing:
                    raise SchemaVersionError(f"missing ResearchMemory tables: {sorted(missing)}")
                versions = [row["version"] for row in db.execute(
                    "SELECT version FROM schema_info"
                )]
        except sqlite3.DatabaseError as exc:
            raise SchemaVersionError("database is not a readable ResearchMemory SQLite store") from exc
        if len(versions) != 1 or versions[0] != SCHEMA_VERSION:
            raise SchemaVersionError(
                f"expected exactly one schema version {SCHEMA_VERSION}; found {versions!r}"
            )

    @staticmethod
    def _dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
        return dict(row) if row is not None else None

    @staticmethod
    def _expand_json(item: dict[str, Any]) -> dict[str, Any]:
        result = dict(item)
        for key in tuple(result):
            if key.endswith("_json"):
                result[key[:-5]] = _decode_json(result.pop(key), key)
        return result

    def _one(self, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(sql, params).fetchone()
            return self._expand_json(dict(row)) if row is not None else None

    def get_source(self, source_id: str) -> dict[str, Any] | None:
        return self._one("SELECT * FROM sources WHERE source_id = ?", (source_id,))

    def get_asset(self, asset_id: str) -> AssetRecord | None:
        item = self._one("SELECT * FROM assets WHERE asset_id = ?", (asset_id,))
        if item is None:
            return None
        return AssetRecord(**{key: item[key] for key in AssetRecord.__dataclass_fields__})

    def get_transformation(self, transformation_id: str) -> dict[str, Any] | None:
        return self._one(
            "SELECT * FROM transformations WHERE transformation_id = ?",
            (transformation_id,),
        )

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        return self._one("SELECT * FROM research_events WHERE event_id = ?", (event_id,))

    def _page(self, table: str, key: str, limit: int, after: str | None,
              order: str | None = None) -> dict[str, Any]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer from 1 to 1000")
        ordering = order or key
        where = f" WHERE {key} > ?" if after is not None else ""
        params: tuple[Any, ...] = (after, limit + 1) if after is not None else (limit + 1,)
        with self._connect() as db:
            rows = db.execute(
                f"SELECT * FROM {table}{where} ORDER BY {ordering} LIMIT ?", params
            ).fetchall()
        has_more = len(rows) > limit
        selected = rows[:limit]
        items = [self._expand_json(dict(row)) for row in selected]
        return {
            "items": items,
            "next_cursor": selected[-1][key] if has_more and selected else None,
        }

    def list_sources(self, *, limit: int = 100, after_id: str | None = None) -> dict[str, Any]:
        return self._page("sources", "source_id", limit, after_id)

    def list_assets(self, *, limit: int = 100, after_id: str | None = None) -> dict[str, Any]:
        return self._page("assets", "asset_id", limit, after_id)

    def list_transformations(self, *, limit: int = 100,
                             after_id: str | None = None) -> dict[str, Any]:
        return self._page("transformations", "transformation_id", limit, after_id)

    def list_events(self, *, limit: int = 100,
                    after: tuple[str, str] | None = None) -> dict[str, Any]:
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer from 1 to 1000")
        if after is None:
            sql = "SELECT * FROM research_events ORDER BY created_at, event_id LIMIT ?"
            params: tuple[Any, ...] = (limit + 1,)
        else:
            sql = ("SELECT * FROM research_events WHERE (created_at, event_id) > (?, ?) "
                   "ORDER BY created_at, event_id LIMIT ?")
            params = (after[0], after[1], limit + 1)
        with self._connect() as db:
            rows = db.execute(sql, params).fetchall()
        has_more = len(rows) > limit
        selected = rows[:limit]
        items = [self._expand_json(dict(row)) for row in selected]
        cursor = (selected[-1]["created_at"], selected[-1]["event_id"]) if has_more and selected else None
        return {"items": items, "next_cursor": cursor}

    def find_sources_by_locator(self, locator: str) -> list[dict[str, Any]]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM sources WHERE locator = ? ORDER BY source_id", (locator,)
            ).fetchall()
        return [self._expand_json(dict(row)) for row in rows]

    def find_assets_by_sha256(self, sha256: str) -> list[AssetRecord]:
        with self._connect() as db:
            rows = db.execute(
                "SELECT * FROM assets WHERE sha256 = ? ORDER BY asset_id", (sha256,)
            ).fetchall()
        return [
            AssetRecord(**{key: self._expand_json(dict(row))[key]
                           for key in AssetRecord.__dataclass_fields__})
            for row in rows
        ]

    def get_asset_with_source(self, asset_id: str) -> dict[str, Any] | None:
        asset = self.get_asset(asset_id)
        if asset is None:
            return None
        return {"asset": asset, "source": self.get_source(asset.source_id)}

    def read_asset_bytes(self, asset_id: str) -> bytes:
        asset = self.get_asset(asset_id)
        if asset is None:
            raise KeyError(asset_id)
        path = self.objects / asset.sha256[:2] / asset.sha256
        return path.read_bytes()

    def verify_asset(self, asset_id: str) -> list[dict[str, str]]:
        asset = self.get_asset(asset_id)
        if asset is None:
            raise KeyError(asset_id)
        path = self.objects / asset.sha256[:2] / asset.sha256
        if not path.is_file():
            return [{"asset_id": asset_id, "problem": "missing_blob"}]
        content = path.read_bytes()
        if len(content) != asset.byte_length:
            return [{"asset_id": asset_id, "problem": "byte_length_mismatch"}]
        if hashlib.sha256(content).hexdigest() != asset.sha256:
            return [{"asset_id": asset_id, "problem": "sha256_mismatch"}]
        return []

    def verify_assets(self) -> list[dict[str, str]]:
        """Preserve the existing ResearchMemory.verify_assets return contract."""
        failures: list[dict[str, str]] = []
        cursor: str | None = None
        while True:
            page = self.list_assets(limit=1000, after_id=cursor)
            for item in page["items"]:
                failures.extend(self.verify_asset(item["asset_id"]))
            cursor = page["next_cursor"]
            if cursor is None:
                return failures

    def export_manifest(self) -> dict[str, Any]:
        """Return the same top-level manifest schema and deterministic row order."""
        with self._connect() as db:
            result: dict[str, Any] = {"schema": SCHEMA_NAME}
            for table in ("sources", "assets", "transformations", "research_events"):
                ordering = "created_at, event_id" if table == "research_events" else "1"
                rows = db.execute(f"SELECT * FROM {table} ORDER BY {ordering}").fetchall()
                result[table] = [self._expand_json(dict(row)) for row in rows]
        return result
