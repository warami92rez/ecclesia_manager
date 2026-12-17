"""Reglas de dependencia entre capas (docs/03-estructura-repositorio.md). No requiere BD."""

import ast
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[2] / "app"

# capa -> prefijos de módulo que NO puede importar
FORBIDDEN: dict[str, tuple[str, ...]] = {
    "models": ("app.api", "app.services", "app.repositories", "app.workers", "fastapi"),
    "repositories": ("app.api", "app.services", "app.workers", "fastapi"),
    "services": ("app.api", "app.workers", "fastapi"),
    "workers": ("app.api", "fastapi"),
    "schemas": ("app.api", "app.services", "app.repositories", "app.workers", "fastapi"),
    "core": ("app.services", "app.repositories", "app.workers"),
}


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def _violations(layer: str, forbidden: tuple[str, ...]) -> list[str]:
    problems: list[str] = []
    for path in sorted((APP_DIR / layer).rglob("*.py")):
        for module in _imports(path):
            if any(module == f or module.startswith(f + ".") for f in forbidden):
                problems.append(f"{path.relative_to(APP_DIR)} importa {module}")
    return problems


@pytest.mark.parametrize("layer", sorted(FORBIDDEN))
def test_layer_does_not_import_forbidden_modules(layer: str) -> None:
    exceptions = {
        # core.db expone la dependencia de FastAPI get_session y core.errors/middleware son adaptadores HTTP.
        "core": {"fastapi"},
    }
    forbidden = tuple(f for f in FORBIDDEN[layer] if f not in exceptions.get(layer, set()))
    assert _violations(layer, forbidden) == []
