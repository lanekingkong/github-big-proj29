"""Context Bridge — detect and repair AI context debt."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

from skillforge.core.models import (
    ContextGap,
    GapType,
    GapSeverity,
    KnowledgeNode,
    NodeType,
)
from skillforge.knowledge.graph import KnowledgeGraph
from skillforge.skill.registry import SkillRegistry

logger = logging.getLogger(__name__)


class ContextBridge:
    """
    Bridge between AI coding agents and the codebase knowledge graph.

    Detects "context gaps" — situations where AI tools lack the necessary
    project context to generate correct code. These gaps form the core
    of AI Context Debt.
    """

    def __init__(self, kg: KnowledgeGraph, registry: SkillRegistry):
        self.kg = kg
        self.registry = registry

    async def analyze(self, project_path: Path, graph: KnowledgeGraph) -> List[ContextGap]:
        """Analyze a project for context gaps."""
        gaps: List[ContextGap] = []

        gaps.extend(self._detect_undocumented_apis(graph))
        gaps.extend(self._detect_orphan_code(graph))
        gaps.extend(self._detect_missing_skills(project_path))
        gaps.extend(self._detect_conflicting_patterns(graph))
        gaps.extend(self._detect_broken_dependencies(graph))

        # Sort by severity
        severity_order = {
            GapSeverity.CRITICAL: 0,
            GapSeverity.HIGH: 1,
            GapSeverity.MEDIUM: 2,
            GapSeverity.LOW: 3,
            GapSeverity.INFO: 4,
        }
        gaps.sort(key=lambda g: severity_order.get(g.severity, 99))

        logger.info(f"Found {len(gaps)} context gaps in {project_path}")
        return gaps

    def _detect_undocumented_apis(self, graph: KnowledgeGraph) -> List[ContextGap]:
        """Find API endpoints and public functions without documentation."""
        gaps = []

        # Get all code functions
        functions = graph.get_nodes_by_type(NodeType.CODE_FUNCTION)
        for func in functions:
            # Check if function is public (no _ prefix) and has no doc neighbor
            if func.name.startswith("_"):
                continue

            neighbors = graph.get_neighbors(func.id, max_depth=1)
            has_doc = any(n.node_type == NodeType.DOC_PAGE for n in neighbors)

            if not has_doc and len(func.name) > 3:
                gaps.append(
                    ContextGap(
                        gap_type=GapType.UNDOCUMENTED_API,
                        severity=GapSeverity.MEDIUM,
                        description=f"Public function '{func.name}' lacks documentation",
                        location=func.source_file,
                        related_nodes=[func.id],
                    )
                )

        return gaps

    def _detect_orphan_code(self, graph: KnowledgeGraph) -> List[ContextGap]:
        """Find code nodes with no connections."""
        gaps = []
        orphans = graph.detect_orphans()

        for node in orphans:
            if node.node_type in (NodeType.CODE_FUNCTION, NodeType.CODE_CLASS):
                gaps.append(
                    ContextGap(
                        gap_type=GapType.ORPHAN_CODE,
                        severity=GapSeverity.LOW,
                        description=f"Orphan code: '{node.name}' has no connections",
                        location=node.source_file,
                        related_nodes=[node.id],
                    )
                )

        return gaps

    def _detect_missing_skills(self, project_path: Path) -> List[ContextGap]:
        """Detect technologies used but lacking corresponding skills."""
        gaps = []
        known_tech = {
            "fastapi": "fastapi-development",
            "react": "react-best-practices",
            "typescript": "typescript-strict",
            "docker": "docker-optimization",
            "pytest": "testing-strategy",
            "sqlalchemy": "database-design",
            "redis": "caching-strategy",
            "celery": "async-task-patterns",
        }

        # Check project files for technology markers
        config_files = ["pyproject.toml", "package.json", "go.mod", "Cargo.toml"]
        for cf in config_files:
            config_path = project_path / cf
            if config_path.exists():
                content = config_path.read_text(errors="ignore").lower()
                for tech, skill_name in known_tech.items():
                    if tech in content:
                        # Check if skill exists
                        existing = self.registry._skills_cache.get(
                            skill_name
                        ) if self.registry._skills_cache is not None else None
                        if not existing:
                            gaps.append(
                                ContextGap(
                                    gap_type=GapType.MISSING_SKILL,
                                    severity=GapSeverity.HIGH,
                                    description=f"Technology '{tech}' detected but no '{skill_name}' skill exists",
                                    suggested_skill=skill_name,
                                )
                            )

        return gaps

    def _detect_conflicting_patterns(
        self, graph: KnowledgeGraph
    ) -> List[ContextGap]:
        """Detect conflicting architectural patterns."""
        gaps = []
        # Check for both sync and async patterns in same module
        modules = graph.get_nodes_by_type(NodeType.CODE_MODULE)
        for mod in modules:
            children = graph.get_neighbors(mod.id, max_depth=2)
            sync_funcs = [
                n for n in children
                if n.node_type == NodeType.CODE_FUNCTION
                and "async" not in n.labels
            ]
            async_funcs = [
                n for n in children
                if n.node_type == NodeType.CODE_FUNCTION
                and "async" in n.labels
            ]

            if sync_funcs and async_funcs and len(sync_funcs) > 3 and len(async_funcs) > 3:
                gaps.append(
                    ContextGap(
                        gap_type=GapType.CONFLICTING_RULES,
                        severity=GapSeverity.MEDIUM,
                        description=f"Module '{mod.name}' mixes sync ({len(sync_funcs)}) and async ({len(async_funcs)}) functions extensively",
                        location=mod.source_file,
                        related_nodes=[mod.id],
                    )
                )

        return gaps

    def _detect_broken_dependencies(
        self, graph: KnowledgeGraph
    ) -> List[ContextGap]:
        """Detect circular dependencies."""
        gaps = []
        cycles = graph.detect_cycles()

        for cycle in cycles:
            if len(cycle) >= 2:
                node_names = []
                for nid in cycle:
                    node = graph.get_node(nid)
                    if node:
                        node_names.append(node.name)

                gaps.append(
                    ContextGap(
                        gap_type=GapType.BROKEN_DEPENDENCY,
                        severity=GapSeverity.HIGH,
                        description=f"Circular dependency detected: {' → '.join(node_names)}",
                        related_nodes=cycle,
                    )
                )

        return gaps

    async def inject_context(
        self, agent_id: str, task_description: str
    ) -> Dict[str, Any]:
        """
        Generate context bundle for an AI agent about to work on a task.

        Returns relevant knowledge graph nodes, skills, and context that
        the agent needs to produce correct code.
        """
        # Search knowledge graph for relevant nodes
        query_terms = task_description.lower().split()
        relevant_nodes: List[KnowledgeNode] = []

        for term in query_terms:
            if len(term) > 2:
                matches = self.kg.search_nodes(term)
                for match in matches:
                    if match not in relevant_nodes:
                        relevant_nodes.append(match)

        # Get relevant skills
        relevant_skills = []
        for node in relevant_nodes[:10]:
            for label in node.labels:
                skills = await self.registry.search(label)
                relevant_skills.extend(skills)

        # Deduplicate
        seen = set()
        unique_skills = []
        for s in relevant_skills:
            if s.id not in seen:
                seen.add(s.id)
                unique_skills.append(s)

        return {
            "relevant_nodes": [
                {"name": n.name, "type": n.node_type.value, "file": n.source_file}
                for n in relevant_nodes[:20]
            ],
            "relevant_skills": [
                {"name": s.name, "description": s.description}
                for s in unique_skills[:10]
            ],
            "graph_summary": self.kg.stats().model_dump(),
        }
