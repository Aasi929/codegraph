import ast
from pathlib import Path
from typing import Any
import networkx as nx
from app.services.github import clone_github_repository, is_github_reference

SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", "dist", "build", ".mypy_cache", ".pytest_cache"}
_LAST_GRAPH: nx.DiGraph | None = None
_LAST_RESULT: dict[str, Any] | None = None

def _safe_repo_path(user_path: str, scan_root: Path) -> Path:
    root = scan_root.resolve()
    candidate = Path(user_path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Repository path must be inside CODEGRAPH_SCAN_ROOT.")
    if not candidate.is_dir():
        raise ValueError("Repository path does not exist or is not a directory.")
    return candidate

def _module_name(relative: Path) -> str:
    parts = list(relative.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)

def analyze_repository(
    user_path: str,
    scan_root: Path,
    max_files: int,
    max_file_bytes: int,
    clone_root: Path | None = None,
    clone_timeout: int = 90,
):
    global _LAST_GRAPH, _LAST_RESULT
    source = {"type": "local", "url": None, "ref": None}
    label = None
    if is_github_reference(user_path):
        if clone_root is None:
            raise ValueError("GitHub URLs are not enabled on this server.")
        spec, repo = clone_github_repository(user_path, clone_root, clone_timeout)
        source = {"type": "github", "url": spec.clone_url.removesuffix(".git"), "ref": spec.ref or "default"}
        label = spec.display
    else:
        repo = _safe_repo_path(user_path, scan_root)
    files = []
    for current, dirs, names in __import__("os").walk(repo, followlinks=False):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in names:
            if name.endswith(".py"):
                path = Path(current) / name
                if path.is_symlink():
                    continue
                files.append(path)
                if len(files) > max_files:
                    raise ValueError(f"Repository exceeds configured limit of {max_files} Python files.")

    modules: dict[str, dict] = {}
    imports: list[tuple[str, str]] = []
    functions: list[dict] = []
    classes: list[dict] = []
    calls: list[dict] = []
    errors: list[dict] = []

    for path in sorted(files):
        rel = path.relative_to(repo)
        module = _module_name(rel) or "__root__"
        try:
            if path.stat().st_size > max_file_bytes:
                errors.append({"file": rel.as_posix(), "error": "File exceeds configured size limit"})
                continue
            file_source = path.read_text(encoding="utf-8")
            tree = ast.parse(file_source, filename=rel.as_posix())
        except (UnicodeDecodeError, SyntaxError, OSError) as exc:
            errors.append({"file": rel.as_posix(), "error": str(exc)})
            continue

        modules[module] = {"id": module, "path": rel.as_posix(), "loc": len(file_source.splitlines())}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append({"module": module, "name": node.name, "line": node.lineno, "id": f"{module}:{node.name}:{node.lineno}"})
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        name = _call_name(child.func)
                        if name:
                            calls.append({"module": module, "function": node.name, "call": name, "line": child.lineno})
            elif isinstance(node, ast.ClassDef):
                classes.append({"module": module, "name": node.name, "line": node.lineno})
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append((module, alias.name))
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append((module, node.module))

    known = set(modules)
    graph = nx.DiGraph()
    for module, info in modules.items():
        graph.add_node(module, **info)
    for source, target in imports:
        resolved = _resolve_import(source, target, known)
        if resolved and source != resolved:
            graph.add_edge(source, resolved, type="import")

    nodes = []
    for module, data in graph.nodes(data=True):
        nodes.append({**data, "type": "module", "fan_in": graph.in_degree(module), "fan_out": graph.out_degree(module)})
    edges = [{"source": u, "target": v, "type": data.get("type", "import")} for u, v, data in graph.edges(data=True)]
    cycles = [sorted(list(component)) for component in nx.strongly_connected_components(graph) if len(component) > 1]
    metrics = {
        "files": len(modules),
        "functions": len(functions),
        "classes": len(classes),
        "dependencies": len(edges),
        "cycles": len(cycles),
        "lines_of_code": sum(n.get("loc", 0) for n in nodes),
    }
    _LAST_GRAPH = graph
    _LAST_RESULT = {
        "repository": label or str(repo),
        "source": source,
        "metrics": metrics,
        "nodes": nodes,
        "edges": edges,
        "functions": functions,
        "classes": classes,
        "calls": calls,
        "cycles": cycles,
        "errors": errors,
    }
    return _LAST_RESULT

def _call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return None

def _resolve_import(source: str, target: str, known: set[str]):
    candidates = [target]
    candidates.extend(target[:i] for i in range(len(target.split(".")) - 1, 0, -1))
    source_parts = source.split(".")
    for i in range(len(source_parts), 0, -1):
        candidates.append(".".join(source_parts[:i] + target.split(".")))
    for candidate in candidates:
        if candidate in known:
            return candidate
    return None

def get_impact(node_id: str):
    if _LAST_GRAPH is None:
        raise KeyError(node_id)
    if node_id not in _LAST_GRAPH:
        raise KeyError(node_id)
    impacted = sorted(nx.descendants(_LAST_GRAPH.reverse(copy=False), node_id))
    direct = sorted(_LAST_GRAPH.predecessors(node_id))
    return {
        "node": node_id,
        "direct_dependents": direct,
        "transitive_dependents": impacted,
        "structural_exposure_count": len(impacted),
        "interpretation": "Structural dependency exposure only; not a probability of failure.",
    }
