from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

import pytest

SCHEMA = """
CREATE TABLE schema_info (version INTEGER NOT NULL);
CREATE TABLE sources (
 source_id TEXT PRIMARY KEY, title TEXT NOT NULL, source_type TEXT NOT NULL,
 repository TEXT NOT NULL, locator TEXT NOT NULL, accessed_at TEXT NOT NULL,
 rights TEXT NOT NULL, metadata_json TEXT NOT NULL
);
CREATE TABLE assets (
 asset_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(source_id),
 sha256 TEXT NOT NULL, byte_length INTEGER NOT NULL CHECK(byte_length >= 0),
 media_type TEXT NOT NULL, original_uri TEXT NOT NULL, repository TEXT NOT NULL,
 shelfmark TEXT NOT NULL, folio TEXT NOT NULL, side TEXT NOT NULL,
 retrieved_at TEXT NOT NULL, rights TEXT NOT NULL, verification_status TEXT NOT NULL,
 width INTEGER, height INTEGER, metadata_json TEXT NOT NULL,
 UNIQUE(source_id, sha256, folio, side)
);
CREATE TABLE transformations (
 transformation_id TEXT PRIMARY KEY, input_asset_id TEXT NOT NULL REFERENCES assets(asset_id),
 output_asset_id TEXT NOT NULL REFERENCES assets(asset_id), operation TEXT NOT NULL,
 parameters_json TEXT NOT NULL, software TEXT NOT NULL, created_at TEXT NOT NULL,
 CHECK(input_asset_id <> output_asset_id)
);
CREATE TABLE research_events (
 event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL, entity_type TEXT NOT NULL,
 entity_id TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL,
 supersedes_event_id TEXT REFERENCES research_events(event_id)
);
"""

@pytest.fixture
def memory_root(tmp_path: Path) -> Path:
    root = tmp_path / "synthetic-memory"
    (root / "objects" / "sha256").mkdir(parents=True)
    db_path = root / "grimoria-memory.sqlite3"
    content = b"synthetic folio image bytes"
    digest = hashlib.sha256(content).hexdigest()
    blob = root / "objects" / "sha256" / digest[:2] / digest
    blob.parent.mkdir(parents=True)
    blob.write_bytes(content)
    with sqlite3.connect(db_path) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO schema_info VALUES (1)")
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?)", (
            "SRC-1", "Synthetic source", "manuscript", "Synthetic Repository",
            "urn:synthetic:source:1", "2026-01-01T00:00:00Z", "synthetic-only",
            json.dumps({"fixture": True}),
        ))
        db.execute("INSERT INTO assets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            "AST-1", "SRC-1", digest, len(content), "application/octet-stream",
            "urn:synthetic:asset:1", "Synthetic Repository", "SYNTH-1", "f. 1r",
            "recto", "2026-01-01T00:00:00Z", "synthetic-only", "registered",
            None, None, "{}",
        ))
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?)", (
            "SRC-2", "Second synthetic source", "catalogue", "Synthetic Repository",
            "urn:synthetic:source:2", "2026-01-02T00:00:00Z", "synthetic-only", "{}",
        ))
        for i in range(3):
            db.execute("INSERT INTO research_events VALUES (?,?,?,?,?,?,?)", (
                f"EV-{i}", "note", "fixture", "fixture-1",
                json.dumps({"index": i}), f"2026-01-0{i+1}T00:00:00Z", None,
            ))
    return root
