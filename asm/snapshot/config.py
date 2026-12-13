"""Strict, data-only application selection. Never import target configuration."""

from __future__ import annotations

import json
from pathlib import Path
import re

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}\Z")
SYMBOL = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*\Z")


def read_data(path: str | Path) -> dict:
    path = Path(path)
    if path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("configuration exceeds 4 MiB")
    try:
        with path.open("rb") as stream:
            value = json.load(stream) if path.suffix == ".json" else tomllib.load(stream)
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"invalid configuration in {path.name}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("configuration must be an object")
    return value


def _keys(value: dict, allowed: set, where: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be an object")
    unexpected = set(value) - allowed
    if unexpected:
        raise ValueError(f"unknown {where} fields: {', '.join(sorted(unexpected))}")


def _id(value, where):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError(f"{where} must be a stable identifier using letters, digits, _, . or -")


def _symbol(value, where):
    if not isinstance(value, str) or value.count(":") != 1:
        raise ValueError(f"{where} must be relative/path.py:symbol")
    path, symbol = value.split(":")
    if Path(path).is_absolute() or ".." in Path(path).parts or "\\" in path or not path.endswith(".py") or not SYMBOL.fullmatch(symbol):
        raise ValueError(f"{where} must select a Python symbol inside the project root")


def validate_config(config: dict) -> dict:
    _keys(config, {"schema_version", "application", "targets", "host"}, "config")
    if config.get("schema_version", "1") != "1":
        raise ValueError("unsupported configuration schema_version")
    app = config.get("application", {})
    _keys(app, {"id", "profile", "entrypoints"}, "application")
    _id(app.get("id"), "application.id")
    _id(app.get("profile", "default"), "application.profile")
    entries = app.get("entrypoints")
    if not isinstance(entries, dict) or not entries or len(entries) > 64:
        raise ValueError("application.entrypoints must map 1-64 component IDs to Python symbols")
    for key, value in entries.items():
        _id(key, "entrypoint ID")
        _symbol(value, "entrypoint")
    targets = config.get("targets", {})
    if not isinstance(targets, dict) or len(targets) > 64:
        raise ValueError("targets must contain at most 64 named state targets")
    for key, value in targets.items():
        _id(key, "target ID")
        _keys(value, {"symbol", "kind"}, "target")
        _symbol(value.get("symbol"), "target.symbol")
        if value.get("kind", "application_record") != "application_record":
            raise ValueError("only explicitly named application_record targets are supported")
    normalized = {
        "schema_version": "1",
        "application": {"id": app["id"], "profile": app.get("profile", "default"), "entrypoints": dict(entries)},
        "targets": {key: {"symbol": value["symbol"], "kind": "application_record"} for key, value in targets.items()},
    }
    if "host" in config:
        _keys(config["host"], {"id"}, "host")
        _id(config["host"].get("id"), "host.id")
        normalized["host"] = dict(config["host"])
    return normalized


def load_config(path: str | Path) -> dict:
    return validate_config(read_data(path))
