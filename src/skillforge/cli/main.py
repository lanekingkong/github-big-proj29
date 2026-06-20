"""SkillForge CLI — command-line interface for the platform."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import print as rprint

from skillforge.core.engine import SkillForgeEngine
from skillforge.core.models import SkillCategory, SkillStatus
from skillforge import __version__

app = typer.Typer(
    name="skillforge",
    help="SkillForge — Enterprise AI Skill Asset Management Platform",
    add_completion=False,
)
console = Console()

# Sub commands
skills_app = typer.Typer(help="Manage AI skills")
graph_app = typer.Typer(help="Knowledge graph operations")
context_app = typer.Typer(help="Context debt analysis")
task_app = typer.Typer(help="Agent orchestration")

app.add_typer(skills_app, name="skills")
app.add_typer(graph_app, name="graph")
app.add_typer(context_app, name="context")
app.add_typer(task_app, name="task")


# ─── Global engine ─────────────────────────────────────────────────────

_engine: Optional[SkillForgeEngine] = None


def get_engine() -> SkillForgeEngine:
    """Get or create the global engine instance."""
    global _engine
    if _engine is None:
        _engine = SkillForgeEngine()
    return _engine


# ─── Main commands ─────────────────────────────────────────────────────

@app.command()
def version():
    """Show version information."""
    rprint(Panel.fit(
        f"[bold cyan]SkillForge[/bold cyan] v{__version__}\n"
        "Enterprise AI Skill Asset Management & Collaboration Platform\n"
        "[dim]Eliminate AI Context Debt[/dim]",
        title="Version",
    ))


@app.command()
def init(data_dir: str = typer.Option(".", "--data-dir", help="Data directory path")):
    """Initialize SkillForge in a directory."""
    async def _init():
        engine = SkillForgeEngine(data_dir=Path(data_dir))
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Initializing SkillForge...", total=None)
            await engine.initialize()
            progress.stop()

        console.print(f"[green]✓[/green] SkillForge initialized at {data_dir}")
        status = engine.status()
        console.print(f"  Skills loaded: {status['skills_count']}")
        console.print(f"  Graph nodes: {status['graph_nodes']}")

    asyncio.run(_init())


@app.command()
def status():
    """Show current engine status."""
    engine = get_engine()
    asyncio.run(engine.initialize())

    s = engine.status()
    table = Table(title="SkillForge Status")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Version", str(s["version"]))
    table.add_row("Initialized", "✓" if s["initialized"] else "✗")
    table.add_row("Skills", str(s["skills_count"]))
    table.add_row("Graph Nodes", str(s["graph_nodes"]))
    table.add_row("Active Agents", str(s["active_agents"]))
    table.add_row("Pending Tasks", str(s["pending_tasks"]))

    console.print(table)


@app.command()
def analyze(project_path: str = typer.Argument(..., help="Path to project to analyze")):
    """Analyze a project for AI context debt."""
    engine = get_engine()

    async def _analyze():
        await engine.initialize()
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Analyzing project...", total=None)
            result = await engine.analyze_project(Path(project_path))
            progress.stop()

        console.print(f"\n[bold]Analysis Results for {result['project']}[/bold]\n")

        # Graph stats
        gs = result["graph_stats"]
        console.print(f"[cyan]Knowledge Graph:[/cyan] {gs['node_count']} nodes, {gs['edge_count']} edges")

        # Gaps
        gaps = result["gaps_found"]
        if gaps == 0:
            console.print("[green]✓ No context gaps detected![/green]")
        else:
            console.print(f"[yellow]⚠ {gaps} context gaps detected[/yellow]\n")

            gap_table = Table(title="Context Gaps")
            gap_table.add_column("Severity", style="red")
            gap_table.add_column("Type", style="yellow")
            gap_table.add_column("Description")

            for gap in result["gaps"]:
                severity_style = {
                    "critical": "red",
                    "high": "orange1",
                    "medium": "yellow",
                    "low": "green",
                }.get(gap.get("severity", ""), "white")

                gap_table.add_row(
                    f"[{severity_style}]{gap.get('severity', '')}[/{severity_style}]",
                    gap.get("gap_type", ""),
                    gap.get("description", "")[:80],
                )

            console.print(gap_table)

        return result

    asyncio.run(_analyze())


# ─── Skills subcommands ────────────────────────────────────────────────

@skills_app.command("list")
def list_skills(
    category: Optional[str] = typer.Option(None, "--category", help="Filter by category"),
    status: Optional[str] = typer.Option(None, "--status", help="Filter by status"),
):
    """List registered skills."""
    engine = get_engine()

    async def _list():
        await engine.initialize()
        cat = SkillCategory(category) if category else None
        st = SkillStatus(status) if status else None

        skills = await engine.skills.list_all(category=cat, status=st)

        if not skills:
            console.print("[dim]No skills found.[/dim]")
            return

        table = Table(title=f"Skills ({len(skills)})")
        table.add_column("Name", style="cyan")
        table.add_column("Version")
        table.add_column("Category")
        table.add_column("Status")
        table.add_column("Uses")

        for s in skills:
            status_style = "green" if s.status == SkillStatus.PUBLISHED else "yellow"
            table.add_row(
                s.name, s.version, s.category.value,
                f"[{status_style}]{s.status.value}[/{status_style}]",
                str(s.usage_count),
            )

        console.print(table)

    asyncio.run(_list())


@skills_app.command("search")
def search_skills(query: str = typer.Argument(..., help="Search query")):
    """Search skills by name, description, or tags."""
    engine = get_engine()

    async def _search():
        await engine.initialize()
        skills = await engine.skills.search(query)

        if not skills:
            console.print(f"[dim]No skills found for '{query}'[/dim]")
            return

        for s in skills[:10]:
            console.print(f"[cyan]{s.name}[/cyan] v{s.version} — {s.description[:100]}")

    asyncio.run(_search())


@skills_app.command("register")
def register_skill(
    filepath: str = typer.Argument(..., help="Path to skill YAML file"),
):
    """Register a skill from a YAML file."""
    engine = get_engine()

    async def _register():
        await engine.initialize()
        skill = await engine.skills.register_from_file(Path(filepath))
        console.print(f"[green]✓[/green] Registered: {skill.name} v{skill.version}")

    asyncio.run(_register())


# ─── Graph subcommands ─────────────────────────────────────────────────

@graph_app.command("build")
def build_graph(repo_path: str = typer.Argument(..., help="Path to repository")):
    """Build knowledge graph from a codebase."""
    engine = get_engine()

    async def _build():
        await engine.initialize()
        with Progress(
            SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task("[cyan]Building knowledge graph...", total=None)
            graph = engine.knowledge._builder
            await graph.build_from_repo(Path(repo_path))
            progress.stop()

        stats = engine.knowledge.stats()
        console.print(f"[green]✓[/green] Graph built: {stats.node_count} nodes, {stats.edge_count} edges")

    asyncio.run(_build())


@graph_app.command("stats")
def graph_stats():
    """Show knowledge graph statistics."""
    engine = get_engine()

    async def _stats():
        await engine.initialize()
        stats = engine.knowledge.stats()
        console.print(Panel.fit(
            f"Nodes: {stats.node_count}\n"
            f"Edges: {stats.edge_count}\n"
            f"Density: {stats.density}\n"
            f"Types: {json.dumps(stats.node_types, indent=2)}",
            title="Knowledge Graph Stats",
        ))

    asyncio.run(_stats())


# ─── Context subcommands ───────────────────────────────────────────────

@context_app.command("analyze")
def analyze_context(
    project_path: str = typer.Argument(..., help="Path to project"),
):
    """Analyze AI context debt in a project."""
    engine = get_engine()

    async def _analyze():
        await engine.initialize()
        gaps = await engine.context.analyze(Path(project_path), engine.knowledge)

        severity_colors = {
            "critical": "red",
            "high": "orange1",
            "medium": "yellow",
            "low": "green",
        }

        for gap in gaps:
            color = severity_colors.get(gap.severity.value, "white")
            console.print(f"[{color}]●[/{color}] [{gap.severity.value.upper()}] {gap.gap_type.value}: {gap.description}")

        console.print(f"\nTotal: {len(gaps)} gaps")

    asyncio.run(_analyze())


# ─── Task subcommands ──────────────────────────────────────────────────

@task_app.command("dispatch")
def dispatch_task(
    goal: str = typer.Argument(..., help="Task goal description"),
    skills: Optional[str] = typer.Option(None, "--skills", help="Comma-separated skill names"),
    priority: int = typer.Option(0, "--priority", help="Task priority (higher = more urgent)"),
):
    """Dispatch a task to the agent orchestration engine."""
    engine = get_engine()

    async def _dispatch():
        await engine.initialize()
        skill_list = skills.split(",") if skills else []
        task = await engine.orchestrator.dispatch(
            goal=goal, skill_bundle=skill_list, priority=priority
        )
        console.print(f"[green]✓[/green] Task dispatched: {task.id[:8]}")
        console.print(f"  Goal: {task.goal}")
        console.print(f"  Status: {task.status.value}")

    asyncio.run(_dispatch())


@task_app.command("list")
def list_tasks(
    status: Optional[str] = typer.Option(None, "--status", help="Filter by status"),
):
    """List tasks."""
    engine = get_engine()

    async def _list():
        await engine.initialize()
        from skillforge.core.models import TaskStatus

        ts = TaskStatus(status) if status else None
        tasks = await engine.orchestrator.list_tasks(status=ts)

        if not tasks:
            console.print("[dim]No tasks found.[/dim]")
            return

        table = Table(title=f"Tasks ({len(tasks)})")
        table.add_column("ID", style="dim")
        table.add_column("Goal")
        table.add_column("Status")
        table.add_column("Agent")

        status_colors = {
            "completed": "green",
            "in_progress": "cyan",
            "pending": "yellow",
            "failed": "red",
        }

        for t in tasks:
            color = status_colors.get(t.status.value, "white")
            table.add_row(
                t.id[:8],
                t.goal[:60],
                f"[{color}]{t.status.value}[/{color}]",
                t.assigned_agent[:8] if t.assigned_agent else "-",
            )

        console.print(table)

    asyncio.run(_list())


# ─── Entry point ───────────────────────────────────────────────────────

def main():
    app()


if __name__ == "__main__":
    main()
