import hashlib
import sqlite3

import pytest

from grimoria_read_api import ReadOnlyResearchMemory, SchemaVersionError


def test_open_and_read_records(memory_root):
    with ReadOnlyResearchMemory(memory_root) as memory:
        source = memory.get_source("SRC-1")
        asset = memory.get_asset("AST-1")
        assert source["metadata"] == {"fixture": True}
        assert asset.sha256 == hashlib.sha256(b"synthetic folio image bytes").hexdigest()
        assert asset.byte_length == len(b"synthetic folio image bytes")
        assert memory.get_asset_with_source("AST-1")["source"]["source_id"] == "SRC-1"
        assert memory.get_transformation("missing") is None
        assert memory.get_event("EV-1")["payload"] == {"index": 1}


def test_reader_does_not_change_database_or_filesystem(memory_root):
    db_path = memory_root / "grimoria-memory.sqlite3"
    before = db_path.read_bytes()
    files_before = sorted(str(p.relative_to(memory_root)) for p in memory_root.rglob("*"))
    ReadOnlyResearchMemory(memory_root)
    after = db_path.read_bytes()
    files_after = sorted(str(p.relative_to(memory_root)) for p in memory_root.rglob("*"))
    assert before == after
    assert files_before == files_after


def test_sqlite_write_is_rejected_by_read_only_uri(memory_root):
    memory = ReadOnlyResearchMemory(memory_root)
    with pytest.raises(sqlite3.OperationalError):
        with memory._connect() as db:
            db.execute("INSERT INTO sources VALUES ('X','x','x','x','x','x','x','{}')")


def test_no_schema_initialization_for_missing_database(tmp_path):
    root = tmp_path / "does-not-exist"
    with pytest.raises(FileNotFoundError):
        ReadOnlyResearchMemory(root)
    assert not root.exists()


def test_schema_version_mismatch_is_rejected(memory_root):
    db_path = memory_root / "grimoria-memory.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.execute("UPDATE schema_info SET version=99")
    with pytest.raises(SchemaVersionError):
        ReadOnlyResearchMemory(memory_root)


def test_keyset_pagination_is_stable(memory_root):
    with ReadOnlyResearchMemory(memory_root) as memory:
        first = memory.list_sources(limit=1)
        second = memory.list_sources(limit=1, after_id=first["next_cursor"])
        assert [x["source_id"] for x in first["items"] + second["items"]] == ["SRC-1", "SRC-2"]
        events1 = memory.list_events(limit=1)
        events2 = memory.list_events(limit=1, after=events1["next_cursor"])
        assert events1["items"][0]["event_id"] == "EV-0"
        assert events2["items"][0]["event_id"] == "EV-1"


def test_invalid_page_size_rejected(memory_root):
    with ReadOnlyResearchMemory(memory_root) as memory:
        with pytest.raises(ValueError):
            memory.list_assets(limit=0)


def test_asset_bytes_and_integrity(memory_root):
    with ReadOnlyResearchMemory(memory_root) as memory:
        assert memory.read_asset_bytes("AST-1") == b"synthetic folio image bytes"
        assert memory.verify_asset("AST-1") == []
        assert memory.verify_assets() == []


def test_missing_blob_reported(memory_root):
    with ReadOnlyResearchMemory(memory_root) as memory:
        asset = memory.get_asset("AST-1")
        (memory.objects / asset.sha256[:2] / asset.sha256).unlink()
        assert memory.verify_asset("AST-1") == [
            {"asset_id": "AST-1", "problem": "missing_blob"}
        ]


def test_duplicates_are_returned_not_merged(memory_root):
    with ReadOnlyResearchMemory(memory_root) as memory:
        assert [s["source_id"] for s in memory.find_sources_by_locator("urn:synthetic:source:1")] == ["SRC-1"]
        digest = memory.get_asset("AST-1").sha256
        assert [a.asset_id for a in memory.find_assets_by_sha256(digest)] == ["AST-1"]
