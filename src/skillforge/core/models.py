"""Data models for SkillForge."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any, List
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


# ─── Enums ───────────────────────────────────────────────────────────────────

class SkillCategory(str, Enum):
    CODING = "coding"
    TESTING = "testing"
    REVIEW = "review"
    ARCHITECTURE = "architecture"
    DEVOPS = "devops"
    SECURITY = "security"
    DOCUMENTATION = "documentation"
    WORKFLOW = "workflow"
    CUSTOM = "custom"


class SkillStatus(str, Enum):
    DRAFT = "draft"
    REVIEW = "review"
    PUBLISHED = "published"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class NodeType(str, Enum):
    CODE_MODULE = "code_module"
    CODE_CLASS = "code_class"
    CODE_FUNCTION = "code_function"
    DOC_PAGE = "doc_page"
    FLOW_STEP = "flow_step"
    RULE = "rule"
    PATTERN = "pattern"
    API_ENDPOINT = "api_endpoint"
    DATA_MODEL = "data_model"
    CONFIG = "config"


class RelationType(str, Enum):
    IMPORTS = "imports"
    EXTENDS = "extends"
    IMPLEMENTS = "implements"
    REFERENCES = "references"
    DEPENDS_ON = "depends_on"
    CALLS = "calls"
    DOCUMENTS = "documents"
    CONFIGURES = "configures"
    FLOWS_TO = "flows_to"
    CONFLICTS_WITH = "conflicts_with"


class GapSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class GapType(str, Enum):
    MISSING_SKILL = "missing_skill"
    OUTDATED_CONTEXT = "outdated_context"
    CONFLICTING_RULES = "conflicting_rules"
    ORPHAN_CODE = "orphan_code"
    UNDOCUMENTED_API = "undocumented_api"
    BROKEN_DEPENDENCY = "broken_dependency"
    SECURITY_GAP = "security_gap"


class AgentRole(str, Enum):
    CEO = "ceo"
    CTO = "cto"
    ARCHITECT = "architect"
    DEVELOPER = "developer"
    REVIEWER = "reviewer"
    TESTER = "tester"
    DEVOPS = "devops"
    CUSTOM = "custom"


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


# ─── Skill Models ────────────────────────────────────────────────────────────

class SkillPrompt(BaseModel):
    role: str = "system"
    content: str
    priority: int = 0


class SkillValidation(BaseModel):
    rule: str
    severity: GapSeverity = GapSeverity.MEDIUM
    auto_fix: bool = False


class SkillDependency(BaseModel):
    skill_id: str
    version_range: str = ">=0.1.0"
    required: bool = True


class Skill(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    version: str = "0.1.0"
    category: SkillCategory = SkillCategory.CUSTOM
    status: SkillStatus = SkillStatus.DRAFT
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    prompts: List[SkillPrompt] = Field(default_factory=list)
    validations: List[SkillValidation] = Field(default_factory=list)
    dependencies: List[SkillDependency] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    author: str = ""
    usage_count: int = 0
    rating: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


# ─── Knowledge Graph Models ────────────────────────────────────────────────

class KnowledgeNode(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    node_type: NodeType
    name: str
    labels: List[str] = Field(default_factory=list)
    properties: Dict[str, Any] = Field(default_factory=dict)
    embedding: Optional[List[float]] = None
    source_file: Optional[str] = None
    source_line: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class KnowledgeEdge(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    source_id: str
    target_id: str
    relation: RelationType
    weight: float = 1.0
    properties: Dict[str, Any] = Field(default_factory=dict)


class GraphStats(BaseModel):
    node_count: int = 0
    edge_count: int = 0
    node_types: Dict[str, int] = Field(default_factory=dict)
    density: float = 0.0


# ─── Context Bridge Models ─────────────────────────────────────────────────

class ContextGap(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    gap_type: GapType
    severity: GapSeverity
    description: str
    location: Optional[str] = None
    related_nodes: List[str] = Field(default_factory=list)
    suggested_skill: Optional[str] = None
    detected_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "OPEN"


class RepairSuggestion(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    gap_id: str
    action: str  # "create_skill", "update_context", "add_documentation", etc.
    description: str
    skill_template: Optional[Skill] = None
    estimated_effort: str = "medium"
    auto_applicable: bool = False


# ─── Agent Orchestration Models ────────────────────────────────────────────

class AgentProfile(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    role: AgentRole
    description: str = ""
    provider: str = "openai"
    model: str = "gpt-4o"
    skills: List[str] = Field(default_factory=list)
    budget_limit: float = 100.0
    heartbeat_interval: int = 30
    permissions: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class AgentTask(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    goal: str
    description: str = ""
    assigned_agent: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    priority: int = 0
    parent_task_id: Optional[str] = None
    context_snapshot: Optional[Dict[str, Any]] = None
    skill_bundle: List[str] = Field(default_factory=list)
    cost_limit: float = 10.0
    cost_spent: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


# ─── Memory Models ──────────────────────────────────────────────────────────

class MemoryEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    session_id: str
    agent_id: Optional[str] = None
    content: str
    summary: Optional[str] = None
    embedding: Optional[List[float]] = None
    tags: List[str] = Field(default_factory=list)
    importance: float = 0.5
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None
