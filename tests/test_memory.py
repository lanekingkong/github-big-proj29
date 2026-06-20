"""Tests for Memory Engine."""

import pytest
from pathlib import Path

from skillforge.memory.engine import MemoryEngine


@pytest.fixture
def memory(tmp_path):
    """Create a temporary memory engine."""
    return MemoryEngine(storage_dir=tmp_path)


class TestMemoryEngine:

    @pytest.mark.asyncio
    async def test_store_and_retrieve(self, memory):
        await memory.store(
            session_id="session-1",
            content="This is a test memory",
            tags=["test", "unit"],
            importance=0.8,
        )

        entries = await memory.retrieve(query="test memory")
        assert len(entries) == 1
        assert entries[0].content == "This is a test memory"

    @pytest.mark.asyncio
    async def test_retrieve_by_tags(self, memory):
        await memory.store(
            session_id="s1",
            content="Memory with tag A",
            tags=["tag-a"],
        )
        await memory.store(
            session_id="s1",
            content="Memory with tag B",
            tags=["tag-b"],
        )

        results = await memory.retrieve(tags=["tag-a"])
        assert len(results) == 1
        assert results[0].content == "Memory with tag A"

    @pytest.mark.asyncio
    async def test_retrieve_by_session(self, memory):
        await memory.store(
            session_id="session-x",
            content="X memory",
        )
        await memory.store(
            session_id="session-y",
            content="Y memory",
        )

        results = await memory.retrieve(session_id="session-x")
        assert len(results) == 1
        assert results[0].content == "X memory"

    @pytest.mark.asyncio
    async def test_importance_filtering(self, memory):
        await memory.store(
            session_id="s1",
            content="Low importance",
            importance=0.2,
        )
        await memory.store(
            session_id="s1",
            content="High importance",
            importance=0.9,
        )

        results = await memory.retrieve(min_importance=0.5)
        assert len(results) == 1
        assert "High" in results[0].content

    @pytest.mark.asyncio
    async def test_forget(self, memory):
        entry = await memory.store(
            session_id="s1",
            content="To be forgotten",
        )
        assert await memory.forget(entry.id) is True
        assert await memory.get(entry.id) is None

    @pytest.mark.asyncio
    async def test_get_nonexistent(self, memory):
        assert await memory.get("nonexistent") is None

    @pytest.mark.asyncio
    async def test_summarize_session(self, memory):
        for i in range(10):
            await memory.store(
                session_id="summary-session",
                content=f"Entry {i}: Some content here",
                importance=0.5,
            )
        summary = await memory.summarize_session("summary-session")
        assert summary is not None
        assert len(summary) > 0

    @pytest.mark.asyncio
    async def test_pattern_extraction(self, memory):
        for i in range(5):
            await memory.store(
                session_id="p",
                content=f"Pattern {i}",
                tags=["python", "coding"],
            )
            await memory.store(
                session_id="p",
                content=f"Pattern {i}b",
                tags=["react", "frontend"],
            )

        patterns = await memory.extract_patterns(min_occurrences=3)
        assert "python+coding" in patterns

    @pytest.mark.asyncio
    async def test_stats(self, memory):
        for i in range(10):
            await memory.store(
                session_id=f"s{i}",
                content=f"Stats entry {i}",
                importance=0.5,
            )

        stats = memory.stats()
        assert stats["total_entries"] == 10
        assert "avg_importance" in stats
