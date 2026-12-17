import importlib

import pytest

MODULES = [
    "app",
    "app.core",
    "app.users",
    "app.categories",
    "app.expenses",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    assert importlib.import_module(name) is not None
