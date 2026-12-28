# Compatibility notes against Grimoria source

Source reviewed from `fufek/hyperversal-v`:

- `hv5/grimoria_memory.py`, branch `experiment/grimoria-research-memory`, blob `c6c36db22981863718364ccbcfbca8fc272107e8a658c848c258a1a6e2ec6b4a`.
- `hv5/grimoria_annotation_memory.py`, branch `experiment/annotation-history-boundary-audit`, blob `ebea35e5b1535e5c8739174de81fc79c40eba3bb78d4aae8c35b7dcaf48a7dd8`.
- `hv5/grimoria_annotation_sessions.py`, same annotation-history branch, blob `ac6ce49036fec9df344a04b46aacfcb159ade10535636c4f2a325f1e3b290127`.

Confirmed constraints reflected here:

- schema version is 1; tables are `schema_info`, `sources`, `assets`, `transformations`, `research_events`.
- only explicit memory dataclass is `AssetRecord`.
- `verify_assets()` returns `list[dict[str,str]]` with issue codes `missing_blob`, `byte_length_mismatch`, `sha256_mismatch`.
- manifest event ordering is `(created_at,event_id)`; annotation history filters `entity_type=annotation_session` and matching `entity_id`, then sorts the same way.
- the original `ResearchMemory` constructor creates directories and initializes schema, so it is deliberately not used here.
- the original annotation hash chain is not a signature and cannot detect deletion of the terminal event without an independently stored chain-head checkpoint.

No source database, real asset, manuscript record, or production repository was opened or modified by the tests. All fixtures are explicitly synthetic.
