"""Core SkillForge Engine — main orchestrator for the platform."""

from __future__ import annotations

import logging
from typing import Optional, Dict, Any
from pathlib import Path

from skillforge.core.config import settings
from skillforge.skill.registry import SkillRegistry
from skillforge.knowledge.graph import KnowledgeGraph
from skillforge.knowledge.builder import GraphBuilder
from skillforge.context.bridge import ContextBridge
from skillforge.context.repairer import ContextRepairer
from skillforge.orchestrator.engine import OrchestratorEngine
from skillforge.memory.engine import MemoryEngine

logger = logging.getLogger(__name__)


class SkillForgeEngine:
    """
    Central engine that coordinates all SkillForge subsystems.

    Usage:
        engine = SkillForgeEngine(data_dir="./skillforge-data")
        await engine.initialize()

        # Register a skill
        skill = await engine.skills.register_from_file("./skills/my-skill.yaml")

        # Build knowledge graph from a codebase
        graph = await engine.knowledge.build_from_repo("./my-project")

        # Analyze context debt
        gaps = await engine.context.analyze("./my-project", graph)

        # Orchestrate agents
        task = await engine.orchestrator.dispatch(goal="Fix all context gaps")
    """

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.data_dir = data_dir or settings.data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Subsystems (lazy-init)
        self._skills: Optional[SkillRegistry] = None
        self._knowledge: Optional[KnowledgeGraph] = None
        self._builder: Optional[GraphBuilder] = None
        self._context: Optional[ContextBridge] = None
        self._repairer: Optional[ContextRepairer] = None
        self._orchestrator: Optional[OrchestratorEngine] = None
        self._memory: Optional[MemoryEngine] = None

        self._initialized = False
        self._config = config or {}

    @property
    def skills(self) -> SkillRegistry:
        if self._skills is None:
            raise RuntimeError("Engine not initialized. Call initialize() first.")
        return self._skills

    @property
    def knowledge(self) -> KnowledgeGraph:
        if self._knowledge is None:
            raise RuntimeError("Engine not initialized.")
        return self._knowledge

    @property
    def context(self) -> ContextBridge:
        if self._context is None:
            raise RuntimeError("Engine not initialized.")
        return self._context

    @property
    def orchestrator(self) -> OrchestratorEngine:
        if self._orchestrator is None:
            raise RuntimeError("Engine not initialized.")
        return self._orchestrator

    @property
    def memory(self) -> MemoryEngine:
        if self._memory is None:
            raise RuntimeError("Engine not initialized.")
        return self._memory

    async def initialize(self) -> None:
        """Initialize all subsystems."""
        logger.info(f"Initializing SkillForge engine v{settings.app_version}")

        skills_dir = self.data_dir / "skills"
        graph_dir = self.data_dir / "graph"

        skills_dir.mkdir(parents=True, exist_ok=True)
        graph_dir.mkdir(parents=True, exist_ok=True)

        # Initialize subsystems
        self._skills = SkillRegistry(storage_dir=skills_dir)
        await self._skills.initialize()

        self._knowledge = KnowledgeGraph(storage_dir=graph_dir)
        self._builder = GraphBuilder(kg=self._knowledge)

        self._context = ContextBridge(kg=self._knowledge, registry=self._skills)
        self._repairer = ContextRepairer(
            kg=self._knowledge,
            registry=self._skills,
            bridge=self._context,
        )

        self._orchestrator = OrchestratorEngine(
            kg=self._knowledge,
            registry=self._skills,
            memory=None,  # will be set after memory init
        )

        self._memory = MemoryEngine(storage_dir=self.data_dir / "memory")
        await self._memory.initialize()

        # Wire memory into orchestrator
        self._orchestrator.memory = self._memory

        self._initialized = True
        logger.info("SkillForge engine initialized successfully")

    async def analyze_project(self, project_path: Path) -> Dict[str, Any]:
        """Full project analysis pipeline: graph → gaps → repair suggestions."""
        if not self._initialized:
            await self.initialize()

        logger.info(f"Analyzing project: {project_path}")

        # Step 1: Build knowledge graph
        graph = await self._builder.build_from_repo(project_path)

        # Step 2: Detect context gaps
        gaps = await self._context.analyze(project_path, graph)

        # Step 3: Generate repair suggestions
        repairs = await self._repairer.generate_repair_plan(gaps)

        return {
            "project": str(project_path),
            "graph_stats": graph.stats(),
            "gaps_found": len(gaps),
            "gaps": [g.to_dict() for g in gaps],
            "repair_suggestions": [r.to_dict() for r in repairs],
        }

    async def close(self) -> None:
        """Gracefully shutdown all subsystems."""
        if self._memory:
            await self._memory.close()
        logger.info("SkillForge engine shut down")

    def status(self) -> Dict[str, Any]:
        """Get current engine status."""
        return {
            "initialized": self._initialized,
            "version": settings.app_version,
            "skills_count": len(self._skills) if self._skills else 0,
            "graph_nodes": self._knowledge.node_count if self._knowledge else 0,
            "active_agents": (
                self._orchestrator.active_count if self._orchestrator else 0
            ),
            "pending_tasks": (
                self._orchestrator.pending_count if self._orchestrator else 0
            ),
        }
