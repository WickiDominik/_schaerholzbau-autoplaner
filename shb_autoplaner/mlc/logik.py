"""MLC-Schichten aus einem Bauteilaufbau (BTA) bilden, ohne Cadwork.

Cadwork kennt im Mehrschichtaufbau (Multi Layer Cover, MLC) je Schicht einen
Typ, einen Namen, ein Material und eine Dicke. Im BTA-Excel liegen mehrere
Zeilen in derselben Ebene (z.B. Konstruktionsholz und Dämmung dazwischen);
daraus wird eine MLC-Schicht:

- Dicke: Summe der wirksamen Dicken der Ebene, sonst die grösste Dicke
- Typ: Tragwerk (structure), wenn die Ebene Holz trägt; Lattung (lathing);
  Hohlraum (air); äusserste Bekleidung von Aussenwand und Dach (covering);
  sonst Platte (panel)
- Material: CAD-Material des Tragwerks bzw. der Hauptschicht
- Name: Materialtexte der Ebene

Reihenfolge wie im BTA: Aussenwand und Dach von aussen nach innen, Decke von
oben nach unten.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from shb_autoplaner.bta.model import Bauteilaufbau, Schicht

# Werte von cadwork.multi_layer_type
STRUCTURE, PANEL, LATHING, AIR, COVERING = "structure", "panel", "lathing", "air", "covering"
TYP_TEXT = {STRUCTURE: "Tragwerk", PANEL: "Platte", LATHING: "Lattung", AIR: "Luft", COVERING: "Bekleidung"}

# Hüllenart (Cadwork-Elementtyp) -> Wortteil von cadwork.multi_layer_cover_type
ART_TEIL = {"wand": "Wall", "decke": "Floor", "dach": "Roof"}
MASSIV = re.compile(r"brettsperrholz|\bclt\b|massivholz|brettstapel|beton", re.IGNORECASE)


@dataclass(frozen=True)
class MlcSchicht:
    typ: str
    name: str
    material: str
    dicke_mm: float


def _ebenen(aufbau: Bauteilaufbau) -> list[list[Schicht]]:
    gruppen: dict[int, list[Schicht]] = {}
    for s in aufbau.schichten:
        gruppen.setdefault(s.ebene, []).append(s)
    return list(gruppen.values())


def _dicke(ebene: list[Schicht]) -> float:
    if all(s.dicke_eff_mm is not None for s in ebene):
        return round(sum(s.dicke_eff_mm for s in ebene), 2)
    return max((s.dicke_mm or 0.0) for s in ebene)


def _typ(ebene: list[Schicht], erste: bool, aufbau: Bauteilaufbau) -> str:
    funktionen = {s.funktion for s in ebene}
    if "tragend" in funktionen:
        return STRUCTURE
    if "lattung" in funktionen:
        return LATHING
    if funktionen == {"hohlraum"}:
        return AIR
    if erste and "bekleidung" in funktionen and aufbau.kategorie in ("aussenwand", "dach"):
        return COVERING
    return PANEL


def _material(ebene: list[Schicht], typ: str) -> str:
    if typ == STRUCTURE:
        tragend = [s for s in ebene if s.funktion == "tragend"]
        kandidaten = tragend + ebene
    else:
        kandidaten = [s for s in ebene if s.hauptschicht] + ebene
    for s in kandidaten:
        if s.cad_material.strip():
            return s.cad_material.strip()
    return kandidaten[0].material.strip() if kandidaten else ""


def mlc_schichten(aufbau: Bauteilaufbau) -> list[MlcSchicht]:
    schichten = []
    for i, ebene in enumerate(_ebenen(aufbau)):
        dicke = _dicke(ebene)
        if dicke <= 0:
            continue
        typ = _typ(ebene, i == 0, aufbau)
        name = " / ".join(dict.fromkeys(s.material.strip() for s in ebene if s.material.strip()))
        schichten.append(MlcSchicht(typ, name[:60], _material(ebene, typ), dicke))
    return schichten


def ist_massiv(aufbau: Bauteilaufbau) -> bool:
    """Massivbau, wenn kein Holz-Tragwerk in einer Ebene liegt oder das Tragwerk massiv ist (BSP, CLT …)."""
    tragend = [s for s in aufbau.schichten if s.funktion == "tragend"]
    return not tragend or any(MASSIV.search(s.material) for s in tragend)


def cover_typ(aufbau: Bauteilaufbau, art: str) -> str | None:
    """Name in cadwork.multi_layer_cover_type, z.B. "framedWall"; None, wenn die Hülle keine Wand/Decke/Dach ist."""
    teil = ART_TEIL.get(art)
    if teil is None:
        return None
    return ("solid" if ist_massiv(aufbau) else "framed") + teil


def mlc_name(aufbau: Bauteilaufbau) -> str:
    return aufbau.code
