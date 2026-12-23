"""User-level repository registry (repos.json): the CLI-owned list shown by the app."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from . import model, store

APP_DIR_NAME = "dev.ontopunk.desktop"
REGISTRY_FILE = "repos.json"
CONFIG_DIR_ENV = "ONTOPUNK_CONFIG_DIR"
REGISTRY_FORMAT = 1
CORRUPT_WARNING = "corrupt repos.json: treated as empty"
REPO_STATES = ("ready", "missing", "uninitialized")


def config_dir(env=None):
    """Return the app config directory; ONTOPUNK_CONFIG_DIR overrides the OS path."""
    env_map = os.environ if env is None else env
    override = env_map.get(CONFIG_DIR_ENV)
    if override:
        return Path(override)
    if os.name == "nt":
        appdata = env_map.get("APPDATA")
        if appdata:
            base = appdata
        else:
            profile = env_map.get("USERPROFILE") or str(Path.home())
            base = os.path.join(profile, "AppData", "Roaming")
        return Path(base) / APP_DIR_NAME
    if sys.platform == "darwin":
        home = env_map.get("HOME") or str(Path.home())
        return Path(home) / "Library" / "Application Support" / APP_DIR_NAME
    xdg = env_map.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_DIR_NAME
    home = env_map.get("HOME") or str(Path.home())
    return Path(home) / ".config" / APP_DIR_NAME


def registry_path(env=None):
    """Return the full repos.json path for the resolved config directory."""
    return config_dir(env) / REGISTRY_FILE


def normalize_path(raw):
    """Absolute real path used as the registry key."""
    return os.path.realpath(os.path.abspath(raw))


def repo_state(path):
    """Compute ready / missing / uninitialized from the filesystem on read."""
    if not os.path.isdir(path):
        return "missing"
    if not os.path.isdir(os.path.join(path, "memory")):
        return "uninitialized"
    return "ready"


def list_repos(env=None):
    """Tolerant read: return (entries, warning) with computed states."""
    paths, warning = _load_tolerant(env)
    entries = []
    for path in paths:
        entries.append(
            {
                "path": path,
                "name": os.path.basename(path) or path,
                "state": repo_state(path),
            }
        )
    return entries, warning


def register(path, env=None):
    """Add a normalized path to repos.json; return {path, changed}."""
    normalized = normalize_path(path)
    key = os.path.normcase(normalized)
    paths = _load_strict(env)
    for existing in paths:
        if os.path.normcase(existing) == key:
            return {"path": existing, "changed": False}
    _write(paths + [normalized], env)
    return {"path": normalized, "changed": True}


def unregister(path, env=None):
    """Remove a normalized path from repos.json; return {path, changed}."""
    normalized = normalize_path(path)
    key = os.path.normcase(normalized)
    paths = _load_strict(env)
    removed = [item for item in paths if os.path.normcase(item) == key]
    if not removed:
        return {"path": normalized, "changed": False}
    _write([item for item in paths if os.path.normcase(item) != key], env)
    return {"path": removed[0], "changed": True}


def _has_control(text):
    return any(ord(char) < 32 or ord(char) == 127 for char in text)


def _load_tolerant(env):
    target = registry_path(env)
    try:
        data = target.read_bytes()
    except FileNotFoundError:
        return [], None
    except OSError as exc:
        return [], "cannot read repos.json: %s" % (exc.strerror or "I/O error")
    paths, error = _parse_registry(data)
    if error is not None:
        return [], CORRUPT_WARNING
    return paths, None


def _load_strict(env):
    target = registry_path(env)
    try:
        data = target.read_bytes()
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read repos.json: %s" % (exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    paths, error = _parse_registry(data)
    if error is not None:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE, error, model.EXIT_CANNOT_JUDGE
        )
    return paths


def _parse_registry(data):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [], "invalid repos.json: not UTF-8"
    try:
        document = json.loads(text)
    except ValueError:
        return [], "invalid repos.json: invalid JSON"
    if not isinstance(document, dict):
        return [], "invalid repos.json: not a JSON object"
    fmt = document.get("format")
    if not isinstance(fmt, int) or isinstance(fmt, bool) or fmt != REGISTRY_FORMAT:
        return [], "invalid repos.json: format is not 1"
    entries = document.get("repos")
    if not isinstance(entries, list):
        return [], "invalid repos.json: repos is not a list"
    paths = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            return [], "invalid repos.json: entry is not an object"
        raw = entry.get("path")
        if not isinstance(raw, str) or raw == "" or _has_control(raw):
            return [], "invalid repos.json: entry has no valid path"
        if not os.path.isabs(raw):
            return [], "invalid repos.json: path is not absolute"
        key = os.path.normcase(raw)
        if key in seen:
            continue
        seen.add(key)
        paths.append(raw)
    paths.sort(key=os.path.normcase)
    return paths, None


def _write(paths, env):
    ordered = sorted(paths, key=os.path.normcase)
    document = {
        "format": REGISTRY_FORMAT,
        "repos": [{"path": path} for path in ordered],
    }
    data = (json.dumps(document, ensure_ascii=True, indent=2) + "\n").encode("utf-8")
    store.write_atomic(registry_path(env), data, REGISTRY_FILE)
