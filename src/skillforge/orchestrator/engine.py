"""Agent Orchestrator — multi-agent coordination engine."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from collections import defaultdict

from skillforge.core.models import (
    AgentTask,
    AgentProfile,
    AgentRole,
    TaskStatus,
)
from skillforge.knowledge.graph import KnowledgeGraph
from skillforge.skill.registry import SkillRegistry
from skillforge.memory.engine import MemoryEngine

logger = logging.getLogger(__name__)


class OrchestratorEngine:
    """
    Multi-agent orchestration engine.

    Coordinates AI agents with different roles (CEO, CTO, Architect,
    Developer, Reviewer, Tester) to collaboratively complete complex
    software engineering tasks.

    Inspired by Paperclip's heartbeat protocol and multi-agent design.
    """

    def __init__(
        self,
        kg: KnowledgeGraph,
        registry: SkillRegistry,
        memory: Optional[MemoryEngine] = None,
    ):
        self.kg = kg
        self.registry = registry
        self.memory = memory

        self._tasks: Dict[str, AgentTask] = {}
        self._agents: Dict[str, AgentProfile] = {}
        self._task_queue: asyncio.Queue = asyncio.Queue()
        self._running = False

    # ─── Agent Management ────────────────────────────────────────────────

    def register_agent(self, agent: AgentProfile) -> AgentProfile:
        """Register an AI agent profile."""
        self._agents[agent.id] = agent
        logger.info(f"Agent registered: {agent.name} ({agent.role.value})")
        return agent

    def get_agent(self, agent_id: str) -> Optional[AgentProfile]:
        """Get agent by ID."""
        return self._agents.get(agent_id)

    def list_agents(self, role: Optional[AgentRole] = None) -> List[AgentProfile]:
        """List registered agents, optionally filtered by role."""
        agents = list(self._agents.values())
        if role:
            agents = [a for a in agents if a.role == role]
        return agents

    # ─── Task Management ─────────────────────────────────────────────────

    async def dispatch(
        self,
        goal: str,
        description: str = "",
        parent_task_id: Optional[str] = None,
        priority: int = 0,
        skill_bundle: Optional[List[str]] = None,
        cost_limit: float = 10.0,
    ) -> AgentTask:
        """Dispatch a new task to the orchestration queue."""
        task = AgentTask(
            goal=goal,
            description=description,
            parent_task_id=parent_task_id,
            priority=priority,
            skill_bundle=skill_bundle or [],
            cost_limit=cost_limit,
        )

        # Inject knowledge graph context
        context = await self._build_context(goal, task.skill_bundle)
        task.context_snapshot = context

        self._tasks[task.id] = task
        await self._task_queue.put(task)

        logger.info(f"Task dispatched: {task.goal[:80]} (id={task.id[:8]})")
        return task

    async def get_task(self, task_id: str) -> Optional[AgentTask]:
        """Get task by ID."""
        return self._tasks.get(task_id)

    async def list_tasks(
        self, status: Optional[TaskStatus] = None
    ) -> List[AgentTask]:
        """List tasks, optionally filtered by status."""
        tasks = list(self._tasks.values())
        if status:
            tasks = [t for t in tasks if t.status == status]
        return sorted(tasks, key=lambda t: (t.priority, t.created_at))

    @property
    def active_count(self) -> int:
        """Number of currently active (in-progress) tasks."""
        return sum(1 for t in self._tasks.values() if t.status == TaskStatus.IN_PROGRESS)

    @property
    def pending_count(self) -> int:
        """Number of pending tasks."""
        return sum(1 for t in self._tasks.values() if t.status == TaskStatus.PENDING)

    async def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending or active task."""
        task = self._tasks.get(task_id)
        if not task:
            return False
        if task.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
            return False
        task.status = TaskStatus.CANCELLED
        task.completed_at = datetime.utcnow()
        return True

    # ─── Orchestration Loop ──────────────────────────────────────────────

    async def start(self, num_workers: int = 4) -> None:
        """Start the orchestration event loop."""
        if self._running:
            return

        self._running = True
        logger.info(f"Orchestrator started with {num_workers} workers")

        workers = [
            self._worker_loop(worker_id=i) for i in range(num_workers)
        ]
        await asyncio.gather(*workers)

    async def stop(self) -> None:
        """Stop the orchestration event loop."""
        self._running = False
        logger.info("Orchestrator stopped")

    async def _worker_loop(self, worker_id: int) -> None:
        """Worker coroutine that processes tasks from the queue."""
        logger.debug(f"Worker {worker_id} started")

        while self._running:
            try:
                task = await asyncio.wait_for(self._task_queue.get(), timeout=1.0)
                await self._process_task(task, worker_id)
                self._task_queue.task_done()
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Worker {worker_id} error: {e}")

    async def _process_task(self, task: AgentTask, worker_id: int) -> None:
        """Process a single task."""
        logger.info(f"Worker {worker_id} processing task: {task.goal[:80]}")

        task.status = TaskStatus.IN_PROGRESS
        task.started_at = datetime.utcnow()

        try:
            # Assign best-fit agent
            agent = await self._find_best_agent(task)
            if agent:
                task.assigned_agent = agent.id
                logger.info(f"Assigned agent: {agent.name}")

            # Simulate task execution (heartbeat monitoring)
            result = await self._execute_with_heartbeat(task, agent)
            task.result = result
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()

            # Store in memory
            if self.memory:
                await self.memory.store(
                    session_id=task.id,
                    content=str(result),
                    tags=["task_result", task.status.value],
                    importance=0.7,
                )

        except Exception as e:
            task.status = TaskStatus.FAILED
            task.error_message = str(e)
            task.completed_at = datetime.utcnow()
            logger.error(f"Task {task.id[:8]} failed: {e}")

    async def _find_best_agent(
        self, task: AgentTask
    ) -> Optional[AgentProfile]:
        """Find the best-fit agent for a task based on role and skills."""
        if not self._agents:
            return None

        # Try to match by required skills
        best_score = -1
        best_agent = None

        for agent in self._agents.values():
            score = 0
            for skill_name in task.skill_bundle:
                if skill_name in agent.skills:
                    score += 2

            # Priority to agents with fewer active tasks
            score -= self._count_active_tasks(agent.id)

            if score > best_score:
                best_score = score
                best_agent = agent

        return best_agent or list(self._agents.values())[0]

    def _count_active_tasks(self, agent_id: str) -> int:
        """Count active tasks for an agent."""
        return sum(
            1
            for t in self._tasks.values()
            if t.assigned_agent == agent_id and t.status == TaskStatus.IN_PROGRESS
        )

    async def _execute_with_heartbeat(
        self, task: AgentTask, agent: Optional[AgentProfile]
    ) -> Dict[str, Any]:
        """
        Execute task with heartbeat monitoring.

        In production, this delegates to actual AI model calls.
        Here we simulate the protocol for the MVP.
        """
        heartbeat_interval = (
            agent.heartbeat_interval if agent else 30
        )

        # Simulate execution with heartbeat
        for i in range(3):
            await asyncio.sleep(0.1)  # Simulated heartbeat

        return {
            "task_id": task.id,
            "agent": agent.name if agent else "unassigned",
            "goal": task.goal,
            "execution_mode": "simulated",
            "heartbeats": 3,
            "status": "completed",
        }

    async def _build_context(
        self, goal: str, skills: List[str]
    ) -> Dict[str, Any]:
        """Build context snapshot from knowledge graph and skills."""
        context: Dict[str, Any] = {
            "goal": goal,
            "timestamp": datetime.utcnow().isoformat(),
            "graph_stats": self.kg.stats().model_dump() if self.kg else {},
            "available_skills": [],
            "relevant_nodes": [],
        }

        # Get relevant graph nodes
        query_terms = goal.lower().split()
        for term in query_terms[:5]:
            if len(term) > 2:
                matches = self.kg.search_nodes(term)
                for m in matches[:5]:
                    context["relevant_nodes"].append(
                        {"name": m.name, "type": m.node_type.value}
                    )

        # Get skill details
        for skill_name in skills:
            skill = await self.registry.get_by_name(skill_name)
            if skill:
                context["available_skills"].append(
                    {"name": skill.name, "version": skill.version}
                )

        return context
