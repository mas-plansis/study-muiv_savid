"""Проверяем имена в тех же файлах, которые анализирует Ruff."""

import ast
import subprocess
import sys
from pathlib import Path


def declared_name(node):
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
        return node.id
    if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
        return node.attr
    if isinstance(node, ast.arg):
        return node.arg
    if isinstance(node, ast.alias):
        return node.asname or node.name.split(".")[0]
    if isinstance(node, ast.MatchMapping):
        return node.rest
    if isinstance(
        node,
        (
            ast.FunctionDef,
            ast.AsyncFunctionDef,
            ast.ClassDef,
            ast.ExceptHandler,
            ast.MatchAs,
            ast.MatchStar,
            ast.TypeVar,
            ast.TypeVarTuple,
            ast.ParamSpec,
        ),
    ):
        return node.name
    return None


def coordinate_targets(node):
    """Разрешаем распаковку пары координат и чтение атрибутов точки."""
    if (
        isinstance(node, (ast.List, ast.Tuple))
        and isinstance(node.ctx, ast.Store)
        and [getattr(item, "id", None) for item in node.elts] == ["x", "y"]
    ):
        return node.elts
    if isinstance(node, ast.Assign) and isinstance(node.value, ast.Attribute):
        return [
            target
            for target in node.targets
            if isinstance(target, ast.Name)
            and target.id in {"x", "y"}
            and target.id == node.value.attr
        ]
    return []


def violations(source):
    tree = ast.parse(source)
    coordinates = {target for node in ast.walk(tree) for target in coordinate_targets(node)}
    for node in ast.walk(tree):
        if node in coordinates:
            continue
        name = declared_name(node)
        if name and len(name) == 1 and name.isalpha():
            yield node.lineno, name


def main():
    files = subprocess.check_output(
        [sys.executable, "-m", "ruff", "check", "--show-files", "."], text=True
    )
    failed = False
    for filename in files.splitlines():
        path = Path(filename).absolute()
        if path.suffix not in {".py", ".pyi"}:
            continue
        for line, name in sorted(violations(path.read_bytes())):
            print(
                f"{path.relative_to(Path.cwd())}:{line}: Однобуквенное имя «{name}». Укажите назначение."
            )
            failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
