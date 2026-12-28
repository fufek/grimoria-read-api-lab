import hashlib
import json
import sqlite3

from grimoria_read_api import ReadOnlyResearchMemory
from grimoria_read_api.annotation import ReadOnlyAnnotationHistory, _digest


def test_annotation_history_verifies_and_replays(memory_root):
    session_id = "SESSION-SYNTH-1"
    created_at = "2026-01-04T00:00:00+00:00"
    record = {
        "record_type": "independent_annotation_session",
        "session": {
            "session_id": session_id,
            "material_id": "SYNTH-MATERIAL",
            "annotations": [{"annotation_id": "ANN-1", "annotator_id": "A"}],
            "disagreement_report": {"status": "insufficient_independent_annotations"},
        },
    }
    event_hash = _digest(
        "ROOT-1", "annotation_session_created", "annotation_session",
        session_id, created_at, None, None, record,
    )
    payload = {
        "schema": "grimoria.annotation_history.v1",
        "record": record,
        "integrity": {"algorithm": "sha256", "previous_hash": None, "event_hash": event_hash},
    }
    with sqlite3.connect(memory_root / "grimoria-memory.sqlite3") as db:
        db.execute("INSERT INTO research_events VALUES (?,?,?,?,?,?,?)", (
            "ROOT-1", "annotation_session_created", "annotation_session",
            session_id, json.dumps(payload), created_at, None,
        ))
    with ReadOnlyResearchMemory(memory_root) as memory:
        history = ReadOnlyAnnotationHistory(memory, session_id)
        integrity = history.verify_integrity()
        replay = history.replay()
    assert integrity["valid"] is True
    assert replay["original_annotations_mutated"] is False
    assert replay["original_annotations"][0]["annotation_id"] == "ANN-1"
