from __future__ import annotations

import ast
from pathlib import Path


def test_only_egress_package_imports_anthropic() -> None:
    src_root = Path(__file__).resolve().parents[1] / "src" / "wellness"
    offenders: list[str] = []

    for path in src_root.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported = {node.module} if node.module else set()
            else:
                continue

            if "anthropic" in imported and "egress" not in path.parts:
                offenders.append(str(path))

    assert offenders == []
