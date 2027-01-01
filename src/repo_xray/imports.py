"""Static local Python import relationships. No project modules are imported."""

import ast
from collections import defaultdict
from pathlib import PurePosixPath

from repo_xray.models import ImportAnalysis


def module_name(path: str) -> str | None:
    parts = list(PurePosixPath(path).with_suffix("").parts)
    if parts and parts[0] == "src":
        parts.pop(0)
    if parts and parts[-1] == "__init__":
        parts.pop()
    if not parts or not all(part.isidentifier() for part in parts):
        return None
    return ".".join(parts)


def analyze_imports(trees: dict[str, ast.Module]) -> ImportAnalysis:
    candidates: dict[str, list[str]] = defaultdict(list)
    for path in trees:
        if name := module_name(path):
            candidates[name].append(path)
    modules = {name: paths[0] for name, paths in candidates.items() if len(paths) == 1}
    edges: set[tuple[str, str]] = set()
    for name, path in modules.items():
        package = name if PurePosixPath(path).name == "__init__.py" else name.rpartition(".")[0]
        for node in ast.walk(trees[path]):
            targets: list[str] = []
            if isinstance(node, ast.Import):
                targets.extend(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = package.split(".") if package else []
                    if node.level > len(parts):
                        continue
                    base = ".".join(parts[: len(parts) - node.level + 1])
                    base = ".".join(part for part in (base, node.module) if part)
                else:
                    base = node.module or ""
                for alias in node.names:
                    child = f"{base}.{alias.name}"
                    # A plain module cannot contain a submodule, even if a
                    # same-named directory also appears in the inventory.
                    base_path = modules.get(base)
                    can_contain_child = (
                        base_path is None or PurePosixPath(base_path).name == "__init__.py"
                    )
                    targets.append(child if can_contain_child and child in modules else base)
            for target in targets:
                if (
                    target in modules
                    and target != name
                    or target == name
                    and isinstance(node, ast.Import)
                ):
                    edges.add((name, target))
    return ImportAnalysis(
        circular_status="Checked" if modules else "Not checked",
        modules=dict(sorted(modules.items())),
        edges=sorted(edges),
        cycles=cyclic_groups(modules, edges),
    )


def cyclic_groups(nodes: dict[str, str], edges: set[tuple[str, str]]) -> list[list[str]]:
    """Find strongly connected components with iterative Kosaraju traversal."""
    forward: dict[str, list[str]] = defaultdict(list)
    reverse: dict[str, list[str]] = defaultdict(list)
    for source, target in sorted(edges):
        forward[source].append(target)
        reverse[target].append(source)
    seen: set[str] = set()
    order: list[str] = []
    for node in sorted(nodes):
        if node in seen:
            continue
        stack = [(node, False)]
        while stack:
            current, finished = stack.pop()
            if finished:
                order.append(current)
            elif current not in seen:
                seen.add(current)
                stack.append((current, True))
                stack.extend((n, False) for n in reversed(forward[current]) if n not in seen)
    seen.clear()
    groups = []
    for node in reversed(order):
        if node in seen:
            continue
        group = []
        stack = [node]
        seen.add(node)
        while stack:
            current = stack.pop()
            group.append(current)
            for neighbor in reverse[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
        if len(group) > 1 or (node, node) in edges:
            groups.append(sorted(group))
    return sorted(groups)
