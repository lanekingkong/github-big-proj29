"""Tests for Orchestration Engine."""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from skillforge.core.models import AgentProfile, AgentRole, TaskStatus
from skillforge.orchestrator.engine import OrchestratorEngine
from skillforge.knowledge.graph import KnowledgeGraph


@pytest.fixture
def graph(tmp_path):
    return KnowledgeGraph(storage_dir=tmp_path)


@pytest.fixture
def orchestrator(tmp_path, graph):
    return OrchestratorEngine(data_dir=tmp_path, knowledge_graph=graph)


class TestOrchestration:

    @pytest.mark.asyncio
    async def test_register_agent(self, orchestrator):
        agent = AgentProfile(
            name="TestAgent",
            role=AgentRole.CODER,
            capabilities=["python", "testing"],
            cost_per_hour=50.0,
        )
        registered = await orchestrator.register_agent(agent)
        assert registered.name == "TestAgent"
        assert registered.role == AgentRole.CODER

    @pytest.mark.asyncio
    async def test_find_best_agent(self, orchestrator):
        # Register agents with different capabilities
        await orchestrator.register_agent(AgentProfile(
            name="Python Dev",
            role=AgentRole.CODER,
            capabilities=["python", "django"],
            cost_per_hour=100.0,
        ))
        await orchestrator.register_agent(AgentProfile(
            name="DevOps Engineer",
            role=AgentRole.DEVOPS,
            capabilities=["docker", "kubernetes"],
            cost_per_hour=120.0,
        ))
        await orchestrator.register_agent(AgentProfile(
            name="Reviewer",
            role=AgentRole.REVIEWER,
            capabilities=["code-review", "security"],
            cost_per_hour=80.0,
        ))

        best = await orchestrator.find_best_agent(
            required_capabilities=["python"],
            max_cost=150.0,
        )
        assert best is not None
        assert best.name == "Python Dev"

    @pytest.mark.asyncio
    async def test_no_matching_agent(self, orchestrator):
        await orchestrator.register_agent(AgentProfile(
            name="Frontend Dev",
            role=AgentRole.CODER,
            capabilities=["react", "typescript"],
            cost_per_hour=100.0,
        ))

        best = await orchestrator.find_best_agent(
            required_capabilities=["python"],
        )
        assert best is None

    @pytest.mark.asyncio
    async def test_dispatch_task(self, orchestrator):
        await orchestrator.register_agent(AgentProfile(
            name="Coder",
            role=AgentRole.CODER,
            capabilities=["coding"],
            cost_per_hour=50.0,
        ))

        task = await orchestrator.dispatch(
            goal="Write unit tests",
            description="Add tests for the auth module",
            skill_bundle=["python-coding-standards"],
            priority=1,
            cost_limit=100.0,
        )

        assert task.goal == "Write unit tests"
        assert task.status == TaskStatus.PENDING
        assert task.skill_bundle == ["python-coding-standards"]

    @pytest.mark.asyncio
    async def test_list_tasks(self, orchestrator):
        await orchestrator.register_agent(AgentProfile(
            name="Coder",
            role=AgentRole.CODER,
            capabilities=["coding"],
            cost_per_hour=50.0,
        ))

        for i in range(3):
            await orchestrator.dispatch(
                goal=f"Task {i}",
                description=f"Description {i}",
            )

        tasks = await orchestrator.list_tasks()
        assert len(tasks) == 3

    @pytest.mark.asyncio
    async def test_task_lifecycle(self, orchestrator):
        await orchestrator.register_agent(AgentProfile(
            name="Worker",
            role=AgentRole.CODER,
            capabilities=["general"],
            cost_per_hour=50.0,
        ))

        task = await orchestrator.dispatch(goal="Test lifecycle")

        # Start task
        task = await orchestrator.start_task(task.id)
        assert task.status == TaskStatus.IN_PROGRESS

        # Complete task
        task = await orchestrator.complete_task(task.id, "All tests pass")
        assert task.status == TaskStatus.COMPLETED
        assert task.result == "All tests pass"

    @pytest.mark.asyncio
    async def test_fail_task(self, orchestrator):
        await orchestrator.register_agent(AgentProfile(
            name="Failing Worker",
            role=AgentRole.CODER,
            capabilities=["general"],
            cost_per_hour=50.0,
        ))

        task = await orchestrator.dispatch(goal="Will fail")
        task = await orchestrator.start_task(task.id)
        task = await orchestrator.fail_task(task.id, "Dependency error")

        assert task.status == TaskStatus.FAILED
        assert task.error == "Dependency error"

    @pytest.mark.asyncio
    async def test_cost_tracking(self, orchestrator):
        await orchestrator.register_agent(AgentProfile(
            name="Expensive Agent",
            role=AgentRole.CODER,
            capabilities=["coding"],
            cost_per_hour=120.0,
        ))

        task = await orchestrator.dispatch(
            goal="Cost tracking test",
            cost_limit=60.0,
        )
        assert task.cost_limit == 60.0
        assert task.cost_spent == 0.0
