"""Read-only compatibility layer for Grimoria ResearchMemory v1."""

from .memory import AssetRecord, ReadOnlyResearchMemory, SchemaVersionError

__all__ = ["AssetRecord", "ReadOnlyResearchMemory", "SchemaVersionError"]
