"""Persistent user preferences stored in a small JSON file beside the code (or beside GameHub.exe).

A missing, broken, or read-only settings file never raises an error.
Tests can point settings.PATH at a temporary file to stay isolated.
"""

import json
import os
import sys
import theme


def _default_path():
    """Return the settings file beside GameHub.exe when packaged, else beside the source files.

    A packaged program unpacks its code into a temporary folder that is deleted on exit.
    """
    program = sys.executable if getattr(sys, "frozen", False) else __file__
    return os.path.join(os.path.dirname(os.path.abspath(program)), "settings.json")


# Default file location; tests may override this.
PATH = _default_path()

MAX_RECENT = 3

DEFAULTS = {
    "theme": "midnight",
    "reduced_motion": False,
    "muted": False,
    "recent": [],
}

_data = {
    "theme": DEFAULTS["theme"],
    "reduced_motion": DEFAULTS["reduced_motion"],
    "muted": DEFAULTS["muted"],
    "recent": [],
}
_loaded_path = None


def _default_copy():
    """Return a fresh dictionary filled with default preference values."""
    return {
        "theme": DEFAULTS["theme"],
        "reduced_motion": DEFAULTS["reduced_motion"],
        "muted": DEFAULTS["muted"],
        "recent": [],
    }


def _clean_recent(items):
    """Return at most MAX_RECENT unique non-empty module names, newest first."""
    if not isinstance(items, list):
        return []
    cleaned = []
    for item in items:
        if isinstance(item, str) and item and item not in cleaned:
            cleaned.append(item)
            if len(cleaned) >= MAX_RECENT:
                break
    return cleaned


def _validate_data(raw):
    """Merge valid keys from a parsed JSON object onto safe defaults."""
    result = _default_copy()
    if not isinstance(raw, dict):
        return result

    raw_theme = raw.get("theme")
    if isinstance(raw_theme, str) and raw_theme in theme.PALETTES:
        result["theme"] = raw_theme

    if isinstance(raw.get("reduced_motion"), bool):
        result["reduced_motion"] = raw["reduced_motion"]

    if isinstance(raw.get("muted"), bool):
        result["muted"] = raw["muted"]

    result["recent"] = _clean_recent(raw.get("recent"))
    return result


def _current_path():
    """Return PATH normalized to a filesystem string, or None if unset."""
    if PATH is None:
        return None
    try:
        return os.fspath(PATH)
    except TypeError:
        return None


def _ensure_loaded():
    """Reload settings automatically whenever PATH has changed."""
    if _loaded_path != _current_path():
        load()


def load():
    """Read preferences from PATH, falling back to defaults on any error."""
    global _data, _loaded_path
    path = _current_path()
    _loaded_path = path

    if not path:
        _data = _default_copy()
        return dict(_data, recent=list(_data["recent"]))

    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
        _data = _validate_data(raw)
    except (OSError, ValueError, TypeError):
        _data = _default_copy()

    return dict(_data, recent=list(_data["recent"]))


def save():
    """Write current preferences to PATH; ignore errors on read-only paths."""
    path = _current_path()
    if not path:
        return False
    try:
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(_data, handle, indent=2)
        return True
    except (OSError, ValueError, TypeError):
        return False


def get(name):
    """Return the current value of preference name."""
    _ensure_loaded()
    value = _data.get(name, DEFAULTS.get(name))
    if isinstance(value, list):
        return list(value)
    return value


def set(name, value):
    """Update a single preference and save to disk."""
    _ensure_loaded()
    if name == "theme":
        if isinstance(value, str) and value in theme.PALETTES:
            _data["theme"] = value
    elif name in ("reduced_motion", "muted"):
        _data[name] = bool(value)
    elif name == "recent":
        _data["recent"] = _clean_recent(value)
    else:
        _data[name] = value
    save()


def add_recent(module):
    """Record module as the most recently played game (max 3 entries)."""
    _ensure_loaded()
    if not isinstance(module, str) or not module:
        return list(_data["recent"])
    updated = [m for m in _data["recent"] if m != module]
    updated.insert(0, module)
    _data["recent"] = updated[:MAX_RECENT]
    save()
    return list(_data["recent"])
