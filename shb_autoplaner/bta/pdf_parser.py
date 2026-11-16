"""Liest Bauteilaufbauten aus dem Bauteilkatalog (PDF aus der Werkplanung).

Übergangslösung, bis Dokwood die BTA exportieren kann. Erwartet pro Aufbau eine
Seite mit dem Block "Bauteilaufbau": Schichten mit "-" eingeleitet, je Material,
Dicke ("21mm") und optional Bemerkungen, abgeschlossen mit "Gesamtaufbau 503mm".
Seiten ohne "Gesamtaufbau" (Deckblatt, Legende, Details) werden übersprungen.

Die Kernfunktion arbeitet auf dem Text einer Seite und braucht kein PyMuPDF;
nur `lese_pdf` öffnet die Datei.
"""

from __future__ import annotations

import re
from pathlib import Path

from shb_autoplaner.bta.model import KUERZEL, Bauteilaufbau, BtaKatalog, Schicht

_DICKE = re.compile(r"^(\d+(?:[.,]\d+)?)\s*mm$", re.IGNORECASE)
_BTA_NR = re.compile(r"\b(BTA|BRA)\s+([A-Z]{2})\s+(\d+)\b")
_CODE = re.compile(r"\b(AW|IW|DE|DA|BO)\s+(\d+\.\d+)\b")
_KATEGORIE_WORTE = ("Aussenwand", "Innenwand", "Geschossdecke", "Decke", "Dachaufbau", "Dach", "Boden")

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


def _zahl(text: str) -> float:
    wert = float(text.replace(",", "."))
    return int(wert) if wert.is_integer() else wert


def _zeilen(seitentext: str) -> list[str]:
    return [z.strip() for z in seitentext.splitlines() if z.strip()]


def _lies_schichten(zeilen: list[str]) -> tuple[list[Schicht], float | None]:
    schichten: list[Schicht] = []
    gesamt: float | None = None
    block: list[str] | None = None

    def abschliessen() -> None:
        if not block:
            return
        material, dicke, bemerkung = [], None, []
        for z in block:
            treffer = _DICKE.match(z)
            if dicke is None and treffer:
                dicke = _zahl(treffer.group(1))
            elif dicke is None:
                material.append(z)
            else:
                bemerkung.append(z)
        text = " ".join(material)
        schichten.append(
            Schicht(
                pos=len(schichten) + 1,
                ebene=0,
                material=text,
                dicke_mm=dicke,
                funktion=funktion_fuer(text),
                bemerkung=" ".join(bemerkung),
            )
        )

    for i, z in enumerate(zeilen):
        if z == "Gesamtaufbau":
            abschliessen()
            block = None
            if i + 1 < len(zeilen) and _DICKE.match(zeilen[i + 1]):
                gesamt = _zahl(_DICKE.match(zeilen[i + 1]).group(1))
            break
        if z == "-":
            abschliessen()
            block = []
        elif block is not None and z != "Bauteilaufbau":
            block.append(z)
    return schichten, gesamt


def _ebenen_setzen(schichten: list[Schicht]) -> None:
    """Gleich dicke Nachbarn aus Tragwerk und Dämmung liegen in derselben Ebene."""

    ebene = 0
    for i, s in enumerate(schichten):
        vorher = schichten[i - 1] if i else None
        parallel = (
            vorher is not None
            and s.dicke_mm is not None
            and s.dicke_mm == vorher.dicke_mm
            and {s.funktion, vorher.funktion} == {"tragend", "daemmung"}
        )
        if not parallel:
            ebene += 1
        s.ebene = ebene


def _kopf(zeilen: list[str]) -> tuple[str, str, str, list[str]]:
    """Liefert BTA-Nummer, Code, Bezeichnung und Warnungen aus dem Plankopf."""

    warnungen: list[str] = []
    bta_nr = ""
    for z in zeilen:
        t = _BTA_NR.search(z)
        if t:
            if t.group(1) != "BTA":
                warnungen.append(f"Plankopf schreibt '{t.group(0)}', gelesen als BTA")
            bta_nr = f"BTA {t.group(2)} {t.group(3)}"
            break

    code, bezeichnung = "", ""
    for z in zeilen:
        t = _CODE.search(z)
        if t:
            code = f"{t.group(1)} {t.group(2)}"
            bezeichnung = _BTA_NR.sub("", z).strip()
            break
    if not bezeichnung:
        ab = zeilen.index("Gesamtaufbau") if "Gesamtaufbau" in zeilen else 0
        for z in zeilen[ab:]:
            if z.startswith(_KATEGORIE_WORTE):
                bezeichnung = z
                break
    if not code:
        warnungen.append("Kein Code (z.B. 'AW 1.1') im Plankopf; Zuordnung nur über BTA-Nummer")
    return bta_nr, code, bezeichnung, warnungen


def _kategorie(code: str, bta_nr: str) -> str:
    for text in (code, bta_nr.replace("BTA ", "")):
        kuerzel = text[:2]
        if kuerzel in KUERZEL:
            return KUERZEL[kuerzel]
    return "unbekannt"


def lese_seite(seitentext: str) -> Bauteilaufbau | None:
    """Liest einen Aufbau aus dem Text einer Katalogseite, None wenn die Seite keinen enthält."""

    zeilen = _zeilen(seitentext)
    if "Gesamtaufbau" not in zeilen:
        return None
    schichten, gesamt = _lies_schichten(zeilen)
    if not schichten:
        return None
    _ebenen_setzen(schichten)
    bta_nr, code, bezeichnung, warnungen = _kopf(zeilen)
    aufbau = Bauteilaufbau(
        bta_nr=bta_nr,
        code=code,
        bezeichnung=bezeichnung,
        kategorie=_kategorie(code, bta_nr),
        gesamtdicke_mm=gesamt,
        schichten=schichten,
        warnungen=warnungen,
    )
    if gesamt is None:
        aufbau.warnungen.append("Gesamtaufbau ohne Dicke")
    elif abs(aufbau.summe_ebenen_mm() - gesamt) > 0.5:
        aufbau.warnungen.append(
            f"Summe der Ebenen {aufbau.summe_ebenen_mm():g} mm passt nicht zum Gesamtaufbau {gesamt:g} mm"
        )
    for s in schichten:
        if s.dicke_mm is None and s.funktion not in ("abdichtung", "luftdicht", "sonstige"):
            aufbau.warnungen.append(f"Schicht {s.pos} '{s.material}' ohne Dicke")
    return aufbau


def lese_seiten(seitentexte: list[str], quelle: dict | None = None) -> BtaKatalog:
    aufbauten = []
    for nr, text in enumerate(seitentexte, start=1):
        aufbau = lese_seite(text)
        if aufbau is not None:
            aufbau.warnungen = [f"Seite {nr}: {w}" for w in aufbau.warnungen]
            aufbauten.append(aufbau)
    return BtaKatalog(aufbauten=aufbauten, quelle=quelle or {})


def lese_pdf(pfad: str | Path) -> BtaKatalog:
    """Öffnet den Katalog mit PyMuPDF und liest alle Aufbauten."""

    try:
        import pymupdf
    except ImportError:  # ältere PyMuPDF-Versionen
        import fitz as pymupdf

    pfad = Path(pfad)
    with pymupdf.open(pfad) as dokument:
        texte = [seite.get_text() for seite in dokument]
    return lese_seiten(texte, quelle={"typ": "bauteilkatalog_pdf", "datei": pfad.name, "seiten": len(texte)})
