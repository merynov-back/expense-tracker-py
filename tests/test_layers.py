import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"


def imported_modules(path: Path) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(ast.parse(path.read_text(), filename=str(path))):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.append(node.module)
    return modules


def test_router_and_service_do_not_import_sqlalchemy() -> None:
    files = sorted(APP.glob("*/router.py")) + sorted(APP.glob("*/service.py"))
    assert files
    violations = [
        f"{path.relative_to(APP.parent)}: {module}"
        for path in files
        for module in imported_modules(path)
        if module == "sqlalchemy" or module.startswith("sqlalchemy.")
    ]
    assert violations == []
