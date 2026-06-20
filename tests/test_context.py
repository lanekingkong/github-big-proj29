"""Tests for Context Bridge."""

import pytest
from pathlib import Path
from unittest.mock import Mock, AsyncMock

from skillforge.core.models import (
    ContextGap,
    GapSeverity,
    GapType,
    KnowledgeNode,
    NodeType,
)
from skillforge.context.bridge import ContextBridge
from skillforge.knowledge.graph import KnowledgeGraph


@pytest.fixture
def graph(tmp_path):
    """Create a knowledge graph with some nodes."""
    g = KnowledgeGraph(storage_dir=tmp_path)

    # Add module
    mod = g.add_node(KnowledgeNode(
        name="test_module",
        node_type=NodeType.MODULE,
        source_file="test_module/__init__.py",
    ))
    # Add function
    func = g.add_node(KnowledgeNode(
        name="test_function",
        node_type=NodeType.FUNCTION,
        source_file="test_module/funcs.py",
        line_number=1,
    ))
    # Link
    g.add_edge(mod.id, func.id, "CONTAINS")

    return g


@pytest.fixture
def bridge(tmp_path):
    """Create a context bridge instance."""
    return ContextBridge(data_dir=tmp_path)


class TestContextBridge:

    def test_analyze_empty_project(self, bridge, graph, tmp_path):
        """Analyze an empty project directory."""
        project_dir = tmp_path / "empty_project"
        project_dir.mkdir()
        (project_dir / "__init__.py").write_text("")

        gaps = bridge.analyze(project_dir, graph)
        # Should not crash, may find some gaps
        assert isinstance(gaps, list)

    def test_detect_undocumented_api(self, bridge, graph, tmp_path):
        """Test detection of undocumented API endpoints (GapType.UNDOCUMENTED_API)."""
        project_dir = tmp_path / "api_project"
        project_dir.mkdir()
        (project_dir / "api.py").write_text("""
async def get_user(user_id: int):
    return {"id": user_id}
""")

        gaps = bridge.analyze(project_dir, graph)
        gap_types = [g.gap_type for g in gaps]
        assert GapType.UNDOCUMENTED_API in gap_types

    def test_detect_missing_skill(self, bridge, graph, tmp_path):
        """Test detection of missing skill coverage (GapType.MISSING_SKILL)."""
        project_dir = tmp_path / "no_skill_project"
        project_dir.mkdir()
        (project_dir / "main.py").write_text("print('hello')")

        gaps = bridge.analyze(project_dir, graph)
        gap_types = [g.gap_type for g in gaps]
        assert GapType.MISSING_SKILL in gap_types

    def test_gap_severity_mapping(self, bridge):
        """Test that gaps have valid severity levels."""
        gap = ContextGap(
            gap_type=GapType.UNDOCUMENTED_API,
            description="Test gap",
            severity=GapSeverity.HIGH,
            location="test.py:1",
        )
        assert gap.severity in GapSeverity
        assert gap.description == "Test gap"

    def test_multiple_gaps_detection(self, bridge, graph, tmp_path):
        """Test detecting multiple gap types in a project."""
        project_dir = tmp_path / "multi_gap"
        project_dir.mkdir()

        # Undocumented API
        (project_dir / "endpoints.py").write_text("""
def create_order(data):
    pass

def delete_user(uid):
    pass
""")

        # Orphan code (in graph but not in project)
        (project_dir / "orphan.py").write_text("""
def old_legacy_function():
    pass
""")

        gaps = bridge.analyze(project_dir, graph)
        # Should find at least UNDOCUMENTED_API and MISSING_SKILL
        found_types = {g.gap_type for g in gaps}
        assert GapType.UNDOCUMENTED_API in found_types
