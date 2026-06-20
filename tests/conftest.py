"""Pytest configuration and shared fixtures."""

import pytest
import tempfile
from pathlib import Path


@pytest.fixture(scope="session")
def test_data_dir():
    """Create a temporary data directory for tests."""
    with tempfile.TemporaryDirectory(prefix="skillforge_test_") as tmp:
        yield Path(tmp)


@pytest.fixture(autouse=True)
def reset_engine():
    """Reset the global engine state between tests."""
    from skillforge.core.engine import SkillForgeEngine

    # Clear any cached engine instances
    SkillForgeEngine._instance = None
    yield
    SkillForgeEngine._instance = None
