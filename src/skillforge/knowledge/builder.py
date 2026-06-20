"""Knowledge Graph Builder — analyze codebases and build knowledge graphs."""

from __future__ import annotations

import ast
import logging
from pathlib import Path
from typing import Optional, List, Dict, Set

from skillforge.core.models import KnowledgeNode, KnowledgeEdge, NodeType, RelationType
from skillforge.knowledge.graph import KnowledgeGraph

logger = logging.getLogger(__name__)

# File extensions to analyze
CODE_EXTENSIONS: Set[str] = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs",
    ".java", ".kt", ".swift", ".c", ".cpp", ".h", ".hpp",
    ".rb", ".php", ".cs", ".scala", ".vue", ".svelte",
}
DOC_EXTENSIONS: Set[str] = {
    ".md", ".mdx", ".rst", ".txt", ".adoc",
}
CONFIG_EXTENSIONS: Set[str] = {
    ".yaml", ".yml", ".json", ".toml", ".ini", ".cfg",
    ".env", ".dockerfile", "Dockerfile",
}
IGNORE_DIRS: Set[str] = {
    ".git", "__pycache__", "node_modules", ".venv", "venv",
    ".tox", ".eggs", "dist", "build", ".next", ".cache",
    "target", ".gradle", ".idea", ".vscode",
}


