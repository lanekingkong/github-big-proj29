# SkillForge — 5W1H 架构文档

## WHAT — 项目定义

**SkillForge** 是一个企业级 AI 技能资产管理与协作平台。它将企业内部知识、工作流程和最佳实践标准化为可复用的 AI Skills，构建代码-文档-流程三位一体的知识图谱，并提供多 Agent 编排引擎，彻底解决"AI 上下文负债"问题。

### 核心定位
```
SkillForge = Skills(技能资产化) + CodeGraph(知识图谱) + Paperclip(多Agent编排) + AgentMemory(持久记忆)
```

### 一句话描述
让每一行代码、每一份文档、每一个流程都成为 AI 可理解、可执行的资产，而非负债。

## WHY — 为什么需要 SkillForge

### 核心痛点：AI 上下文负债 (AI Context Debt)

| 维度 | 现状 | 后果 |
|------|------|------|
| 知识缺口 | 代码库与AI工具之间存在巨大的信息鸿沟 | AI生成代码表面正确但业务上下文错误 |
| 技术债爆炸 | AI加速编码也加速了软件熵增 | 95%企业GenAI试点无法产生可衡量回报 |
| 审查瓶颈 | PR数量暴增，资深工程师被AI代码压垮 | Google工程师：AI写70%，剩下30%的审查成为最大瓶颈 |
| 技能流失 | 团队经验和最佳实践锁在少数人脑中 | 入职周期长，离职后知识断档 |
| 工具碎片 | 60%企业使用超过5个开发工具 | 开发者失去23%的生产时间用于上下文切换 |
| Agent孤立 | 多个AI Agent各自为战 | 重复工作、冲突决策、无法协同 |

### 市场规模
- 2026年全球AI编码工具市场规模 $120亿+
- 技术债管理市场 $350亿+
- 93%工程师渴望更多创新时间，实际只占16%的周工时

## WHO — 目标用户

| 用户角色 | 核心需求 | SkillForge解决方式 |
|----------|----------|-------------------|
| 技术负责人/CTO | 降低AI引入的技术债，提升团队ROI | 全局知识图谱+技能资产监控仪表盘 |
| 资深工程师 | 减少Code Review负担，聚焦创新 | 技能验证自动化+AI审查辅助 |
| 初级/新入职开发者 | 快速理解项目上下文和规范 | 上下文感知的AI助手+技能库即文档 |
| DevOps/SRE | 运维流程标准化和自动化 | 运维技能模板+多Agent协同编排 |
| 产品经理 | 需求到代码的精确转换 | 需求→PRD→技能→代码的全链路追溯 |
| AI Agent本身 | 获取准确的项目上下文 | 知识图谱实时注入+技能库动态加载 |

## WHEN — 项目时间线

| 阶段 | 内容 | 周期 |
|------|------|------|
| Phase 1: Core | Skill Registry + Knowledge Graph + Context Bridge (MVP) | 已完成(v0.1) |
| Phase 2: Orchestrate | Agent Orchestrator + Memory Engine | 计划中 |
| Phase 3: Enterprise | Cost Governor + Multi-tenancy + SSO | 计划中 |
| Phase 4: Marketplace | Public Skill Registry + Community Plugins | 计划中 |

## WHERE — 应用场景

### 场景 1：新项目启动
开发者执行 `skillforge init` → 自动从企业技能库加载代码规范、架构模板、测试框架 → AI编码助手立即获得完整项目上下文

### 场景 2：存量项目接入
`skillforge analyze ./legacy-codebase` → 自动扫描代码库生成知识图谱 → 提取隐式规则转化为显式技能 → AI编码助手从此不再"胡编乱造"

### 场景 3：Code Review辅助
PR提交 → SkillForge自动验证代码是否符合企业技能规范 → 标记违规项 → 资深工程师只需关注业务逻辑

### 场景 4：多Agent协同
CEO Agent分解战略目标 → CTO Agent转化为技术任务 → Dev Agent执行编码 → QA Agent自动验证 → 整个流程在SkillForge平台上可视化管理

### 场景 5：知识传承
老员工离职 → 其工作经验已自动沉淀为Skills → 新员工入职即获得相同水平的AI辅助能力

