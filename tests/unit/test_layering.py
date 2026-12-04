"""Import-lint: enforce routers -> services -> repositories -> models (nobody imports upward)."""
import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[2] / "app"
# layer -> layers it must NOT import
FORBIDDEN = {
    "models": {"repositories", "services", "routers"},
    "repositories": {"services", "routers"},
    "services": {"routers"},
    "schemas": {"repositories", "services", "routers"},
    "utils": {"repositories", "services", "routers"},
}


def test_no_upward_imports():
    violations = []
    for layer, banned in FORBIDDEN.items():
        for path in (APP / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                mods = []
                if isinstance(node, ast.ImportFrom) and node.module:
                    mods = [node.module]
                elif isinstance(node, ast.Import):
                    mods = [a.name for a in node.names]
                for m in mods:
                    parts = m.split(".")
                    if parts[0] == "app" and len(parts) > 1 and parts[1] in banned:
                        violations.append(f"{path.relative_to(APP)} imports {m}")
    assert not violations, violations
