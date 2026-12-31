from __future__ import annotations

import json
from pathlib import Path

SETTINGS_FILE = "settings.json"

_RENAMED = {"Amex": "American Express"}


def load() -> dict:
    try:
        data = json.loads(Path(SETTINGS_FILE).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(**values) -> None:
    data = load()
    data.update(values)
    Path(SETTINGS_FILE).write_text(json.dumps(data, indent=2) + "\n")


def saved_accounts(supported: list[str]) -> list[str] | None:
    chosen = load().get("accounts")
    if not isinstance(chosen, list):
        return None
    chosen = {_RENAMED.get(name, name) for name in chosen}
    return [name for name in supported if name in chosen]


def save_accounts(names: list[str]) -> None:
    save(accounts=list(names))
