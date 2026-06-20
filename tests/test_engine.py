"""Tests for engine initialization and status."""

import pytest
from pathlib import Path

from skillforge.core.engine import SkillForgeEngine
from skillforge.core.config import Settings
from skillforge import __version__


class TestEngine:
    """Integration tests for the SkillForge engine."""

    @pytest.mark.asyncio
    async def test_engine_initialize(self, tmp_path):
        """Test engine initializes without errors."""
        settings = Settings(
            DATA_DIR=str(tmp_path),
            DATABASE_URL="sqlite+aiosqlite:///:memory:",
        )
        engine = SkillForgeEngine(settings=settings, data_dir=tmp_path)
        await engine.initialize()

        status = engine.status()
        assert status["version"] == __version__
        assert status["initialized"] is True
        assert "skills_count" in status
        assert "graph_nodes" in status

        await engine.close()

    @pytest.mark.asyncio
    async def test_engine_status_before_init(self, tmp_path):
        """Test status before initialization."""
        engine = SkillForgeEngine(data_dir=tmp_path)
        status = engine.status()
        assert status["initialized"] is False

    @pytest.mark.asyncio
    async def test_engine_close(self, tmp_path):
        """Test engine closes gracefully."""
        engine = SkillForgeEngine(data_dir=tmp_path)
        await engine.initialize()
        await engine.close()

        # Should be able to close again safely
        await engine.close()
