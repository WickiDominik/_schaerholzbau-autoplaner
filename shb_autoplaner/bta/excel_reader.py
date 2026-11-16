"""Liest Bauteilaufbauten aus dem BTA-Excel (Vorlage des BTA-Plugins `_bta-cadwork-plugin`).

Unterstützt die drei bekannten Versionen der Vorlage:

- "Übersicht": aktive BTA in Spalte C, Zeilen 3–30, wenn Spalte K = WAHR
- "Projektdaten": BTA in Spalte C, Zeilen 7–30
- "Hauptseite": BTA in Spalte A ab Zeile 8 (z.B. BTA_MFH Steiger_Kriens.xlsm)

Gibt es keine dieser Seiten, gilt jedes Blatt mit einer Kopfzeile "Nr" als BTA
(ausser "Vorlage..."). Pro BTA-Blatt: Typ in A3, Kopfzeile "Nr", darunter die
Schichten (Nr = Ebene, Sortierung = Position), danach "Bauteileigenschaften"
mit "Dicke" und "Neigung". Die Spaltennamen unterscheiden sich je nach Version
(z.B. "Text BTA" oder "Beschreibung"); gelesen wird über die Kopfzeile.

Der Blattname ist der BTA-Name. Unter diesem Namen erwartet das BTA-Plugin den
Aufbau im User-Attribut 13 des Hüllenvolumens.
"""

from __future__ import annotations

import re
from pathlib import Path

from shb_autoplaner.bta.funktionen import funktion_fuer
from shb_autoplaner.bta.model import Bauteilaufbau, BtaKatalog, Schicht

Zeilen = list[list]

# Spalte im Modell -> mögliche Überschriften (klein geschrieben)
_SPALTEN = {
    "nr": ("nr",),
    "sortierung": ("sortierung",),
    "text": ("text bta", "beschreibung"),
    "cad": ("cad", "material"),
    "dicke": ("dicke",),
    "hauptschicht": ("schicht?", "d-relevant"),
    "dicke_eff": ("dicke eff.",),
}

_KATEGORIE = (
    ("aussenwand", "aussenwand"),
    ("fassade", "aussenwand"),
    ("innenwand", "innenwand"),
    ("trennwand", "innenwand"),
    ("decke", "decke"),
    ("boden", "boden"),
    ("dach", "dach"),
)

_MM = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)\s*(mm)?\s*$", re.IGNORECASE)


def _zelle(zeilen: Zeilen, reihe: int, spalte: int):
    """1-basierte Reihe und Spalte wie in Excel; leer, wenn ausserhalb."""
    if reihe - 1 < len(zeilen) and spalte - 1 < len(zeilen[reihe - 1]):
        return zeilen[reihe - 1][spalte - 1]
    return ""


def _text(wert) -> str:
    return "" if wert is None else str(wert).strip()


def _zahl(wert) -> float | None:
    if isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return int(wert) if float(wert).is_integer() else float(wert)
    treffer = _MM.match(_text(wert))
    if treffer:
        z = float(treffer.group(1).replace(",", "."))
        return int(z) if z.is_integer() else z
    return None


def aktive_bta_namen(blaetter: dict[str, Zeilen]) -> list[str]:
    """Liste der BTA-Blätter, wie sie die Übersichtsseite der jeweiligen Version führt."""

    namen: list[str] = []
    if "Übersicht" in blaetter:
        z = blaetter["Übersicht"]
        namen = [_text(_zelle(z, r, 3)) for r in range(3, 31) if _zelle(z, r, 11) is True]
    elif "Projektdaten" in blaetter:
        z = blaetter["Projektdaten"]
        namen = [_text(_zelle(z, r, 3)) for r in range(7, 31)]
    elif "Hauptseite" in blaetter:
        z = blaetter["Hauptseite"]
        for r in range(8, len(z) + 1):
            name = _text(_zelle(z, r, 1))
            if not name:
                break
            namen.append(name)
    else:
        namen = [n for n, z in blaetter.items() if _kopfzeile(z) is not None and not n.startswith("Vorlage")]
    return [n for n in namen if n]


def _kopfzeile(zeilen: Zeilen) -> int | None:
    for i, reihe in enumerate(zeilen):
        if reihe and _text(reihe[0]) == "Nr":
            return i
    return None


def _spaltenindex(kopf: list) -> dict[str, int]:
    namen = [_text(k).lower() for k in kopf]
    index: dict[str, int] = {}
    for feld, moegliche in _SPALTEN.items():
        for m in moegliche:
            if m in namen:
                index[feld] = namen.index(m)
                break
    return index


def _kategorie(typ: str) -> str:
    t = typ.lower()
    for wort, kategorie in _KATEGORIE:
        if wort in t:
            return kategorie
    return "unbekannt"


def _eigenschaft(zeilen: Zeilen, namen: tuple[str, ...]) -> float | None:
    """Wert einer Bauteileigenschaft (z.B. "Dicke" -> "453mm"): erste Zahl rechts vom Namen."""
    for reihe in zeilen:
        if reihe and _text(reihe[0]) in namen:
            for wert in reihe[4:7]:
                z = _zahl(wert)
                if z is not None:
                    return z
    return None


