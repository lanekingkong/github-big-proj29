# SkillForge — Enterprise AI Skill Asset Management Platform
"""
SkillForge: Eliminate AI Context Debt.

SkillForge transforms enterprise knowledge into AI-executable skills,
builds multi-dimensional knowledge graphs, and orchestrates AI agents
for collaborative software development.
"""

__version__ = "0.1.0"
__author__ = "SkillForge Contributors"

from skillforge.core.config import Settings
from skillforge.core.engine import SkillForgeEngine

__all__ = ["Settings", "SkillForgeEngine", "__version__"]
