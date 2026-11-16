"""Funktion einer Schicht (tragend, Dämmung, ...) aus dem Materialtext ableiten."""

from __future__ import annotations

import re

# Reihenfolge zählt: der erste Treffer bestimmt die Funktion. Stichworte sind reguläre
# Ausdrücke (klein geschrieben); "(?<!g)estrich" verhindert einen Treffer in "gestrichen".
_FUNKTION_STICHWORTE: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("luftdicht", ("luftdicht", "dampfbremse", "dampfsperre")),
    ("abdichtung", ("abdichtung", "fassadenbahn", "trennlage", "drain", "unterdachbahn")),
    ("installation", ("metallständer", "installationsebene")),
    ("daemmung", ("dämmung", "mineralwolle", "mineralfaser", "zellulose", "holzfaser")),
    ("lattung", ("lattenrost", "lattung")),
    ("tragend", ("konstruktionsholz", "brettschichtholz", "vollholz", "brettsperrholz", "clt", "statisch")),
    ("hohlraum", ("hohlraum",)),
    ("schuettung", ("schüttung", "splitt", "unterlagsboden", r"(?<!g)estrich")),
    ("beplankung", ("osb", "gipsfaser", "spundschalung", "dreischichtplatte", "sperrholz", "weichfaser", "mdf")),
    ("bekleidung", ("schalung", "gipskarton", "täfer", "linoleum", "parkett", "plattenbelag", "begrünung")),
)


def funktion_fuer(material: str) -> str:
    text = material.lower()
    for funktion, stichworte in _FUNKTION_STICHWORTE:
        if any(re.search(w, text) for w in stichworte):
            return funktion
    return "sonstige"
