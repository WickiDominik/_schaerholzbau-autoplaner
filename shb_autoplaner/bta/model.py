"""Datenmodell der Bauteilaufbauten (BTA), Format bta.json.

Schichten stehen in der Reihenfolge des Katalogs: bei Aussenwand und Dach von
aussen nach innen, bei Decken von oben nach unten, bei Innenwänden von Seite A
nach Seite B. Schichten, die in derselben Ebene liegen (z.B. Konstruktionsholz
und Dämmung dazwischen), haben dieselbe Ebenen-Nummer; die Gesamtdicke ist die
Summe der Ebenen. Kommt der Aufbau aus dem BTA-Excel, trägt jede Schicht ihre
wirksame Dicke ("Dicke eff."), und die Gesamtdicke ist deren Summe.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

SCHEMA_VERSION = "1.0"

KATEGORIEN = ("aussenwand", "innenwand", "decke", "dach", "boden", "unbekannt")

REIHENFOLGE = {
    "aussenwand": "aussen_nach_innen",
    "dach": "aussen_nach_innen",
    "decke": "oben_nach_unten",
    "boden": "oben_nach_unten",
    "innenwand": "seite_a_nach_b",
    "unbekannt": "wie_katalog",
}

FUNKTIONEN = (
    "tragend",
    "daemmung",
    "luftdicht",
    "abdichtung",
    "lattung",
    "installation",
    "beplankung",
    "bekleidung",
    "schuettung",
    "hohlraum",
    "sonstige",
)

# Kürzel im Code (AW 1.1) -> Kategorie
KUERZEL = {"AW": "aussenwand", "IW": "innenwand", "DE": "decke", "DA": "dach", "BO": "boden"}


@dataclass
class Schicht:
    pos: int
    ebene: int
    material: str
    dicke_mm: float | None
    funktion: str = "sonstige"
    bemerkung: str = ""
    # Nur aus dem BTA-Excel: wirksame Dicke, CAD-Material, Hauptschicht ("Schicht?")
    dicke_eff_mm: float | None = None
    cad_material: str = ""
    hauptschicht: bool = True


@dataclass
class Bauteilaufbau:
    bta_nr: str
    code: str
    bezeichnung: str
    kategorie: str
    gesamtdicke_mm: float | None
    schichten: list[Schicht] = field(default_factory=list)
    reihenfolge: str = ""
    warnungen: list[str] = field(default_factory=list)
    # Neigung in Grad wie im BTA-Excel: Wand 90, Decke 0, Dach nach Dachneigung
    neigung_grad: float | None = None

    def __post_init__(self) -> None:
        if not self.reihenfolge:
            self.reihenfolge = REIHENFOLGE.get(self.kategorie, "wie_katalog")

    @property
    def schluessel(self) -> str:
        """Eindeutiger Name für Zuordnung und Detailtyp: Code, sonst BTA-Nummer."""
        return self.code or self.bta_nr

    def summe_ebenen_mm(self) -> float:
        if self.schichten and all(s.dicke_eff_mm is not None for s in self.schichten):
            return sum(s.dicke_eff_mm for s in self.schichten)
        dicken: dict[int, float] = {}
        for s in self.schichten:
            if s.dicke_mm is not None:
                dicken[s.ebene] = max(dicken.get(s.ebene, 0.0), s.dicke_mm)
        return sum(dicken.values())


@dataclass
class BtaKatalog:
    aufbauten: list[Bauteilaufbau] = field(default_factory=list)
    quelle: dict = field(default_factory=dict)
    schema_version: str = SCHEMA_VERSION

    def finde(self, schluessel: str) -> Bauteilaufbau | None:
        for a in self.aufbauten:
            if schluessel in (a.code, a.bta_nr):
                return a
        return None

    # --- Ein-/Ausgabe -------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "quelle": self.quelle,
            "aufbauten": [asdict(a) for a in self.aufbauten],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BtaKatalog":
        aufbauten = []
        for a in data.get("aufbauten", []):
            schichten = [Schicht(**s) for s in a.get("schichten", [])]
            werte = {k: v for k, v in a.items() if k != "schichten"}
            aufbauten.append(Bauteilaufbau(schichten=schichten, **werte))
        return cls(
            aufbauten=aufbauten,
            quelle=data.get("quelle", {}),
            schema_version=data.get("schema_version", SCHEMA_VERSION),
        )

    def speichern(self, pfad: str | Path) -> None:
        Path(pfad).write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    @classmethod
    def laden(cls, pfad: str | Path) -> "BtaKatalog":
        return cls.from_dict(json.loads(Path(pfad).read_text(encoding="utf-8")))


def pruefe(katalog: BtaKatalog, toleranz_mm: float = 0.5) -> list[str]:
    """Prüft den Katalog und liefert Fehlertexte (leer = gültig)."""

    fehler: list[str] = []
    if katalog.schema_version != SCHEMA_VERSION:
        fehler.append(f"Schema-Version {katalog.schema_version} statt {SCHEMA_VERSION}")
    gesehen: set[str] = set()
    for a in katalog.aufbauten:
        name = a.schluessel or "(ohne Namen)"
        if not a.schluessel:
            fehler.append("Aufbau ohne Code und ohne BTA-Nummer")
        elif a.schluessel in gesehen:
            fehler.append(f"{name}: doppelt im Katalog")
        gesehen.add(a.schluessel)
        if a.kategorie not in KATEGORIEN:
            fehler.append(f"{name}: unbekannte Kategorie '{a.kategorie}'")
        if not a.schichten:
            fehler.append(f"{name}: keine Schichten")
        for s in a.schichten:
            if s.funktion not in FUNKTIONEN:
                fehler.append(f"{name}, Schicht {s.pos}: unbekannte Funktion '{s.funktion}'")
            if s.dicke_mm is not None and s.dicke_mm < 0:
                fehler.append(f"{name}, Schicht {s.pos}: negative Dicke")
        if a.gesamtdicke_mm is not None and a.schichten:
            summe = a.summe_ebenen_mm()
            if abs(summe - a.gesamtdicke_mm) > toleranz_mm:
                fehler.append(f"{name}: Summe der Ebenen {summe:g} mm, Gesamtaufbau {a.gesamtdicke_mm:g} mm")
    return fehler
