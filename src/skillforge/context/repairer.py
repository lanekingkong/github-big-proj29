"""Context Repairer — generate repair plans for detected context gaps."""

from __future__ import annotations

import logging
from typing import List, Optional

from skillforge.core.models import (
    ContextGap,
    RepairSuggestion,
    GapType,
    GapSeverity,
    Skill,
    SkillCategory,
    SkillPrompt,
    SkillValidation,
)
from skillforge.knowledge.graph import KnowledgeGraph
from skillforge.skill.registry import SkillRegistry
from skillforge.context.bridge import ContextBridge

logger = logging.getLogger(__name__)


class ContextRepairer:
    """
    Generate repair plans for detected context gaps.

    For each gap, suggests concrete actions: create new skills,
    update documentation, refactor code, or add validations.
    """

    def __init__(
        self,
        kg: KnowledgeGraph,
        registry: SkillRegistry,
        bridge: ContextBridge,
    ):
        self.kg = kg
        self.registry = registry
        self.bridge = bridge

    async def generate_repair_plan(
        self, gaps: List[ContextGap]
    ) -> List[RepairSuggestion]:
        """Generate repair suggestions for each gap."""
        suggestions: List[RepairSuggestion] = []

        for gap in gaps:
            repairs = await self._repair_gap(gap)
            suggestions.extend(repairs)

        logger.info(f"Generated {len(suggestions)} repair suggestions for {len(gaps)} gaps")
        return suggestions

    async def _repair_gap(self, gap: ContextGap) -> List[RepairSuggestion]:
        """Generate repair suggestions for a single gap."""
        suggestions: List[RepairSuggestion] = []

        if gap.gap_type == GapType.MISSING_SKILL:
            repair = await self._create_skill_for_gap(gap)
            suggestions.append(repair)

        elif gap.gap_type == GapType.UNDOCUMENTED_API:
            suggestions.append(
                RepairSuggestion(
                    gap_id=gap.id,
                    action="add_documentation",
                    description=f"Add docstring/documentation for: {gap.description}",
                    estimated_effort="low",
                    auto_applicable=True,
                )
            )

        elif gap.gap_type == GapType.ORPHAN_CODE:
            suggestions.append(
                RepairSuggestion(
                    gap_id=gap.id,
                    action="integrate_or_remove",
                    description=f"Orphan code detected — review whether to integrate or remove: {gap.description}",
                    estimated_effort="medium",
                )
            )

        elif gap.gap_type == GapType.CONFLICTING_RULES:
            suggestions.append(
                RepairSuggestion(
                    gap_id=gap.id,
                    action="refactor_pattern",
                    description=f"Conflicting patterns — consider splitting into separate modules: {gap.description}",
                    estimated_effort="high",
                )
            )

        elif gap.gap_type == GapType.BROKEN_DEPENDENCY:
            suggestions.append(
                RepairSuggestion(
                    gap_id=gap.id,
                    action="break_cycle",
                    description=f"Circular dependency — restructure to break the cycle: {gap.description}",
                    estimated_effort="high",
                )
            )

        elif gap.gap_type == GapType.OUTDATED_CONTEXT:
            suggestions.append(
                RepairSuggestion(
                    gap_id=gap.id,
                    action="update_context",
                    description=f"Update outdated context: {gap.description}",
                    estimated_effort="low",
                    auto_applicable=True,
                )
            )

        else:
            suggestions.append(
                RepairSuggestion(
                    gap_id=gap.id,
                    action="manual_review",
                    description=f"Manual review needed: {gap.description}",
                    estimated_effort="medium",
                )
            )

        return suggestions

    async def _create_skill_for_gap(self, gap: ContextGap) -> RepairSuggestion:
        """Generate a skill template to fill a missing skill gap."""
        skill_name = gap.suggested_skill or gap.description[:50].replace(" ", "-").lower()

        skill_template = Skill(
            name=skill_name,
            version="0.1.0",
            category=SkillCategory.CODING,
            description=f"Auto-generated skill to address: {gap.description}",
            tags=["auto-generated", "context-repair"],
            prompts=[
                SkillPrompt(
                    role="system",
                    content=f"You are an expert in {skill_name}. Follow best practices and ensure code quality.",
                    priority=0,
                )
            ],
            validations=[
                SkillValidation(
                    rule=f"Verify {skill_name} best practices are followed",
                    severity=gap.severity,
                )
            ],
        )

        return RepairSuggestion(
            gap_id=gap.id,
            action="create_skill",
            description=f"Create new skill: {skill_name}",
            skill_template=skill_template,
            estimated_effort="medium",
        )

    async def apply_repairs(
        self, suggestions: List[RepairSuggestion], auto_apply: bool = False
    ) -> List[RepairSuggestion]:
        """Apply repair suggestions (creates skills, etc.)."""
        applied = []

        for suggestion in suggestions:
            if suggestion.action == "create_skill" and suggestion.skill_template:
                if auto_apply or suggestion.auto_applicable:
                    try:
                        await self.registry.register(suggestion.skill_template)
                        applied.append(suggestion)
                        logger.info(f"Applied repair: created skill {suggestion.skill_template.name}")
                    except Exception as e:
                        logger.error(f"Failed to apply repair: {e}")

        return applied
