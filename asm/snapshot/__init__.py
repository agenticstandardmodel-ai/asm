"""Configured LangChain-family application snapshots and revision comparison.

Static analysis reads files only. Optional inventories/test observations are
data attestations supplied by the caller and have a separate evidence boundary.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .compare import compare_snapshots, evaluate_policy, load_policy, render_comparison
from .config import load_config, validate_config
from .model import ADAPTER_VERSION, SCHEMA_VERSION, digest, finalize, validate_snapshot, project_identity, project_graph

_SKIP_DIRS = {".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache", ".mypy_cache", "node_modules", "build", "dist", ".tox"}
_DEPENDENCIES = ("uv.lock", "poetry.lock", "Pipfile.lock", "requirements.txt", "pyproject.toml")


def _tree_digest(root: Path) -> str:
    files = []
    total = 0
    for directory, names, filenames in os.walk(root, followlinks=False):
        names[:] = sorted(n for n in names if n not in _SKIP_DIRS and not Path(directory, n).is_symlink())
        for name in sorted(filenames):
            if not name.endswith(".py"):
                continue
            path = Path(directory, name)
            if not path.resolve().is_relative_to(root):
                raise ValueError("Python source symlink points outside the project root")
            total += path.stat().st_size
            if len(files) >= 4096 or total > 64 * 1024 * 1024:
                raise ValueError("Python source tree exceeds snapshot bounds (4096 files / 64 MiB)")
            files.append({"path": path.relative_to(root).as_posix(), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return digest(files)


def snapshot(root: str | Path, config: dict | str | Path, *, revision: str | None = None,
             evidence: list[str | Path] | None = None) -> dict:
    from .source import build_source_graph

    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("project root must be a directory")
    normalized = validate_config(config) if isinstance(config, dict) else load_config(config)
    before = _tree_digest(root)
    result = build_source_graph(root, normalized)
    after = _tree_digest(root)
    if before != after:
        raise ValueError("source tree changed during analysis; retry on a stable checkout")
    dependencies = []
    for name in _DEPENDENCIES:
        path = root / name
        if path.is_file():
            if not path.resolve().is_relative_to(root) or path.stat().st_size > 16 * 1024 * 1024:
                raise ValueError("dependency manifest is outside the root or exceeds 16 MiB")
            dependencies.append({"path": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    app = normalized["application"]
    output = {
        "schema_version": SCHEMA_VERSION,
        "scope": {"app": app["id"], "revision": revision or f"sha256:{after}",
                  "profile": app["profile"], "adapter_version": ADAPTER_VERSION,
                  "source_digest": after, "config_digest": digest(normalized),
                  "dependency_digest": digest(dependencies) if dependencies else None,
                  "entrypoints": sorted(app["entrypoints"]),
                  "frameworks": sorted(result.get("frameworks", []))},
        "nodes": result["nodes"], "edges": result["edges"], "facts": result["facts"],
        "evidence": result["evidence"], "coverage": result["coverage"],
        "provenance": {"files": sorted(result.get("files", [])), "dependencies": dependencies,
                       "source_digest_scope": "Python source tree, excluding environment and build directories",
                       "dependency_versions": "unknown; manifests are hashed, target packages are not imported"},
    }
    output["coverage"].append({"subject": app["id"], "area": "dependencies", "status": "unknown",
                               "reason": "RESOLVED_FRAMEWORK_VERSIONS_NOT_OBSERVED", "evidence_ids": []})
    if evidence:
        from .evidence import import_evidence
        output = import_evidence(output, [Path(p) for p in evidence])
    return finalize(output)


def read_snapshot(path: str | Path) -> dict:
    path = Path(path)
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("snapshot exceeds 32 MiB")
    try:
        result = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"invalid snapshot JSON in {path.name}") from exc
    return validate_snapshot(result)


__all__ = ["snapshot", "read_snapshot", "compare_snapshots", "evaluate_policy", "load_policy", "render_comparison", "validate_snapshot", "project_identity", "project_graph"]
