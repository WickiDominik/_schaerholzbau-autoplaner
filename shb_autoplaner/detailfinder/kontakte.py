"""Kontakte zwischen Hüllenvolumen per Raycasting finden, auch bei Lücken und Überschneidungen.

Ablauf für jedes Paar, dessen um die Modelltoleranz vergrösserte Bounding-Boxen
sich überlappen:

1. Für jede Seitenfläche von Element A wird geprüft, ob B davor liegt
   (B reicht bis auf die Modelltoleranz an die Fläche und überdeckt sie seitlich).
2. Auf dem überdeckten Teil der Fläche wird ein Raster von Strahlen erzeugt.
   Jeder Strahl läuft durch A hindurch bis eine Toleranz über die Fläche hinaus.
3. Ein Strahl zählt als Kontakt, wenn B höchstens die Modelltoleranz hinter dem
   Austritt aus A beginnt (Lücke) oder A überschneidet (ungenaues Modell).

Die Strahlen gehen über eine austauschbare Funktion: in Cadwork über
element_controller.cast_ray_and_get_element_intersections gegen die echte
Elementgeometrie, in den Tests über die Quader-Geometrie.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from shb_autoplaner.common.config import TOLERANZEN, Toleranzen
from shb_autoplaner.detailfinder.geometrie import (
    Quader,
    Vektor,
    huellen_ueberlappen,
    mal,
    minus,
    mittel,
    plus,
    punkt,
    strahl_quader,
)

# (start, ende, radius, element_ids) -> {element_id: [Treffpunkte]}
Strahlwerfer = Callable[[Vektor, Vektor, float, list[int]], dict[int, list[Vektor]]]


class QuaderStrahl:
    """Strahlwerfer auf Basis der Quader, ohne Cadwork (Tests, Kommandozeile)."""

    def __init__(self, quader: list[Quader]):
        self.quader = {q.element_id: q for q in quader}
        self.anzahl = 0

    def __call__(self, start: Vektor, ende: Vektor, radius: float, ids: list[int]) -> dict[int, list[Vektor]]:
        self.anzahl += 1
        treffer: dict[int, list[Vektor]] = {}
        for eid in ids:
            q = self.quader[eid]
            eintritt = strahl_quader(start, ende, q, radius)
            if eintritt is None:
                continue
            austritt = strahl_quader(ende, start, q, radius)
            treffer[eid] = [eintritt, austritt] if austritt is not None else [eintritt]
        return treffer


@dataclass
class Kontakt:
    a: int
    b: int
    flaeche: str  # Seitenfläche von A, z. B. "+zl"
    punkte: list[Vektor] = field(default_factory=list)
    mitte: Vektor = (0.0, 0.0, 0.0)
    richtung: Vektor = (1.0, 0.0, 0.0)
    start: Vektor = (0.0, 0.0, 0.0)
    ende: Vektor = (0.0, 0.0, 0.0)
    laenge: float = 0.0
    breite: float = 0.0
    art: str = "linie"  # "linie" oder "flaeche"
    luecke_max: float = 0.0  # grösste gefundene Lücke in mm (negativ = Überschneidung)

    @property
    def elemente(self) -> tuple[int, int]:
        return (self.a, self.b)


ACHSNAMEN = ("xl", "yl", "zl")


def _flaechen_kandidaten(a: Quader, b: Quader, tol: float):
    """Seitenflächen von A, vor denen B liegt, mit dem überdeckten Bereich (lokale Koordinaten)."""
    ecken_b = [a.lokal(p) for p in b.eckpunkte()]
    for k in range(3):
        u, v = [i for i in range(3) if i != k]
        for seite, vorzeichen in ((a.masse[k], 1.0), (0.0, -1.0)):
            abstaende = [(p[k] - seite) * vorzeichen for p in ecken_b]
            # B muss bis an die Fläche reichen und auf ihrer Aussenseite weitergehen;
            # sonst ist es nur eine Seitenfläche einer Überschneidung
            if min(abstaende) > tol or max(abstaende) <= tol:
                continue
            bereich = []
            for i in (u, v):
                lo = max(0.0, min(p[i] for p in ecken_b))
                hi = min(a.masse[i], max(p[i] for p in ecken_b))
                bereich.append((lo, hi))
            if any(hi - lo <= 2 * tol for lo, hi in bereich):
                continue  # B berührt die Fläche nur an einer Kante
            yield k, u, v, seite, vorzeichen, bereich


def _raster(lo: float, hi: float, tol: Toleranzen) -> tuple[list[float], float]:
    n = min(tol.strahlen_max, max(2, math.ceil((hi - lo) / tol.raster_mm)))
    schritt = (hi - lo) / n
    return [lo + schritt * (i + 0.5) for i in range(n)], schritt


def _kontaktpunkte(a: Quader, b: Quader, strahl: Strahlwerfer, tol: Toleranzen) -> list[Kontakt]:
    kontakte = []
    t = tol.modell_mm
    for k, u, v, seite, vorzeichen, bereich in _flaechen_kandidaten(a, b, t):
        normale = mal(a.achsen[k], vorzeichen)
        us, du = _raster(*bereich[0], tol)
        vs, dv = _raster(*bereich[1], tol)
        punkte, luecken = [], []
        tiefe = a.masse[k] + t
        for pu in us:
            for pv in vs:
                lokal = [0.0, 0.0, 0.0]
                lokal[k], lokal[u], lokal[v] = seite, pu, pv
                p = a.welt(tuple(lokal))
                start, ende = minus(p, mal(normale, tiefe)), plus(p, mal(normale, t))
                treffer = strahl(start, ende, tol.strahl_radius_mm, [a.element_id, b.element_id])
                if a.element_id not in treffer or b.element_id not in treffer:
                    continue
                ta = [punkt(minus(q, start), normale) for q in treffer[a.element_id]]
                tb = [punkt(minus(q, start), normale) for q in treffer[b.element_id]]
                a_aus, b_ein, b_aus = max(ta), min(tb), max(tb)
                if b_ein > a_aus + t or b_aus < a_aus - t:
                    continue
                tc = (a_aus + min(max(b_ein, min(ta)), a_aus + t)) / 2
                punkte.append(plus(start, mal(normale, tc)))
                luecken.append(b_ein - a_aus + 2 * tol.strahl_radius_mm)
        if punkte:
            kontakt = Kontakt(a.element_id, b.element_id, ("+" if vorzeichen > 0 else "-") + ACHSNAMEN[k], punkte,
                              luecke_max=round(max(luecken), 1))
            _form(kontakt, a.achsen[u], a.achsen[v], du, dv, max(a.dicke, b.dicke), tol)
            kontakte.append(kontakt)
    return kontakte


def _hauptrichtung(werte: list[tuple[float, float]]) -> tuple[float, float]:
    """Hauptachse einer 2D-Punktwolke (Hauptkomponente)."""
    n = len(werte)
    mu = sum(w[0] for w in werte) / n
    mv = sum(w[1] for w in werte) / n
    suu = sum((w[0] - mu) ** 2 for w in werte)
    svv = sum((w[1] - mv) ** 2 for w in werte)
    suv = sum((w[0] - mu) * (w[1] - mv) for w in werte)
    if suu == svv == suv == 0:
        return (1.0, 0.0)
    winkel = 0.5 * math.atan2(2 * suv, suu - svv)
    return (math.cos(winkel), math.sin(winkel))


def _form(kontakt: Kontakt, eu: Vektor, ev: Vektor, du: float, dv: float, dicke_max: float, tol: Toleranzen) -> None:
    """Mittellinie, Länge und Breite des Kontaktstreifens aus den Treffpunkten."""
    mitte = mittel(kontakt.punkte)
    werte = [(punkt(minus(p, mitte), eu), punkt(minus(p, mitte), ev)) for p in kontakt.punkte]
    cu, cv = _hauptrichtung(werte)
    richtung = plus(mal(eu, cu), mal(ev, cv))
    quer = plus(mal(eu, -cv), mal(ev, cu))
    entlang = [w[0] * cu + w[1] * cv for w in werte]
    seitlich = [-w[0] * cv + w[1] * cu for w in werte]
    halb_l = (abs(cu) * du + abs(cv) * dv) / 2
    halb_b = (abs(cv) * du + abs(cu) * dv) / 2
    lo, hi = min(entlang) - halb_l, max(entlang) + halb_l
    s_lo, s_hi = min(seitlich) - halb_b, max(seitlich) + halb_b
    mitte = plus(mitte, mal(quer, (s_lo + s_hi) / 2))
    kontakt.richtung = richtung
    kontakt.start = plus(mitte, mal(richtung, lo))
    kontakt.ende = plus(mitte, mal(richtung, hi))
    kontakt.mitte = plus(mitte, mal(richtung, (lo + hi) / 2))
    kontakt.laenge = round(hi - lo, 1)
    kontakt.breite = round(s_hi - s_lo, 1)
    kontakt.art = "linie" if kontakt.breite <= dicke_max + 2 * tol.modell_mm else "flaeche"


# (erledigt, gesamt) -> False bricht ab
Fortschritt = Callable[[int, int], bool]


class Abgebrochen(Exception):
    """Die Suche wurde über den Fortschritt abgebrochen."""


def kandidatenpaare(quader: list[Quader], zuschlag: float) -> list[tuple[Quader, Quader]]:
    """Paare, deren um den Zuschlag vergrösserte Bounding-Boxen sich überlappen (Sweep entlang x).

    Statt alle n² Paare zu prüfen, werden die Boxen nach x sortiert; jedes Element wird nur mit
    denen verglichen, die in x noch offen sind. Bei tausenden Elementen ist das der Unterschied
    zwischen Sekunden und Stunden.
    """
    boxen = []
    for q in quader:
        lo, hi = q.huelle(zuschlag)
        boxen.append((lo, hi, q))
    boxen.sort(key=lambda b: b[0][0])
    paare = []
    offen: list[tuple[Vektor, Vektor, Quader]] = []
    for box in boxen:
        lo, hi, q = box
        offen = [o for o in offen if o[1][0] >= lo[0]]
        for olo, ohi, oq in offen:
            if all(olo[i] <= hi[i] and lo[i] <= ohi[i] for i in (1, 2)):
                paare.append((oq, q))
        offen.append(box)
    # Reihenfolge wie bisher (nach Eingabe), damit Ergebnisse stabil bleiben
    rang = {q.element_id: i for i, q in enumerate(quader)}
    paare = [(a, b) if rang[a.element_id] < rang[b.element_id] else (b, a) for a, b in paare]
    paare.sort(key=lambda p: (rang[p[0].element_id], rang[p[1].element_id]))
    return paare


def finde_kontakte(quader: list[Quader], strahl: Strahlwerfer | None = None,
                   tol: Toleranzen = TOLERANZEN, fortschritt: Fortschritt | None = None) -> list[Kontakt]:
    """Alle Kontakte zwischen den Quadern, je Paar und Seitenfläche einer."""
    strahl = strahl or QuaderStrahl(quader)
    kontakte = []
    # Zuschlag doppelt: die Boxen beider Elemente sind vergrössert
    paare = kandidatenpaare(quader, tol.modell_mm / 2)
    for n, (a, b) in enumerate(paare):
        if fortschritt and fortschritt(n, len(paare)) is False:
            raise Abgebrochen()
        if not huellen_ueberlappen(a, b, tol.modell_mm):
            continue
        gefunden = _kontaktpunkte(a, b, strahl, tol)
        if not gefunden:
            # B kann mit einer Fläche an A stossen, die A nur an einer Kante berührt
            gefunden = _kontaktpunkte(b, a, strahl, tol)
        kontakte.extend(gefunden)
    if fortschritt:
        fortschritt(len(paare), len(paare))
    return kontakte
