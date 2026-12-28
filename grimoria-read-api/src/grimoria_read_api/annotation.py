"""Read-only AnnotationHistory verification and replay compatibility."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from .memory import ReadOnlyResearchMemory

ENTITY_TYPE = "annotation_session"
SESSION_EVENT = "annotation_session_created"
ADJUDICATION_EVENT = "adjudication_recorded"


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(event_id: str, event_type: str, entity_type: str, entity_id: str,
            created_at: str, supersedes_event_id: str | None,
            previous_hash: str | None, record: dict[str, Any]) -> str:
    envelope = {
        "event_id": event_id,
        "event_type": event_type,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "created_at": created_at,
        "supersedes_event_id": supersedes_event_id,
        "previous_hash": previous_hash,
        "record": record,
    }
    return hashlib.sha256(_canonical(envelope).encode("utf-8")).hexdigest()


class ReadOnlyAnnotationHistory:
    """Read and replay one annotation session; intentionally has no append API."""

    def __init__(self, memory: ReadOnlyResearchMemory, session_id: str):
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError("session_id must be non-empty")
        self.memory = memory
        self.session_id = session_id

    def _events(self) -> list[dict[str, Any]]:
        rows = [
            row for row in self.memory.export_manifest()["research_events"]
            if row["entity_type"] == ENTITY_TYPE and row["entity_id"] == self.session_id
        ]
        return sorted(rows, key=lambda row: (row["created_at"], row["event_id"]))

    def verify_integrity(self) -> dict[str, Any]:
        events = self._events()
        previous_hash = None
        failures: list[dict[str, str]] = []
        latest_adjudication_id = None
        for index, row in enumerate(events):
            payload = row["payload"]
            integrity = payload.get("integrity", {})
            record = payload.get("record", {})
            expected_type = SESSION_EVENT if index == 0 else ADJUDICATION_EVENT
            expected_supersedes = None if index == 0 else latest_adjudication_id
            if row["event_type"] != expected_type:
                failures.append({"event_id": row["event_id"], "problem": "unexpected_event_type"})
            if row["supersedes_event_id"] != expected_supersedes:
                failures.append({"event_id": row["event_id"], "problem": "supersession_link_mismatch"})
            expected_record_type = "independent_annotation_session" if index == 0 else "adjudication"
            if record.get("record_type") != expected_record_type:
                failures.append({"event_id": row["event_id"], "problem": "record_type_mismatch"})
            if index > 0 and isinstance(record.get("event"), dict):
                latest_adjudication_id = record["event"].get("event_id")
            expected = _digest(
                row["event_id"], row["event_type"], row["entity_type"], row["entity_id"],
                row["created_at"], row["supersedes_event_id"], previous_hash, record,
            )
            if integrity.get("algorithm") != "sha256":
                failures.append({"event_id": row["event_id"], "problem": "unsupported_hash_algorithm"})
            if integrity.get("previous_hash") != previous_hash:
                failures.append({"event_id": row["event_id"], "problem": "previous_hash_mismatch"})
            if integrity.get("event_hash") != expected:
                failures.append({"event_id": row["event_id"], "problem": "event_hash_mismatch"})
            previous_hash = integrity.get("event_hash")
        return {
            "schema": "grimoria.annotation_history_integrity.v1",
            "session_id": self.session_id,
            "event_count": len(events),
            "valid": not failures and bool(events),
            "failures": failures,
            "latest_hash": previous_hash,
            "limitations": [
                "SHA-256 chaining detects altered events that remain in the session query; it is not a digital signature.",
                "Without an independently stored chain-head checkpoint, deletion of a trailing event cannot be detected from the remaining prefix alone.",
                "Because events are selected by entity_type and entity_id, changing a trailing event's identity fields can make it disappear from this session's query without invalidating the remaining prefix.",
                "A database administrator able to rewrite all rows and recompute the chain can defeat this check.",
                "The SQLite append-only triggers and this hash chain do not provide access control or trusted external timestamping.",
            ],
        }

    def replay(self, *, as_of_event_id: str | None = None) -> dict[str, Any]:
        integrity = self.verify_integrity()
        if not integrity["valid"]:
            raise ValueError("cannot replay annotation history with failed integrity verification")
        events = self._events()
        if not events or events[0]["event_type"] != SESSION_EVENT:
            raise ValueError("annotation session root event is missing")
        if as_of_event_id is not None:
            ids = [row["event_id"] for row in events]
            if as_of_event_id not in ids:
                raise ValueError("as_of_event_id is not part of this annotation history")
            events = events[:ids.index(as_of_event_id) + 1]
        session = events[0]["payload"]["record"]["session"]
        adjudications = []
        for row in events[1:]:
            record = row["payload"]["record"]
            if record.get("record_type") != "adjudication":
                raise ValueError("unexpected record type in annotation history")
            adjudications.append(record["event"])
        return {
            "schema": "grimoria.annotation_history_replay.v1",
            "session_id": self.session_id,
            "replayed_through_event_id": events[-1]["event_id"],
            "original_annotations": session["annotations"],
            "original_annotations_mutated": False,
            "disagreement_report": session["disagreement_report"],
            "adjudication_events": adjudications,
            "latest_adjudication_event_id": adjudications[-1]["event_id"] if adjudications else None,
            "current_adjudication": adjudications[-1] if adjudications else None,
            "integrity": integrity,
            "limitations": [
                "Replay reconstructs the recorded scholarly process, not historical truth.",
                "A correction supersedes the prior decision for current-state display but never deletes it from the event history.",
            ],
        }
