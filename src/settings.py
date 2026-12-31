"""The user's remembered choices, kept in ``settings.json`` next to the app.

Both front ends read it; only the browser app writes it. Each setting is one key,
and saving one keeps the others, so the colour theme and the chosen banks can't
erase each other. The file is gitignored: it describes one person's setup.
"""

from __future__ import annotations

import json
from pathlib import Path

SETTINGS_FILE = "settings.json"

# Old names a saved choice may still use, mapped to the current ones.
_RENAMED = {"Amex": "American Express"}


def load() -> dict:
    """Every saved setting, or an empty dict if the file is missing or unreadable."""
    try:
        data = json.loads(Path(SETTINGS_FILE).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(**values) -> None:
    """Save the given settings, keeping every other one as it was."""
    data = load()
    data.update(values)
    Path(SETTINGS_FILE).write_text(json.dumps(data, indent=2) + "\n")


def saved_accounts(supported: list[str]) -> list[str] | None:
    """The banks and cards the user said they use, in ``supported`` order.

    None means they haven't chosen yet (the browser app then asks). Names that
    are no longer supported are dropped rather than trusted.
    """
    chosen = load().get("accounts")
    if not isinstance(chosen, list):
        return None
    chosen = {_RENAMED.get(name, name) for name in chosen}
    return [name for name in supported if name in chosen]


def save_accounts(names: list[str]) -> None:
    save(accounts=list(names))
