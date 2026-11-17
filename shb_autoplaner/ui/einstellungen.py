"""Kleine Einstellungen je Benutzer: zuletzt gewähltes BTA-Excel je Projekt, Element-Filter, Toleranz."""

from __future__ import annotations

import json
import os
from pathlib import Path


def pfad() -> Path:
    basis = os.environ.get("APPDATA") or str(Path.home())
    return Path(basis) / "schaerholzbau" / "autoplaner.json"


def laden(datei: Path | None = None) -> dict:
    try:
        daten = json.loads((datei or pfad()).read_text(encoding="utf-8"))
        return daten if isinstance(daten, dict) else {}
    except (OSError, ValueError):
        return {}


def speichern(daten: dict, datei: Path | None = None) -> None:
    ziel = datei or pfad()
    try:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(json.dumps(daten, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError:
        pass  # ohne gespeicherte Einstellungen geht es auch