class GraphBuilder:
    """
    Analyze source code repositories and build knowledge graphs.

    Parses Python/JavaScript/TypeScript/Go sources, extracts structure,
    and creates nodes and edges representing code relationships.
    """

    def __init__(self, kg: KnowledgeGraph):
        self.kg = kg
        self._node_counter = 0

    async def build_from_repo(self, repo_path: Path) -> KnowledgeGraph:
        """Build complete knowledge graph from a repository."""
        repo_path = Path(repo_path)

        if not repo_path.exists():
            raise FileNotFoundError(f"Repository not found: {repo_path}")

        logger.info(f"Building knowledge graph from: {repo_path}")

        # Add repo root node
        root = KnowledgeNode(
            node_type=NodeType.CODE_MODULE,
            name=repo_path.name,
            labels=["repository", "root"],
            properties={"path": str(repo_path.absolute())},
            source_file=str(repo_path),
        )
        self.kg.add_node(root)
        self._node_counter += 1

        # Traverse directory
        for filepath in repo_path.rglob("*"):
            if self._should_skip(filepath):
                continue

            if filepath.is_file():
                suffix = filepath.suffix.lower()
                filename = filepath.name.lower()

                if suffix in CODE_EXTENSIONS:
                    await self._parse_code_file(filepath, root.id)
                elif suffix in DOC_EXTENSIONS:
                    await self._parse_doc_file(filepath, root.id)
                elif suffix in CONFIG_EXTENSIONS or filename in ("dockerfile", "makefile"):
                    await self._parse_config_file(filepath, root.id)

        logger.info(
            f"Graph built: {self.kg.node_count} nodes, "
            f"{self.kg.graph.number_of_edges()} edges"
        )
        return self.kg

    async def _parse_code_file(self, filepath: Path, parent_id: str) -> None:
        """Parse a code file and extract structure."""
        relative = self._relative_path(filepath)

        # File node
        file_node = KnowledgeNode(
            node_type=NodeType.CODE_MODULE,
            name=filepath.name,
            labels=["file", "code", filepath.suffix.lstrip(".")],
            properties={"path": str(filepath.absolute()), "relative": relative},
            source_file=str(filepath),
        )
        self.kg.add_node(file_node)
        self.kg.add_edge(
            KnowledgeEdge(
                source_id=parent_id,
                target_id=file_node.id,
                relation=RelationType.CONTAINS,
                weight=0.8,
            )
        )

        # Python-specific parsing
        if filepath.suffix == ".py":
            await self._parse_python_file(filepath, file_node.id)

    async def _parse_python_file(self, filepath: Path, parent_id: str) -> None:
        """Parse a Python file and extract classes, functions, imports."""
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                source = f.read()
            tree = ast.parse(source, filename=str(filepath))
        except (SyntaxError, UnicodeDecodeError) as e:
            logger.debug(f"Failed to parse {filepath}: {e}")
            return

        # Extract imports
        imports = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    full = f"{module}.{alias.name}" if module else alias.name
                    imports.append(full)

            # Extract classes
            if isinstance(node, ast.ClassDef):
                class_node = KnowledgeNode(
                    node_type=NodeType.CODE_CLASS,
                    name=node.name,
                    labels=["class", "python"],
                    properties={
                        "line": node.lineno,
                        "bases": [
                            self._get_name(b) for b in node.bases
                        ],
                    },
                    source_file=str(filepath),
                    source_line=node.lineno,
                )
                self.kg.add_node(class_node)
                self.kg.add_edge(
                    KnowledgeEdge(
                        source_id=parent_id,
                        target_id=class_node.id,
                        relation=RelationType.CONTAINS,
                    )
                )

                # Methods
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        func_node = KnowledgeNode(
                            node_type=NodeType.CODE_FUNCTION,
                            name=child.name,
                            labels=["method", "python"],
                            properties={"line": child.lineno},
                            source_file=str(filepath),
                            source_line=child.lineno,
                        )
                        self.kg.add_node(func_node)
                        self.kg.add_edge(
                            KnowledgeEdge(
                                source_id=class_node.id,
                                target_id=func_node.id,
                                relation=RelationType.CONTAINS,
                                weight=0.5,
                            )
                        )

            # Top-level functions
            if isinstance(node, ast.FunctionDef) or isinstance(
                node, ast.AsyncFunctionDef
            ):
                # Check if this is a top-level function (not inside a class)
                for parent in ast.walk(tree):
                    if isinstance(parent, ast.ClassDef) and node in ast.walk(parent):
                        break
                else:
                    func_node = KnowledgeNode(
                        node_type=NodeType.CODE_FUNCTION,
                        name=node.name,
                        labels=["function", "python"],
                        properties={"line": node.lineno},
                        source_file=str(filepath),
                        source_line=node.lineno,
                    )
                    self.kg.add_node(func_node)
                    self.kg.add_edge(
                        KnowledgeEdge(
                            source_id=parent_id,
                            target_id=func_node.id,
                            relation=RelationType.CONTAINS,
                            weight=0.5,
                        )
                    )

    async def _parse_doc_file(self, filepath: Path, parent_id: str) -> None:
        """Parse a documentation file."""
        relative = self._relative_path(filepath)

        doc_node = KnowledgeNode(
            node_type=NodeType.DOC_PAGE,
            name=filepath.stem,
            labels=["documentation", filepath.suffix.lstrip(".")],
            properties={"path": str(filepath.absolute()), "relative": relative},
            source_file=str(filepath),
        )
        self.kg.add_node(doc_node)
        self.kg.add_edge(
            KnowledgeEdge(
                source_id=parent_id,
                target_id=doc_node.id,
                relation=RelationType.DOCUMENTS,
                weight=0.3,
            )
        )

    async def _parse_config_file(self, filepath: Path, parent_id: str) -> None:
        """Parse a configuration file."""
        relative = self._relative_path(filepath)

        config_node = KnowledgeNode(
            node_type=NodeType.CONFIG,
            name=filepath.name,
            labels=["config", filepath.suffix.lstrip(".")],
            properties={"path": str(filepath.absolute()), "relative": relative},
            source_file=str(filepath),
        )
        self.kg.add_node(config_node)
        self.kg.add_edge(
            KnowledgeEdge(
                source_id=parent_id,
                target_id=config_node.id,
                relation=RelationType.CONFIGURES,
                weight=0.5,
            )
        )

    def _should_skip(self, path: Path) -> bool:
        """Check if a path should be skipped."""
        parts = set(path.parts)
        if parts & IGNORE_DIRS:
            return True
        if path.name.startswith(".") and path.name not in (".env",):
            return True
        return False

    def _relative_path(self, filepath: Path, relative_to: Optional[Path] = None) -> str:
        """Get relative path for a file."""
        # Simple relative path extraction
        parts = filepath.parts
        return "/".join(parts[-3:]) if len(parts) >= 3 else str(filepath.name)

    def _get_name(self, node: ast.AST) -> str:
        """Extract name from an AST node."""
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            return f"{self._get_name(node.value)}.{node.attr}"
        return str(node)
