"""Skill Registry — manage, validate, and distribute AI skills."""

from __future__ import annotations

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List, Iterator
from collections import OrderedDict

import yaml

from skillforge.core.models import (
    Skill,
    SkillStatus,
    SkillCategory,
    SkillPrompt,
    SkillValidation,
    SkillDependency,
)

logger = logging.getLogger(__name__)


class SkillRegistry:
    """
    Central registry for AI skills.

    Skills are stored as YAML files in the storage directory.
    Supports versioning, dependency resolution, validation, and searching.

    Skill file format (skillforge-skill.yaml):
        name: "my-skill"
        version: "0.1.0"
        category: coding
        description: "Skill description"
        prompts:
          - role: system
            content: "You are an expert in..."
            priority: 0
        validations:
          - rule: "imports must be sorted"
            severity: medium
            auto_fix: true
        dependencies:
          - skill_id: "base-python"
            version_range: ">=0.1.0"
    """

    def __init__(self, storage_dir: Path):
        self.storage_dir = Path(storage_dir)
        self._skills: OrderedDict[str, Skill] = OrderedDict()
        self._skills_cache: Dict[str, Skill] = {}

    async def initialize(self) -> None:
        """Load all skills from storage."""
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        await self._load_all()

    # ─── Length support ───

    def __len__(self) -> int:
        return len(self._skills)

    # ─── CRUD Operations ─────────────────────────────────────────────────

    async def register(self, skill: Skill) -> Skill:
        """Register a new skill or update an existing one."""
        # Check for name conflicts
        for existing in self._skills.values():
            if existing.name == skill.name and existing.version == skill.version:
                # Update existing
                skill.id = existing.id
                skill.usage_count = existing.usage_count
                break

        skill.updated_at = datetime.utcnow()
        self._skills[skill.id] = skill
        self._skills_cache[skill.name] = skill

        await self._save_skill(skill)
        logger.info(f"Registered skill: {skill.name} v{skill.version}")
        return skill

    async def get(self, skill_id: str) -> Optional[Skill]:
        """Get a skill by ID."""
        return self._skills.get(skill_id)

    async def get_by_name(self, name: str) -> Optional[Skill]:
        """Get the latest version of a skill by name."""
        return self._skills_cache.get(name)

    async def list_all(
        self,
        category: Optional[SkillCategory] = None,
        status: Optional[SkillStatus] = None,
        tags: Optional[List[str]] = None,
    ) -> List[Skill]:
        """List skills with optional filters."""
        results = list(self._skills.values())

        if category:
            results = [s for s in results if s.category == category]
        if status:
            results = [s for s in results if s.status == status]
        if tags:
            results = [s for s in results if all(t in s.tags for t in tags)]

        return sorted(results, key=lambda s: s.usage_count, reverse=True)

    async def search(self, query: str) -> List[Skill]:
        """Search skills by name, description, or tags."""
        query_lower = query.lower()
        results = []
        for skill in self._skills.values():
            if (
                query_lower in skill.name.lower()
                or query_lower in skill.description.lower()
                or any(query_lower in tag.lower() for tag in skill.tags)
            ):
                results.append(skill)
        return sorted(results, key=lambda s: s.rating, reverse=True)

    async def register_from_file(self, filepath: Path) -> Skill:
        """Register a skill from a YAML file."""
        with open(filepath, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        skill = self._parse_skill_data(data)
        return await self.register(skill)

    async def delete(self, skill_id: str) -> bool:
        """Delete a skill (archive it)."""
        skill = self._skills.get(skill_id)
        if not skill:
            return False

        skill.status = SkillStatus.ARCHIVED
        skill.updated_at = datetime.utcnow()
        await self._save_skill(skill)
        logger.info(f"Archived skill: {skill.name}")
        return True

    async def publish(self, skill_id: str) -> Optional[Skill]:
        """Publish a draft skill."""
        skill = self._skills.get(skill_id)
        if not skill:
            return None

        # Validate before publishing
        errors = await self.validate(skill)
        if errors:
            raise ValueError(f"Cannot publish: {len(errors)} validation errors")

        skill.status = SkillStatus.PUBLISHED
        return await self.register(skill)

    # ─── Validation ──────────────────────────────────────────────────────

    async def validate(self, skill: Skill) -> List[str]:
        """Validate a skill for correctness and completeness."""
        errors = []

        if not skill.name or len(skill.name) < 3:
            errors.append("Skill name must be at least 3 characters")
        if not skill.description:
            errors.append("Skill description is required")
        if not skill.prompts:
            errors.append("Skill must have at least one prompt")

        # Check dependencies exist
        for dep in skill.dependencies:
            dep_skill = await self.get_by_name(dep.skill_id)
            if dep.required and not dep_skill:
                errors.append(f"Required dependency not found: {dep.skill_id}")

        # Validate each prompt
        for i, prompt in enumerate(skill.prompts):
            if not prompt.content:
                errors.append(f"Prompt #{i} has no content")

        return errors

    async def resolve_dependencies(
        self, skill: Skill, resolved: Optional[set] = None
    ) -> List[Skill]:
        """Resolve all transitive dependencies for a skill."""
        if resolved is None:
            resolved = set()

        result = []
        for dep in skill.dependencies:
            dep_skill = await self.get_by_name(dep.skill_id)
            if dep_skill and dep_skill.id not in resolved:
                resolved.add(dep_skill.id)
                # Recurse
                sub_deps = await self.resolve_dependencies(dep_skill, resolved)
                result.extend(sub_deps)
                result.append(dep_skill)

        return result

    # ─── Export / Import ─────────────────────────────────────────────────

    async def export_skill_bundle(
        self, skill_ids: List[str], output_dir: Path
    ) -> Path:
        """Export a set of skills as a portable bundle."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for skill_id in skill_ids:
            skill = self._skills.get(skill_id)
            if skill:
                filepath = output_dir / f"{skill.name}.yaml"
                await self._save_skill_to_path(skill, filepath)

        return output_dir

    # ─── Internal Methods ────────────────────────────────────────────────

    def _parse_skill_data(self, data: Dict[str, Any]) -> Skill:
        """Parse raw YAML data into a Skill model."""
        prompts = [
            SkillPrompt(**p) if isinstance(p, dict) else p
            for p in data.get("prompts", [])
        ]
        validations = [
            SkillValidation(**v) if isinstance(v, dict) else v
            for v in data.get("validations", [])
        ]
        dependencies = [
            SkillDependency(**d) if isinstance(d, dict) else d
            for d in data.get("dependencies", [])
        ]

        return Skill(
            name=data["name"],
            version=data.get("version", "0.1.0"),
            category=SkillCategory(data.get("category", "custom")),
            description=data.get("description", ""),
            tags=data.get("tags", []),
            prompts=prompts,
            validations=validations,
            dependencies=dependencies,
            metadata=data.get("metadata", {}),
            author=data.get("author", ""),
            status=SkillStatus(data.get("status", "draft")),
        )

    async def _load_all(self) -> None:
        """Load all skill files from the storage directory."""
        for filepath in self.storage_dir.glob("*.yaml"):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                if data and "name" in data:
                    skill = self._parse_skill_data(data)
                    self._skills[skill.id] = skill
                    self._skills_cache[skill.name] = skill
            except Exception as e:
                logger.warning(f"Failed to load skill from {filepath}: {e}")

        logger.info(f"Loaded {len(self._skills)} skills from {self.storage_dir}")

    async def _save_skill(self, skill: Skill) -> None:
        """Save a skill to disk."""
        filepath = self.storage_dir / f"{skill.name}.yaml"
        await self._save_skill_to_path(skill, filepath)

    async def _save_skill_to_path(self, skill: Skill, filepath: Path) -> None:
        """Save a skill to a specific file path."""
        data = {
            "name": skill.name,
            "version": skill.version,
            "category": skill.category.value,
            "status": skill.status.value,
            "description": skill.description,
            "tags": skill.tags,
            "author": skill.author,
            "prompts": [
                {"role": p.role, "content": p.content, "priority": p.priority}
                for p in skill.prompts
            ],
            "validations": [
                {
                    "rule": v.rule,
                    "severity": v.severity.value,
                    "auto_fix": v.auto_fix,
                }
                for v in skill.validations
            ],
            "dependencies": [
                {
                    "skill_id": d.skill_id,
                    "version_range": d.version_range,
                    "required": d.required,
                }
                for d in skill.dependencies
            ],
            "metadata": skill.metadata,
        }
        with open(filepath, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)