## HOW — 技术架构

```
┌──────────────────────────────────────────────────────────────────┐
│                        SkillForge Platform                        │
├──────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌──────────┐ │
│  │   Skill      │  │  Knowledge  │  │   Agent     │  │  Context │ │
│  │   Registry   │  │   Graph     │  │ Orchestrator│  │  Bridge  │ │
│  │              │  │             │  │             │  │          │ │
│  │ · CRUD       │  │ · Code Graph│  │ · Heartbeat │  │ · Inject │ │
│  │ · Version    │  │ · Doc Graph │  │ · Task Queue│  │ · Repair │ │
│  │ · Validate   │  │ · Flow Graph│  │ · Delegate  │  │ · Monitor│ │
│  │ · Market     │  │ · Query API │  │ · Budget    │  │ · Audit  │ │
│  └──────┬───────┘  └──────┬──────┘  └──────┬──────┘  └────┬─────┘ │
│         │                 │                │              │       │
│  ┌──────┴─────────────────┴────────────────┴──────────────┴─────┐ │
│  │                      Memory Engine                            │ │
│  │              · Persistent Storage  · Experience Learning       │ │
│  │              · Context Window Mgmt  · Skill Auto-Generation    │ │
│  └──────────────────────────────────────────────────────────────┘ │
│                                                                   │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │                      API Gateway (FastAPI)                    │ │
│  │           REST + WebSocket + MCP Protocol Support             │ │
│  └──────────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
                                    │
                    ┌───────────────┼───────────────┐
                    ▼               ▼               ▼
            ┌──────────┐   ┌──────────┐   ┌──────────────┐
            │  Claude  │   │  Codex   │   │Custom Agents │
            │   Code   │   │          │   │  (MCP/HTTP)  │
            └──────────┘   └──────────┘   └──────────────┘
```

### 技术栈
- **后端**: Python 3.11+ / FastAPI / SQLAlchemy / Neo4j / Redis / Celery
- **前端**: TypeScript / React 18 / TailwindCSS / D3.js (图谱可视化)
- **存储**: PostgreSQL (元数据) + Neo4j (知识图谱) + MinIO (文件)
- **AI集成**: MCP协议 / OpenAI兼容API / 本地Ollama支持
- **部署**: Docker Compose / Kubernetes Helm Chart

### 核心数据模型

```
Skill {
  id, name, version, category, description,
  prompts[], validations[], dependencies[],
  author, created_at, updated_at, usage_count
}

KnowledgeNode {
  id, type[CODE|DOC|FLOW|RULE|PATTERN],
  labels[], properties{}, embeddings[],
  relations[{target_id, relation_type, weight}]
}

AgentTask {
  id, goal_id, agent_id, status,
  context_snapshot, skill_bundle,
  cost_limit, heartbeat_interval,
  created_at, updated_at, completed_at
}

ContextBridge {
  id, repo_id, gap_type, severity,
  detected_at, repair_skill_id,
  status[OPEN|IN_PROGRESS|RESOLVED|VERIFIED]
}
```

### 安全设计
- 技能执行沙箱隔离 (Docker/OS-level)
- 密钥托管与加密 (AES-256-GCM)
- 审计日志不可篡改
- RBAC + 审批工作流
- 敏感路径自动拦截

## 借鉴与化用

| 借鉴源 | 借鉴点 | 化用为 | 增强 |
|--------|--------|--------|------|
| mattpocock/skills | Skills标准化格式、技能市场 | Skill Registry + Skill Market | 增加版本管理、依赖解析、自动验证 |
| paperclipai/paperclip | 多Agent编排、心跳机制、预算 | Agent Orchestrator | 增加技能注入、知识图谱集成 |
| colbymchenry/codegraph | 代码知识图谱构建 | Knowledge Graph | 扩展至文档、流程、规则多维度 |
| rohitg00/agentmemory | Agent持久记忆 | Memory Engine | 增加经验学习回路、技能自动生成 |
| hermes-agent | SKILL.md自适应学习 | Skill Auto-Generation | 从Agent执行结果中自动提炼新技能 |
| n8n-io/n8n | 可视化工作流 | Workflow Designer | 与技能和Agent深度集成 |
