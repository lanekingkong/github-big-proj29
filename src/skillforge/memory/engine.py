"""Memory Engine — persistent storage for agent experiences and learning."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, Any, List
from collections import OrderedDict

from skillforge.core.models import MemoryEntry

logger = logging.getLogger(__name__)

# LRU cache with importance-based eviction
MAX_MEMORY_ENTRIES = 10000


class MemoryEngine:
    """
    Persistent memory engine for AI agent sessions.

    Stores conversation context, task results, and learned patterns.
    Supports importance-weighted retrieval, TTL expiration, and
    automatic summarization of older entries.

    Inspired by AgentMemory and Hermes Agent's adaptive learning loop.
    """

    def __init__(self, storage_dir: Path):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._entries: OrderedDict[str, MemoryEntry] = OrderedDict()
        self._index: Dict[str, List[str]] = defaultdict(list)

    async def initialize(self) -> None:
        """Load existing memories from disk."""
        for filepath in self.storage_dir.glob("memory_*.json"):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                entry = MemoryEntry(**data)
                self._entries[entry.id] = entry
                for tag in entry.tags:
                    self._index[tag].append(entry.id)
            except Exception as e:
                logger.warning(f"Failed to load memory: {filepath} → {e}")

        # Evict expired
        await self._evict_expired()
        logger.info(f"Memory engine initialized: {len(self._entries)} entries")

    async def close(self) -> None:
        """Persist all entries and close."""
        await self._persist_all()
        logger.info("Memory engine closed")

    # ─── CRUD Operations ─────────────────────────────────────────────────

    async def store(
        self,
        session_id: str,
        content: str,
        agent_id: Optional[str] = None,
        tags: Optional[List[str]] = None,
        importance: float = 0.5,
        ttl_seconds: Optional[int] = None,
    ) -> MemoryEntry:
        """Store a new memory entry."""
        entry = MemoryEntry(
            session_id=session_id,
            agent_id=agent_id,
            content=content,
            tags=tags or [],
            importance=importance,
            expires_at=(
                datetime.utcnow() + timedelta(seconds=ttl_seconds)
                if ttl_seconds
                else None
            ),
        )

        # Enforce size limit (LRU + low importance eviction)
        while len(self._entries) >= MAX_MEMORY_ENTRIES:
            await self._evict_lowest_importance()

        self._entries[entry.id] = entry
        for tag in entry.tags:
            self._index[tag].append(entry.id)

        await self._persist_entry(entry)
        return entry

    async def retrieve(
        self,
        query: Optional[str] = None,
        tags: Optional[List[str]] = None,
        session_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        min_importance: float = 0.0,
        max_results: int = 20,
    ) -> List[MemoryEntry]:
        """Retrieve memory entries matching criteria."""
        await self._evict_expired()

        results = list(self._entries.values())

        if tags:
            tag_ids = set()
            for tag in tags:
                tag_ids.update(self._index.get(tag, []))
            results = [e for e in results if e.id in tag_ids]

        if session_id:
            results = [e for e in results if e.session_id == session_id]

        if agent_id:
            results = [e for e in results if e.agent_id == agent_id]

        if min_importance > 0:
            results = [e for e in results if e.importance >= min_importance]

        # Score by query relevance (simple substring match)
        if query:
            query_lower = query.lower()
            scored = []
            for e in results:
                score = 0
                if query_lower in e.content.lower():
                    score += 1
                if query_lower in " ".join(e.tags).lower():
                    score += 2
                if e.summary and query_lower in e.summary.lower():
                    score += 3
                if score > 0:
                    scored.append((score * e.importance, e))
            scored.sort(key=lambda x: x[0], reverse=True)
            results = [e for _, e in scored]

        # Sort by importance + recency
        results.sort(key=lambda e: (e.importance, e.created_at.timestamp()), reverse=True)

        return results[:max_results]

    async def get(self, entry_id: str) -> Optional[MemoryEntry]:
        """Get a specific memory entry by ID."""
        return self._entries.get(entry_id)

    async def forget(self, entry_id: str) -> bool:
        """Delete a memory entry."""
        entry = self._entries.pop(entry_id, None)
        if entry:
            for tag in entry.tags:
                if tag in self._index and entry_id in self._index[tag]:
                    self._index[tag].remove(entry_id)
            # Delete file
            filepath = self.storage_dir / f"memory_{entry_id[:8]}.json"
            if filepath.exists():
                filepath.unlink()
            return True
        return False

    async def summarize_session(self, session_id: str) -> Optional[str]:
        """Generate a summary for a session."""
        entries = await self.retrieve(session_id=session_id)
        if not entries:
            return None

        # Simple summary: concatenate first 200 chars of each entry
        parts = []
        for entry in sorted(entries, key=lambda e: e.created_at):
            parts.append(entry.content[:200])

        summary = " | ".join(parts[:5])
        return summary[:500]

    async def extract_patterns(self, min_occurrences: int = 3) -> List[str]:
        """Extract recurring patterns from memory (skill auto-generation)."""
        # Count tag co-occurrences
        tag_pairs: Dict[str, int] = {}
        for entry in self._entries.values():
            for i, tag1 in enumerate(entry.tags):
                for tag2 in entry.tags[i + 1 :]:
                    pair = f"{tag1}+{tag2}"
                    tag_pairs[pair] = tag_pairs.get(pair, 0) + 1

        # Return patterns that appear frequently
        patterns = [
            pair for pair, count in tag_pairs.items()
            if count >= min_occurrences
        ]
        return patterns

    # ─── Internal ───────────────────────────────────────────────────────

    async def _evict_expired(self) -> None:
        """Remove expired entries."""
        now = datetime.utcnow()
        expired = [
            eid
            for eid, entry in self._entries.items()
            if entry.expires_at and entry.expires_at < now
        ]
        for eid in expired:
            await self.forget(eid)
        if expired:
            logger.debug(f"Evicted {len(expired)} expired memories")

    async def _evict_lowest_importance(self) -> None:
        """Evict the lowest-importance entry."""
        if not self._entries:
            return

        lowest = min(
            self._entries.values(),
            key=lambda e: (e.importance, e.created_at.timestamp()),
        )
        await self.forget(lowest.id)

    async def _persist_entry(self, entry: MemoryEntry) -> None:
        """Save a single entry to disk."""
        filepath = self.storage_dir / f"memory_{entry.id[:8]}.json"
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(entry.model_dump(), f, indent=2, default=str, ensure_ascii=False)

    async def _persist_all(self) -> None:
        """Save all entries to disk."""
        for entry in self._entries.values():
            await self._persist_entry(entry)

    def stats(self) -> Dict[str, Any]:
        """Get memory engine statistics."""
        return {
            "total_entries": len(self._entries),
            "indexed_tags": len(self._index),
            "oldest_entry": (
                min(e.created_at for e in self._entries.values()).isoformat()
                if self._entries else None
            ),
            "avg_importance": (
                sum(e.importance for e in self._entries.values()) / len(self._entries)
                if self._entries else 0
            ),
        }
