"""Matcher ohne Cadwork: ordnet Hüllenelementen einen Bauteilaufbau (BTA) zu.

Vergleicht pro Element die Lage (Wand, Decke, Dach mit Neigung), die Dicke
und den Namen mit dem BTA-Katalog. Ergebnis je Element:

- sicher: genau ein passender BTA, ein eindeutiger Namenstreffer oder bereits
  im Modell zugeordnet (User-Attribut 13)
- vorgeschlagen: mehrere BTA passen; der beste steht vorne, der Werkplaner bestätigt
- offen: kein BTA passt
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from shb_autoplaner.bta.model import Bauteilaufbau, BtaKatalog
from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common.config import TOLERANZEN, Toleranzen

Vektor = tuple[float, float, float]

LAGE_KATEGORIEN = {
    "wand": ("aussenwand", "innenwand"),
    "decke": ("decke", "boden"),
    "dach": ("dach",),
}


@dataclass
class HuellElement:
    element_id: int
    dicke_mm: float
    normale: Vektor  # lokale z-Achse des Volumens (Dickenrichtung)
    schwerpunkt: Vektor
    name: str = ""
    bta_vorhanden: str = ""  # User-Attribut 13
    hinweise: tuple[str, ...] = ()  # weitere Texte für den Namensabgleich (Gruppe, Untergruppe ...)
    art: str = ""  # Cadwork-Hülle: "wand", "decke", "dach"; leer = keine Hülle (z.B. Volumen)


@dataclass
class Zuordnung:
    element_id: int
    lage: str
    neigung_grad: float
    dicke_mm: float
    bta: str = ""
    sicherheit: str = attr.OFFEN
    grund: str = ""
    kandidaten: list[str] = field(default_factory=list)
    aussenseite: str = ""  # "+zl" oder "-zl": Seite, auf der die erste Schicht liegt


def neigung_grad(normale: Vektor) -> float:
    """Neigung der Bauteilebene gegen die Horizontale, wie im BTA-Excel (Wand 90, Decke 0)."""
    x, y, z = normale
    laenge = math.sqrt(x * x + y * y + z * z) or 1.0
    return math.degrees(math.acos(min(1.0, abs(z) / laenge)))


def lage(neigung: float, tol: Toleranzen = TOLERANZEN) -> str:
    if neigung >= 90 - tol.lage_grad:
        return "wand"
    if neigung <= tol.lage_grad:
        return "decke"
    return "dach"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _namenstreffer(element: HuellElement, code: str) -> bool:
    """BTA-Name kommt als ganzes Wort im Elementnamen oder einem Hinweis vor."""
    muster = re.compile(r"(?<![\w.])" + re.escape(_norm(code)) + r"(?![\w.])")
    return any(muster.search(_norm(t)) for t in (element.name, *element.hinweise) if t)


def _passt_lage(aufbau: Bauteilaufbau, el_lage: str, el_neigung: float, tol: Toleranzen) -> bool:
    if aufbau.neigung_grad is not None and abs(aufbau.neigung_grad - el_neigung) <= tol.neigung_grad:
        return True
    if aufbau.kategorie not in LAGE_KATEGORIEN.get(el_lage, ()):
        return False
    # Dächer unterscheiden sich über die Neigung (z.B. "Dach" 21° und "Dach quer" 40°)
    return not (el_lage == "dach" and aufbau.neigung_grad is not None)


def _passt_dicke(aufbau: Bauteilaufbau, dicke: float, tol: Toleranzen) -> bool:
    return aufbau.gesamtdicke_mm is not None and abs(aufbau.gesamtdicke_mm - dicke) <= tol.dicke_mm


def _laengster_treffer(treffer: list[Bauteilaufbau]) -> list[Bauteilaufbau]:
    """Bei "IW OG" und "IW OG B" im Namen "IW OG B Achse 3" gilt der längere Name."""
    if len(treffer) < 2:
        return treffer
    laengster = max(treffer, key=lambda a: len(a.code))
    if all(_norm(a.code) in _norm(laengster.code) for a in treffer):
        return [laengster]
    return treffer


def aussenseite(element: HuellElement, aufbau: Bauteilaufbau | None, gebaeudemitte: Vektor) -> str:
    """Seite (+zl / -zl), auf der die erste Schicht des BTA liegt.

    Aussenwand: von der Gebäudemitte weg. Dach und Decke: oben. Innenwand: unbestimmt.
    """
    if aufbau is None or aufbau.kategorie in ("innenwand", "unbekannt"):
        return ""
    nx, ny, nz = element.normale
    if aufbau.kategorie == "aussenwand":
        dx, dy = (element.schwerpunkt[0] - gebaeudemitte[0], element.schwerpunkt[1] - gebaeudemitte[1])
        wert = nx * dx + ny * dy
    else:
        wert = nz
    if abs(wert) < 1e-9:
        return ""
    return "+zl" if wert > 0 else "-zl"


def gebaeudemitte(elemente: list[HuellElement]) -> Vektor:
    """Mittel der Schwerpunkte aller Hüllenelemente."""
    if not elemente:
        return (0.0, 0.0, 0.0)
    n = len(elemente)
    x, y, z = (sum(e.schwerpunkt[i] for e in elemente) / n for i in range(3))
    return (x, y, z)


def ordne_zu(elemente: list[HuellElement], katalog: BtaKatalog, tol: Toleranzen = TOLERANZEN) -> list[Zuordnung]:
    mitte = gebaeudemitte(elemente)
    return [_ordne_element(e, katalog, mitte, tol) for e in elemente]


def setze_von_hand(z: Zuordnung, element: HuellElement, aufbau: Bauteilaufbau | None, mitte: Vektor) -> None:
    """Korrektur durch den Werkplaner: gilt als sicher (oder offen, wenn kein BTA)."""
    z.bta = aufbau.code if aufbau else ""
    z.sicherheit = attr.SICHER if aufbau else attr.OFFEN
    z.grund = "von Hand gesetzt" if aufbau else "von Hand entfernt"
    z.aussenseite = aussenseite(element, aufbau, mitte)


def _ordne_element(e: HuellElement, katalog: BtaKatalog, mitte: Vektor, tol: Toleranzen) -> Zuordnung:
    neig = round(neigung_grad(e.normale), 2)
    el_lage = lage(neig, tol)
    z = Zuordnung(element_id=e.element_id, lage=el_lage, neigung_grad=neig, dicke_mm=e.dicke_mm)

    def setze(aufbau: Bauteilaufbau, sicherheit: str, grund: str, kandidaten: list[str]) -> Zuordnung:
        z.bta, z.sicherheit, z.grund, z.kandidaten = aufbau.code, sicherheit, grund, kandidaten
        z.aussenseite = aussenseite(e, aufbau, mitte)
        return z

    if e.bta_vorhanden:
        vorhanden = katalog.finde(e.bta_vorhanden.strip())
        if vorhanden is not None:
            return setze(vorhanden, attr.SICHER, "bereits im Modell zugeordnet", [vorhanden.code])
        z.grund = f"Attribut 13 '{e.bta_vorhanden}' ist nicht im BTA-Excel"

    lage_ok = [a for a in katalog.aufbauten if _passt_lage(a, el_lage, neig, tol)]
    passend = [a for a in lage_ok if _passt_dicke(a, e.dicke_mm, tol)]
    namen = _laengster_treffer([a for a in passend if _namenstreffer(e, a.code)])

    def rang(a: Bauteilaufbau) -> tuple:
        return (
            not _namenstreffer(e, a.code),
            abs((a.gesamtdicke_mm or 0) - e.dicke_mm),
            abs((a.neigung_grad if a.neigung_grad is not None else neig) - neig),
            a.code,
        )

    passend.sort(key=rang)
    codes = [a.code for a in passend]
    if len(namen) == 1:
        return setze(namen[0], attr.SICHER, "Name und Dicke passen", codes)
    if len(passend) == 1:
        return setze(passend[0], attr.SICHER, "einziger BTA mit passender Lage und Dicke", codes)
    if passend:
        return setze(passend[0], attr.VORGESCHLAGEN, f"{len(passend)} BTA mit gleicher Lage und Dicke", codes)

    nur_name = sorted((a for a in lage_ok if _namenstreffer(e, a.code)), key=rang)
    if nur_name:
        a = nur_name[0]
        return setze(a, attr.VORGESCHLAGEN,
                     f"Name passt, Dicke {e.dicke_mm:g} mm statt {a.gesamtdicke_mm:g} mm", [x.code for x in nur_name])
    z.sicherheit = attr.OFFEN
    z.kandidaten = [a.code for a in sorted(lage_ok, key=rang)]
    z.grund = z.grund or f"kein BTA ({el_lage}) mit Dicke {e.dicke_mm:g} mm"
    return z


def passung(e: HuellElement, aufbau: Bauteilaufbau, tol: Toleranzen = TOLERANZEN) -> str:
    """Leer, wenn Lage und Dicke zum BTA passen, sonst ein kurzer Grund (für die Rückfrage beim Zuweisen)."""
    neig = round(neigung_grad(e.normale), 2)
    el_lage = lage(neig, tol)
    if not _passt_lage(aufbau, el_lage, neig, tol):
        return f"Lage {el_lage} ({neig:.0f}°) statt {aufbau.kategorie}"
    if aufbau.gesamtdicke_mm is not None and not _passt_dicke(aufbau, e.dicke_mm, tol):
        return f"Dicke {e.dicke_mm:g} mm statt {aufbau.gesamtdicke_mm:g} mm"
    return ""


def weise_zu(elemente: list[HuellElement], aufbau: Bauteilaufbau | None, mitte: Vektor,
             tol: Toleranzen = TOLERANZEN) -> list[Zuordnung]:
    """Zuweisung durch den Werkplaner: alle Elemente bekommen diesen BTA (None = Zuweisung entfernen)."""
    ergebnis = []
    for e in elemente:
        neig = round(neigung_grad(e.normale), 2)
        z = Zuordnung(element_id=e.element_id, lage=lage(neig, tol), neigung_grad=neig, dicke_mm=e.dicke_mm)
        setze_von_hand(z, e, aufbau, mitte)
        if aufbau is None:
            z.sicherheit = ""
        ergebnis.append(z)
    return ergebnis
