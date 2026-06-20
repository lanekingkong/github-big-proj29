"""FastAPI REST and WebSocket API for SkillForge."""

from __future__ import annotations

import logging
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from skillforge.core.engine import SkillForgeEngine
from skillforge.core.models import (
    Skill,
    SkillCategory,
    SkillStatus,
    KnowledgeNode,
    KnowledgeEdge,
    AgentTask,
    AgentProfile,
    ContextGap,
)

logger = logging.getLogger(__name__)

# Global engine instance
engine: Optional[SkillForgeEngine] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine
    engine = SkillForgeEngine()
    await engine.initialize()
    logger.info("SkillForge API started")
    yield
    if engine:
        await engine.close()
    logger.info("SkillForge API shut down")


app = FastAPI(
    title="SkillForge API",
    description="Enterprise AI Skill Asset Management & Collaboration Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Health ────────────────────────────────────────────────────────────

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    if engine:
        return {
            "status": "healthy",
            "version": "0.1.0",
            **engine.status(),
        }
    return {"status": "initializing"}


# ─── Skills API ────────────────────────────────────────────────────────

class SkillCreateRequest(BaseModel):
    name: str
    version: str = "0.1.0"
    category: SkillCategory = SkillCategory.CUSTOM
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    author: str = ""


class SkillResponse(BaseModel):
    id: str
    name: str
    version: str
    category: str
    status: str
    description: str
    tags: List[str]
    usage_count: int


@app.get("/api/skills", response_model=List[SkillResponse])
async def list_skills(
    category: Optional[SkillCategory] = None,
    status: Optional[SkillStatus] = None,
    query: Optional[str] = None,
):
    """List or search skills."""
    if not engine:
        raise HTTPException(status_code=503, detail="Engine not ready")

    if query:
        skills = await engine.skills.search(query)
    else:
        skills = await engine.skills.list_all(category=category, status=status)

    return [
        SkillResponse(
            id=s.id,
            name=s.name,
            version=s.version,
            category=s.category.value,
            status=s.status.value,
            description=s.description,
            tags=s.tags,
            usage_count=s.usage_count,
        )
        for s in skills
    ]


@app.get("/api/skills/{skill_id}", response_model=SkillResponse)
async def get_skill(skill_id: str):
    """Get a skill by ID."""
    if not engine:
        raise HTTPException(status_code=503)
    skill = await engine.skills.get(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    return SkillResponse(
        id=skill.id,
        name=skill.name,
        version=skill.version,
        category=skill.category.value,
        status=skill.status.value,
        description=skill.description,
        tags=skill.tags,
        usage_count=skill.usage_count,
    )


@app.post("/api/skills", response_model=SkillResponse, status_code=201)
async def create_skill(request: SkillCreateRequest):
    """Create a new skill."""
    if not engine:
        raise HTTPException(status_code=503)
    skill = Skill(
        name=request.name,
        version=request.version,
        category=request.category,
        description=request.description,
        tags=request.tags,
        author=request.author,
    )
    registered = await engine.skills.register(skill)
    return SkillResponse(
        id=registered.id,
        name=registered.name,
        version=registered.version,
        category=registered.category.value,
        status=registered.status.value,
        description=registered.description,
        tags=registered.tags,
        usage_count=registered.usage_count,
    )


# ─── Knowledge Graph API ───────────────────────────────────────────────

@app.get("/api/graph/stats")
async def graph_stats():
    """Get knowledge graph statistics."""
    if not engine:
        raise HTTPException(status_code=503)
    return engine.knowledge.stats().model_dump()


@app.get("/api/graph/nodes")
async def list_nodes(
    node_type: Optional[str] = None,
    query: Optional[str] = None,
    limit: int = 50,
):
    """List or search graph nodes."""
    if not engine:
        raise HTTPException(status_code=503)

    from skillforge.core.models import NodeType

    if query:
        nodes = engine.knowledge.search_nodes(query)
    elif node_type:
        nodes = engine.knowledge.get_nodes_by_type(NodeType(node_type))
    else:
        return {"message": "Use query or node_type filter"}

    return [
        {
            "id": n.id,
            "name": n.name,
            "type": n.node_type.value,
            "labels": n.labels,
            "source_file": n.source_file,
        }
        for n in nodes[:limit]
    ]


@app.get("/api/graph/path")
async def find_path(source_id: str, target_id: str):
    """Find shortest path between two nodes."""
    if not engine:
        raise HTTPException(status_code=503)

    path = engine.knowledge.find_path(source_id, target_id)
    if not path:
        return {"path": None, "message": "No path found"}

    return {
        "path": [
            {"id": n.id, "name": n.name, "type": n.node_type.value}
            for n in path
        ],
        "length": len(path),
    }


# ─── Context Bridge API ────────────────────────────────────────────────

@app.get("/api/context/analyze")
async def analyze_context(project_path: str):
    """Analyze a project for context debt."""
    if not engine:
        raise HTTPException(status_code=503)

    from pathlib import Path

    result = await engine.analyze_project(Path(project_path))
    return result


# ─── Agent Orchestration API ───────────────────────────────────────────

class TaskDispatchRequest(BaseModel):
    goal: str
    description: str = ""
    skill_bundle: List[str] = Field(default_factory=list)
    priority: int = 0
    cost_limit: float = 10.0


@app.post("/api/tasks", status_code=201)
async def dispatch_task(request: TaskDispatchRequest):
    """Dispatch a new task to the orchestration engine."""
    if not engine:
        raise HTTPException(status_code=503)

    task = await engine.orchestrator.dispatch(
        goal=request.goal,
        description=request.description,
        skill_bundle=request.skill_bundle,
        priority=request.priority,
        cost_limit=request.cost_limit,
    )
    return {
        "id": task.id,
        "goal": task.goal,
        "status": task.status.value,
        "created_at": task.created_at.isoformat(),
    }


@app.get("/api/tasks")
async def list_tasks(status: Optional[str] = None):
    """List tasks, optionally filtered by status."""
    if not engine:
        raise HTTPException(status_code=503)
    from skillforge.core.models import TaskStatus

    task_status = TaskStatus(status) if status else None
    tasks = await engine.orchestrator.list_tasks(status=task_status)
    return [
        {
            "id": t.id,
            "goal": t.goal,
            "status": t.status.value,
            "assigned_agent": t.assigned_agent,
            "cost_spent": t.cost_spent,
            "created_at": t.created_at.isoformat(),
        }
        for t in tasks
    ]


# ─── Memory API ────────────────────────────────────────────────────────

@app.get("/api/memory/stats")
async def memory_stats():
    """Get memory engine statistics."""
    if not engine:
        raise HTTPException(status_code=503)
    return engine.memory.stats()


@app.get("/api/memory/search")
async def search_memory(
    query: str = "",
    tags: Optional[str] = None,
    limit: int = 20,
):
    """Search memory entries."""
    if not engine:
        raise HTTPException(status_code=503)

    tag_list = tags.split(",") if tags else None
    entries = await engine.memory.retrieve(
        query=query, tags=tag_list, max_results=limit
    )
    return [
        {
            "id": e.id,
            "content": e.content[:200],
            "tags": e.tags,
            "importance": e.importance,
            "created_at": e.created_at.isoformat(),
        }
        for e in entries
    ]


# ─── WebSocket (real-time context streaming) ───────────────────────────

@app.websocket("/ws/context")
async def websocket_context(websocket: WebSocket):
    """WebSocket endpoint for real-time context streaming."""
    await websocket.accept()
    if not engine:
        await websocket.send_json({"error": "Engine not ready"})
        await websocket.close()
        return

    try:
        while True:
            data = await websocket.receive_json()
            agent_id = data.get("agent_id", "unknown")
            task = data.get("task", "")

            context = await engine.context.inject_context(agent_id, task)
            await websocket.send_json(context)
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
