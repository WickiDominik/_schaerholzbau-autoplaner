"""BTA-Excel im Projektordner finden, damit der Werkplaner nicht suchen muss."""

from __future__ import annotations

import os
import re
from collections import deque
from pathlib import Path

MUSTER = re.compile(r"bta|bauteil", re.IGNORECASE)
ENDUNGEN = (".xlsm", ".xlsx")


def startordner(modellpfad: str) -> list[Path]:
    """Ordner der .3d-Datei und der Projektordner darüber (z.B. ...\\26.0095 Projekt\\Plan → ...\\26.0095 Projekt)."""
    if not modellpfad:
        return []
    ordner = Path(modellpfad).parent
    return [ordner, ordner.parent] if ordner.parent != ordner else [ordner]


def finde_bta_excel(ordner: list[Path], max_tiefe: int = 3, max_ordner: int = 1500) -> list[Path]:
    """Excel-Dateien mit "BTA" oder "Bauteil" im Namen, neueste zuerst.

    Sucht höchstens ``max_tiefe`` Ebenen tief und in höchstens ``max_ordner`` Ordnern,
    damit es auf Netzlaufwerken schnell bleibt. Offene Excel-Kopien (~$…) zählen nicht.
    """
    gefunden: dict[str, Path] = {}
    gesehen: set[str] = set()
    warteschlange = deque((Path(o), 0) for o in ordner)
    while warteschlange and len(gesehen) < max_ordner:
        aktuell, tiefe = warteschlange.popleft()
        schluessel = os.path.normcase(str(aktuell))
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        try:
            eintraege = list(os.scandir(aktuell))
        except OSError:
            continue
        for e in eintraege:
            try:
                if e.is_dir(follow_symlinks=False):
                    if tiefe < max_tiefe and not e.name.startswith("."):
                        warteschlange.append((Path(e.path), tiefe + 1))
                elif (e.name.lower().endswith(ENDUNGEN) and MUSTER.search(e.name)
                      and not e.name.startswith("~$")):
                    gefunden[os.path.normcase(e.path)] = Path(e.path)
            except OSError:
                continue

    def alter(p: Path) -> float:
        try:
            return -p.stat().st_mtime
        except OSError:
            return 0.0

    return sorted(gefunden.values(), key=lambda p: (alter(p), str(p)))
