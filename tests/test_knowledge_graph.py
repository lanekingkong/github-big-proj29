"""Tests for Knowledge Graph."""

import pytest
from pathlib import Path

from skillforge.core.models import (
    KnowledgeNode,
    KnowledgeEdge,
    NodeType,
    RelationType,
)
from skillforge.knowledge.graph import KnowledgeGraph


@pytest.fixture
def graph(tmp_path):
    """Create a temporary knowledge graph."""
    g = KnowledgeGraph(storage_dir=tmp_path)
    return g


class TestKnowledgeGraph:
    """Knowledge graph CRUD and traversal tests."""

    def test_add_node(self, graph):
        node = KnowledgeNode(
            name="test_function",
            node_type=NodeType.FUNCTION,
            source_file="test.py",
            line_number=10,
        )
        added = graph.add_node(node)
        assert added.id is not None
        assert added.name == "test_function"

    def test_get_node(self, graph):
        node = graph.add_node(KnowledgeNode(
            name="get_node_test",
            node_type=NodeType.MODULE,
            source_file="module.py",
        ))
        retrieved = graph.get_node(node.id)
        assert retrieved is not None
        assert retrieved.name == "get_node_test"

    def test_get_nonexistent_node(self, graph):
        result = graph.get_node("nonexistent")
        assert result is None

    def test_add_edge(self, graph):
        n1 = graph.add_node(KnowledgeNode(name="caller", node_type=NodeType.FUNCTION))
        n2 = graph.add_node(KnowledgeNode(name="callee", node_type=NodeType.FUNCTION))

        edge = graph.add_edge(n1.id, n2.id, RelationType.CALLS)
        assert edge is not None
        assert edge.source_id == n1.id
        assert edge.target_id == n2.id

    def test_get_neighbors(self, graph):
        center = graph.add_node(KnowledgeNode(name="center", node_type=NodeType.CLASS))
        for i in range(5):
            neighbor = graph.add_node(KnowledgeNode(
                name=f"neighbor_{i}",
                node_type=NodeType.FUNCTION,
            ))
            graph.add_edge(center.id, neighbor.id, RelationType.CONTAINS)

        neighbors = graph.get_neighbors(center.id)
        assert len(neighbors) == 5

    def test_find_path(self, graph):
        n1 = graph.add_node(KnowledgeNode(name="start", node_type=NodeType.FUNCTION))
        n2 = graph.add_node(KnowledgeNode(name="middle", node_type=NodeType.MODULE))
        n3 = graph.add_node(KnowledgeNode(name="end", node_type=NodeType.FUNCTION))

        graph.add_edge(n1.id, n2.id, RelationType.IMPORTS)
        graph.add_edge(n2.id, n3.id, RelationType.CALLS)

        path = graph.find_path(n1.id, n3.id)
        assert path is not None
        assert len(path) == 3
        assert path[0].name == "start"
        assert path[1].name == "middle"
        assert path[2].name == "end"

    def test_no_path(self, graph):
        n1 = graph.add_node(KnowledgeNode(name="isolated_1", node_type=NodeType.FUNCTION))
        n2 = graph.add_node(KnowledgeNode(name="isolated_2", node_type=NodeType.FUNCTION))

        path = graph.find_path(n1.id, n2.id)
        assert path is None

    def test_remove_node(self, graph):
        node = graph.add_node(KnowledgeNode(name="removable", node_type=NodeType.FUNCTION))
        assert graph.remove_node(node.id) is True
        assert graph.get_node(node.id) is None

    def test_remove_node_cascades_edges(self, graph):
        n1 = graph.add_node(KnowledgeNode(name="n1", node_type=NodeType.FUNCTION))
        n2 = graph.add_node(KnowledgeNode(name="n2", node_type=NodeType.FUNCTION))
        graph.add_edge(n1.id, n2.id, RelationType.CALLS)

        graph.remove_node(n1.id)
        # n2 should still exist but edge should be gone
        assert graph.get_node(n2.id) is not None
        assert len(graph.get_neighbors(n2.id)) == 0

    def test_get_nodes_by_type(self, graph):
        graph.add_node(KnowledgeNode(name="f1", node_type=NodeType.FUNCTION))
        graph.add_node(KnowledgeNode(name="f2", node_type=NodeType.FUNCTION))
        graph.add_node(KnowledgeNode(name="c1", node_type=NodeType.CLASS))

        functions = graph.get_nodes_by_type(NodeType.FUNCTION)
        assert len(functions) == 2

        classes = graph.get_nodes_by_type(NodeType.CLASS)
        assert len(classes) == 1

    def test_subgraph(self, graph):
        nodes = []
        for i in range(4):
            nodes.append(graph.add_node(KnowledgeNode(
                name=f"sg_{i}",
                node_type=NodeType.FUNCTION,
            )))
        graph.add_edge(nodes[0].id, nodes[1].id, RelationType.CALLS)
        graph.add_edge(nodes[1].id, nodes[2].id, RelationType.CALLS)

        sub = graph.get_subgraph([nodes[0].id, nodes[1].id, nodes[2].id])
        assert sub is not None
        assert len(sub.nodes) == 3
        assert len(sub.edges) == 2

    def test_stats(self, graph):
        for i in range(5):
            n = graph.add_node(KnowledgeNode(
                name=f"stat_{i}",
                node_type=NodeType.FUNCTION if i % 2 == 0 else NodeType.CLASS,
            ))
            if i > 0:
                graph.add_edge(f"stat_{i-1}", n.id, RelationType.CALLS)

        stats = graph.stats()
        assert stats.node_count == 5
        assert stats.edge_count == 4
        assert stats.density > 0

    def test_cycle_detection(self, graph):
        n1 = graph.add_node(KnowledgeNode(name="c1", node_type=NodeType.FUNCTION))
        n2 = graph.add_node(KnowledgeNode(name="c2", node_type=NodeType.FUNCTION))
        n3 = graph.add_node(KnowledgeNode(name="c3", node_type=NodeType.FUNCTION))

        graph.add_edge(n1.id, n2.id, RelationType.CALLS)
        graph.add_edge(n2.id, n3.id, RelationType.CALLS)
        graph.add_edge(n3.id, n1.id, RelationType.CALLS)

        cycles = graph.detect_cycles()
        assert len(cycles) > 0