def lese_blatt(name: str, zeilen: Zeilen) -> Bauteilaufbau | None:
    """Liest ein BTA-Blatt; None, wenn es keine Kopfzeile "Nr" hat."""

    kopf_i = _kopfzeile(zeilen)
    if kopf_i is None:
        return None
    spalten = _spaltenindex(zeilen[kopf_i])
    warnungen: list[str] = []
    fehlend = [f for f in ("nr", "text", "dicke") if f not in spalten]
    if fehlend:
        return Bauteilaufbau(
            bta_nr="", code=name, bezeichnung=name, kategorie="unbekannt", gesamtdicke_mm=None,
            warnungen=[f"Spalten fehlen: {', '.join(fehlend)}"],
        )

    def wert(reihe: list, feld: str):
        i = spalten.get(feld)
        return reihe[i] if i is not None and i < len(reihe) else ""

    schichten: list[Schicht] = []
    for reihe in zeilen[kopf_i + 1:]:
        if not reihe:
            continue
        erste = _text(reihe[0])
        if erste.lower() in ("innen", "innen/unten", "total", "bauteileigenschaften"):
            break
        nr = wert(reihe, "nr")
        text = _text(wert(reihe, "text"))
        if isinstance(nr, bool) or not isinstance(nr, (int, float)) or nr <= 0 or not text or text == "0":
            continue
        zeilen_text = [t.strip() for t in text.split("\n") if t.strip()]
        material = zeilen_text[0].rstrip(",").strip()
        bemerkung = " ".join(zeilen_text[1:])
        sortierung = _zahl(wert(reihe, "sortierung"))
        haupt = wert(reihe, "hauptschicht")
        schichten.append(
            Schicht(
                pos=int(sortierung) if sortierung else len(schichten) + 1,
                ebene=int(nr),
                material=material,
                dicke_mm=_zahl(wert(reihe, "dicke")),
                funktion=funktion_fuer(" ".join(zeilen_text)),
                bemerkung=bemerkung,
                dicke_eff_mm=_zahl(wert(reihe, "dicke_eff")) if "dicke_eff" in spalten else None,
                cad_material=_text(wert(reihe, "cad")),
                hauptschicht=haupt is not False,
            )
        )

    typ = _text(_zelle(zeilen, 3, 1))
    gesamt = _eigenschaft(zeilen, ("Dicke", "Gesamtaufbau", "Ensemble de la construction"))
    aufbau = Bauteilaufbau(
        bta_nr="",
        code=name,
        bezeichnung=f"{typ} {name}".strip(),
        kategorie=_kategorie(typ),
        gesamtdicke_mm=gesamt,
        schichten=schichten,
        warnungen=warnungen,
        neigung_grad=_eigenschaft(zeilen, ("Neigung", "Pente")),
    )
    if not schichten:
        warnungen.append("keine Schichten")
    if aufbau.kategorie == "unbekannt":
        warnungen.append(f"Bauteiltyp '{typ}' in A3 unbekannt")
    if gesamt is None:
        aufbau.gesamtdicke_mm = aufbau.summe_ebenen_mm() or None
        warnungen.append("keine Dicke in den Bauteileigenschaften, Summe der Schichten verwendet")
    elif schichten and abs(aufbau.summe_ebenen_mm() - gesamt) > 0.5:
        warnungen.append(f"Summe der Schichten {aufbau.summe_ebenen_mm():g} mm, Dicke {gesamt:g} mm")
    return aufbau


def lese_arbeitsmappe(blaetter: dict[str, Zeilen], quelle: dict | None = None) -> BtaKatalog:
    """Liest alle aktiven BTA einer Arbeitsmappe (Blattname -> Zeilen)."""

    aufbauten = []
    for name in aktive_bta_namen(blaetter):
        if name not in blaetter:
            aufbauten.append(
                Bauteilaufbau(bta_nr="", code=name, bezeichnung=name, kategorie="unbekannt",
                              gesamtdicke_mm=None, warnungen=["in der Übersicht, aber kein Blatt mit diesem Namen"])
            )
            continue
        aufbau = lese_blatt(name, blaetter[name])
        if aufbau is not None:
            aufbauten.append(aufbau)
    return BtaKatalog(aufbauten=aufbauten, quelle=quelle or {})


def lese_excel(pfad: str | Path) -> BtaKatalog:
    """Öffnet das BTA-Excel (.xlsx/.xlsm) und liest alle aktiven BTA.

    Gelesen werden die zuletzt gespeicherten Werte; das Excel muss also nach
    der letzten Änderung gespeichert worden sein.
    """

    from shb_autoplaner.vendor import pylightxl

    pfad = Path(pfad)
    mappe = pylightxl.readxl(str(pfad))
    blaetter = {name: [list(r) for r in mappe.ws(ws=name).rows] for name in mappe.ws_names}
    return lese_arbeitsmappe(blaetter, quelle={"typ": "bta_excel", "datei": pfad.name})
