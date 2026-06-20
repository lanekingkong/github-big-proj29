"""Knowledge Graph — in-memory graph store for code, docs, and flows."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List, Set, Tuple
from collections import defaultdict

import networkx as nx

from skillforge.core.models import (
    KnowledgeNode,
    KnowledgeEdge,
    NodeType,
    RelationType,
    GraphStats,
)

logger = logging.getLogger(__name__)


class KnowledgeGraph:
    """
    Multi-dimensional knowledge graph for code, documentation, and workflows.

    Uses NetworkX as the in-memory graph engine.
    Supports node/edge CRUD, traversal queries, subgraph extraction, and statistics.
    """

    def __init__(self, storage_dir: Path):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.graph = nx.DiGraph()
        self._node_index: Dict[str, KnowledgeNode] = {}

    # ─── Node CRUD ───────────────────────────────────────────────────────

    def add_node(self, node: KnowledgeNode) -> KnowledgeNode:
        """Add or update a node in the graph."""
        self.graph.add_node(
            node.id,
            node_type=node.node_type.value,
            name=node.name,
            labels=node.labels,
            properties=node.properties,
            source_file=node.source_file,
        )
        self._node_index[node.id] = node
        return node

    def get_node(self, node_id: str) -> Optional[KnowledgeNode]:
        """Get a node by ID."""
        return self._node_index.get(node_id)

    def get_nodes_by_type(self, node_type: NodeType) -> List[KnowledgeNode]:
        """Get all nodes of a specific type."""
        return [
            n for n in self._node_index.values() if n.node_type == node_type
        ]

    def get_nodes_by_label(self, label: str) -> List[KnowledgeNode]:
        """Get all nodes with a specific label."""
        return [
            n for n in self._node_index.values() if label in n.labels
        ]

    def get_nodes_by_source(self, source_file: str) -> List[KnowledgeNode]:
        """Get all nodes from a specific source file."""
        return [
            n
            for n in self._node_index.values()
            if n.source_file and source_file in n.source_file
        ]

    def search_nodes(self, query: str) -> List[KnowledgeNode]:
        """Search nodes by name (case-insensitive)."""
        q = query.lower()
        return [
            n
            for n in self._node_index.values()
            if q in n.name.lower()
            or any(q in label.lower() for label in n.labels)
        ]

    def remove_node(self, node_id: str) -> bool:
        """Remove a node and its connected edges."""
        if node_id in self._node_index:
            self.graph.remove_node(node_id)
            del self._node_index[node_id]
            return True
        return False

    # ─── Edge CRUD ───────────────────────────────────────────────────────

    def add_edge(self, edge: KnowledgeEdge) -> KnowledgeEdge:
        """Add or update an edge between two nodes."""
        if edge.source_id not in self._node_index:
            raise ValueError(f"Source node not found: {edge.source_id}")
        if edge.target_id not in self._node_index:
            raise ValueError(f"Target node not found: {edge.target_id}")

        self.graph.add_edge(
            edge.source_id,
            edge.target_id,
            key=edge.id,
            relation=edge.relation.value,
            weight=edge.weight,
            properties=edge.properties,
        )
        return edge

    def get_edges(
        self,
        source_id: Optional[str] = None,
        target_id: Optional[str] = None,
        relation: Optional[RelationType] = None,
    ) -> List[KnowledgeEdge]:
        """Get edges with optional filters."""
        edges = []
        for u, v, key, data in self.graph.edges(keys=True, data=True):
            if source_id and u != source_id:
                continue
            if target_id and v != target_id:
                continue
            if relation and data.get("relation") != relation.value:
                continue

            edges.append(
                KnowledgeEdge(
                    id=str(key),
                    source_id=u,
                    target_id=v,
                    relation=RelationType(data["relation"]),
                    weight=data.get("weight", 1.0),
                    properties=data.get("properties", {}),
                )
            )
        return edges

    # ─── Traversal Queries ───────────────────────────────────────────────

    def get_neighbors(
        self, node_id: str, direction: str = "both", max_depth: int = 1
    ) -> List[KnowledgeNode]:
        """Get neighbor nodes up to max_depth hops."""
        if node_id not in self._node_index:
            return []

        neighbors: Set[str] = set()
        if direction in ("out", "both"):
            for _, v in nx.bfs_edges(self.graph, node_id, depth_limit=max_depth):
                neighbors.add(v)
        if direction in ("in", "both"):
            for u, _ in nx.bfs_edges(self.graph.reverse(), node_id, depth_limit=max_depth):
                neighbors.add(u)

        return [self._node_index[nid] for nid in neighbors if nid in self._node_index]

    def find_path(
        self, source_id: str, target_id: str
    ) -> Optional[List[KnowledgeNode]]:
        """Find the shortest path between two nodes."""
        try:
            path = nx.shortest_path(self.graph, source_id, target_id)
            return [self._node_index[nid] for nid in path]
        except nx.NetworkXNoPath:
            return None

    def get_subgraph(
        self, node_ids: List[str], depth: int = 1
    ) -> "KnowledgeGraph":
        """Extract a subgraph centered on given nodes."""
        subgraph = KnowledgeGraph(
            storage_dir=self.storage_dir / "subgraph"
        )

        included: Set[str] = set(node_ids)
        for nid in node_ids:
            neighbors = self.get_neighbors(nid, max_depth=depth)
            for n in neighbors:
                included.add(n.id)

        for nid in included:
            node = self._node_index.get(nid)
            if node:
                subgraph.add_node(node)

        # Copy edges
        for u, v, key, data in self.graph.edges(keys=True, data=True):
            if u in included and v in included:
                edge = KnowledgeEdge(
                    id=str(key),
                    source_id=u,
                    target_id=v,
                    relation=RelationType(data["relation"]),
                    weight=data.get("weight", 1.0),
                )
                subgraph.add_edge(edge)

        return subgraph

    # ─── Analysis ────────────────────────────────────────────────────────

    def detect_orphans(self) -> List[KnowledgeNode]:
        """Find nodes with no connections (orphans)."""
        orphans = []
        for node_id in self._node_index:
            degree = self.graph.degree(node_id)
            if degree == 0:
                orphans.append(self._node_index[node_id])
        return orphans

    def detect_cycles(self) -> List[List[str]]:
        """Find cycles in the graph (potential circular dependencies)."""
        try:
            cycles = list(nx.simple_cycles(self.graph))
            return cycles
        except Exception:
            return []

    def centrality_ranking(self, top_n: int = 20) -> List[Tuple[KnowledgeNode, float]]:
        """Rank nodes by PageRank centrality."""
        if self.graph.number_of_nodes() == 0:
            return []

        pagerank = nx.pagerank(self.graph, weight="weight")
        sorted_nodes = sorted(pagerank.items(), key=lambda x: x[1], reverse=True)[
            :top_n
        ]
        return [
            (self._node_index[nid], score)
            for nid, score in sorted_nodes
            if nid in self._node_index
        ]

    # ─── Statistics ──────────────────────────────────────────────────────

    @property
    def node_count(self) -> int:
        return self.graph.number_of_nodes()

    def stats(self) -> GraphStats:
        """Get comprehensive graph statistics."""
        node_types = defaultdict(int)
        for node in self._node_index.values():
            node_types[node.node_type.value] += 1

        n = self.graph.number_of_nodes()
        e = self.graph.number_of_edges()
        # Density for directed graph
        density = e / (n * (n - 1)) if n > 1 else 0.0

        return GraphStats(
            node_count=n,
            edge_count=e,
            node_types=dict(node_types),
            density=round(density, 4),
        )

    # ─── Persistence ─────────────────────────────────────────────────────

    def save(self, filepath: Optional[Path] = None) -> Path:
        """Save graph to disk as JSON."""
        filepath = filepath or self.storage_dir / "graph.json"

        data = {
            "nodes": [
                {
                    "id": n.id,
                    "node_type": n.node_type.value,
                    "name": n.name,
                    "labels": n.labels,
                    "properties": n.properties,
                    "source_file": n.source_file,
                    "source_line": n.source_line,
                }
                for n in self._node_index.values()
            ],
            "edges": [
                {
                    "id": str(key),
                    "source_id": u,
                    "target_id": v,
                    "relation": data.get("relation", ""),
                    "weight": data.get("weight", 1.0),
                    "properties": data.get("properties", {}),
                }
                for u, v, key, data in self.graph.edges(keys=True, data=True)
            ],
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"Saved graph: {self.node_count} nodes, {self.graph.number_of_edges()} edges")
        return filepath

    def load(self, filepath: Optional[Path] = None) -> None:
        """Load graph from disk."""
        filepath = filepath or self.storage_dir / "graph.json"

        if not filepath.exists():
            logger.warning(f"Graph file not found: {filepath}")
            return

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        for nd in data.get("nodes", []):
            node = KnowledgeNode(
                id=nd["id"],
                node_type=NodeType(nd["node_type"]),
                name=nd["name"],
                labels=nd.get("labels", []),
                properties=nd.get("properties", {}),
                source_file=nd.get("source_file"),
                source_line=nd.get("source_line"),
            )
            self.add_node(node)

        for ed in data.get("edges", []):
            try:
                edge = KnowledgeEdge(
                    id=ed["id"],
                    source_id=ed["source_id"],
                    target_id=ed["target_id"],
                    relation=RelationType(ed["relation"]),
                    weight=ed.get("weight", 1.0),
                    properties=ed.get("properties", {}),
                )
                self.add_edge(edge)
            except (ValueError, KeyError) as e:
                logger.warning(f"Skipping edge: {e}")

        logger.info(f"Loaded graph: {self.node_count} nodes, {self.graph.number_of_edges()} edges")
