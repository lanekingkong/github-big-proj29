"""Tests for Skill Registry."""

import pytest
from pathlib import Path

from skillforge.core.models import (
    Skill,
    SkillCategory,
    SkillStatus,
)
from skillforge.skills.registry import SkillRegistry


@pytest.fixture
def registry(tmp_path):
    """Create a temporary skill registry."""
    reg = SkillRegistry(data_dir=tmp_path)
    return reg


@pytest.mark.asyncio
async def test_register_skill(registry):
    """Test registering a new skill."""
    skill = Skill(
        name="test-skill",
        version="0.1.0",
        category=SkillCategory.CODING,
        description="A test skill",
        tags=["testing", "unittest"],
        author="Test Author",
    )

    registered = await registry.register(skill)
    assert registered.name == "test-skill"
    assert registered.status == SkillStatus.DRAFT
    assert registered.usage_count == 0


@pytest.mark.asyncio
async def test_get_skill(registry):
    """Test retrieving a skill by ID."""
    skill = Skill(
        name="get-test",
        version="0.1.0",
        category=SkillCategory.CUSTOM,
    )
    registered = await registry.register(skill)

    retrieved = await registry.get(registered.id)
    assert retrieved is not None
    assert retrieved.name == "get-test"


@pytest.mark.asyncio
async def test_get_nonexistent_skill(registry):
    """Test retrieving a non-existent skill returns None."""
    result = await registry.get("nonexistent-id")
    assert result is None


@pytest.mark.asyncio
async def test_list_all_skills(registry):
    """Test listing all skills."""
    for i in range(3):
        skill = Skill(
            name=f"skill-{i}",
            version="0.1.0",
            category=SkillCategory.CUSTOM,
        )
        await registry.register(skill)

    skills = await registry.list_all()
    assert len(skills) == 3


@pytest.mark.asyncio
async def test_list_by_category(registry):
    """Test filtering skills by category."""
    skill1 = Skill(name="code-skill", category=SkillCategory.CODING)
    skill2 = Skill(name="deploy-skill", category=SkillCategory.DEVOPS)

    await registry.register(skill1)
    await registry.register(skill2)

    coding_skills = await registry.list_all(category=SkillCategory.CODING)
    assert len(coding_skills) == 1
    assert coding_skills[0].name == "code-skill"


@pytest.mark.asyncio
async def test_list_by_status(registry):
    """Test filtering skills by status."""
    skill = Skill(name="draft-skill", category=SkillCategory.CUSTOM)
    registered = await registry.register(skill)
    assert registered.status == SkillStatus.DRAFT

    drafts = await registry.list_all(status=SkillStatus.DRAFT)
    assert len(drafts) == 1

    published = await registry.list_all(status=SkillStatus.PUBLISHED)
    assert len(published) == 0


@pytest.mark.asyncio
async def test_search_skills(registry):
    """Test searching skills."""
    await registry.register(Skill(
        name="python-coder",
        description="Python coding assistant",
        tags=["python", "code"],
    ))
    await registry.register(Skill(
        name="web-builder",
        description="Web development helper",
        tags=["web", "frontend"],
    ))
    await registry.register(Skill(
        name="deployment-orchestrator",
        description="CI/CD deployment",
        tags=["devops", "deployment"],
    ))

    results = await registry.search("python")
    assert len(results) == 1
    assert results[0].name == "python-coder"

    results = await registry.search("deploy")
    assert len(results) == 1
    assert results[0].name == "deployment-orchestrator"

    results = await registry.search("nonexistent")
    assert len(results) == 0


@pytest.mark.asyncio
async def test_version_management(registry):
    """Test skill version management."""
    skill = Skill(name="versioned-skill", version="0.1.0")
    await registry.register(skill)

    new_version = Skill(name="versioned-skill", version="0.2.0")
    await registry.register(new_version)

    versions = await registry.get_versions("versioned-skill")
    assert len(versions) == 2
    assert versions[0] > versions[1]  # Latest first


@pytest.mark.asyncio
async def test_dependency_resolution(registry):
    """Test resolving skill dependencies."""
    base = Skill(name="base-skill", version="0.1.0")
    base_reg = await registry.register(base)

    dep = Skill(
        name="dependent-skill",
        version="0.1.0",
        dependencies=["base-skill"],
    )
    await registry.register(dep)

    resolved = await registry.resolve_dependencies("dependent-skill")
    assert "base-skill" in resolved
    assert len(resolved) == 2


@pytest.mark.asyncio
async def test_cyclic_dependency_detection(registry):
    """Test that cyclic dependencies are detected."""
    skill_a = Skill(name="skill-a", dependencies=["skill-b"])
    skill_b = Skill(name="skill-b", dependencies=["skill-a"])

    await registry.register(skill_a)
    await registry.register(skill_b)

    with pytest.raises(ValueError, match="circular"):
        await registry.resolve_dependencies("skill-a")


@pytest.mark.asyncio
async def test_delete_skill(registry):
    """Test deleting a skill."""
    skill = Skill(name="delete-test")
    registered = await registry.register(skill)

    assert await registry.delete(registered.id) is True
    assert await registry.get(registered.id) is None


@pytest.mark.asyncio
async def test_import_export_yaml(registry, tmp_path):
    """Test YAML import and export."""
    skill = Skill(
        name="yaml-skill",
        version="0.1.0",
        category=SkillCategory.CODING,
        description="YAML test",
        tags=["yaml"],
        author="Test",
    )
    registered = await registry.register(skill)

    # Export
    yaml_path = tmp_path / "exported_skill.yaml"
    await registry.export_yaml(registered.id, yaml_path)
    assert yaml_path.exists()

    # Import
    imported = await registry.import_yaml(yaml_path)
    assert imported.name == "yaml-skill"
    assert imported.description == "YAML test"
