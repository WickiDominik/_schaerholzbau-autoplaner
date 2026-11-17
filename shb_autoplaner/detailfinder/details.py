"""Aus Kontakten Linien- und Punktdetails bilden und gleiche Details zu Detailtypen zusammenfassen.

Liniendetail: ein oder mehrere Linienkontakte, die zusammen einen Anschluss bilden.
Zwei Kontakte gehören zusammen, wenn sie ein Element teilen (oder dasselbe Paar
an zwei Flächen sind), parallel laufen,
sich in Längsrichtung überdecken und höchstens um die Dicke des gemeinsamen
Elements versetzt sind. So wird z. B. "AW EG – DE – AW OG" ein Detail, obwohl
sich AW EG und AW OG nicht berühren.

Punktdetail: Stelle, an der Enden von Liniendetails mit verschiedenen Richtungen
zusammentreffen (Gebäudeecke, Wandstoss auf Decke). Enden gehören zusammen, wenn
ihre Details ein Element teilen und sie höchstens die grösste Elementdicke plus
Modelltoleranz auseinander liegen.

Detailtyp: Art | Topologie (Lagen) | BTA | Winkel zwischen den Bauteilen.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from shb_autoplaner.common.config import TOLERANZEN, Toleranzen
from shb_autoplaner.detailfinder.geometrie import (
    Quader,
    Vektor,
    abstand,
    mal,
    minus,
    mittel,
    plus,
    punkt,
    winkel_grad,
)
from shb_autoplaner.detailfinder.kontakte import Kontakt
from shb_autoplaner.matcher.logik import lage as lage_aus_neigung
from shb_autoplaner.matcher.logik import neigung_grad


class _Gruppen:
    """Union-Find."""

    def __init__(self, n: int):
        self.eltern = list(range(n))

    def wurzel(self, i: int) -> int:
        while self.eltern[i] != i:
            self.eltern[i] = self.eltern[self.eltern[i]]
            i = self.eltern[i]
        return i

    def vereine(self, i: int, j: int) -> None:
        self.eltern[self.wurzel(i)] = self.wurzel(j)

    def gruppen(self) -> list[list[int]]:
        g: dict[int, list[int]] = {}
        for i in range(len(self.eltern)):
            g.setdefault(self.wurzel(i), []).append(i)
        return sorted(g.values(), key=lambda x: x[0])


@dataclass
class Detail:
    art: str  # "linie" oder "punkt"
    elemente: list[int]
    lage: Vektor  # Linie: Mitte, Punkt: Lage des Punkts
    start: Vektor | None = None
    ende: Vektor | None = None
    richtung: Vektor | None = None
    laenge: float = 0.0
    kontakte: list[Kontakt] = field(default_factory=list)
    linien: list[int] = field(default_factory=list)  # Punkt: Indizes der beteiligten Liniendetails
    schluessel: str = ""
    typ: str = ""
    detail_id: str = ""


def _parallel(a: Vektor, b: Vektor, tol: Toleranzen) -> bool:
    return winkel_grad(a, b) <= tol.lage_grad


def _intervall(k: Kontakt, bezug: Vektor, richtung: Vektor) -> tuple[float, float]:
    s, e = punkt(minus(k.start, bezug), richtung), punkt(minus(k.ende, bezug), richtung)
    return min(s, e), max(s, e)


def _gehoeren_zusammen(k1: Kontakt, k2: Kontakt, quader: dict[int, Quader], tol: Toleranzen) -> bool:
    gemeinsam = set(k1.elemente) & set(k2.elemente)
    if not gemeinsam or not _parallel(k1.richtung, k2.richtung, tol):
        return False
    r = k1.richtung
    lo1, hi1 = _intervall(k1, k1.mitte, r)
    lo2, hi2 = _intervall(k2, k1.mitte, r)
    if min(hi1, hi2) - max(lo1, lo2) <= tol.modell_mm:
        return False
    d = minus(k2.mitte, k1.mitte)
    quer = minus(d, mal(r, punkt(d, r)))
    if len(gemeinsam) == 2:
        # gleiches Paar über zwei Flächen (Überschneidung im ungenauen Modell): ein Anschluss
        return punkt(quer, quer) ** 0.5 <= max(quader[e].dicke for e in gemeinsam) + tol.modell_mm
    s = quader[gemeinsam.pop()]
    durch_dicke = punkt(quer, s.normale)
    seitlich = minus(quer, mal(s.normale, durch_dicke))
    return (abs(durch_dicke) <= s.dicke + tol.modell_mm
            and abs(punkt(seitlich, seitlich)) ** 0.5 <= max(k1.breite, k2.breite) / 2 + tol.modell_mm)


def bilde_liniendetails(kontakte: list[Kontakt], quader: dict[int, Quader],
                        tol: Toleranzen = TOLERANZEN) -> list[Detail]:
    linien = [k for k in kontakte if k.art == "linie"]
    gruppen = _Gruppen(len(linien))
    for i, k1 in enumerate(linien):
        for j in range(i + 1, len(linien)):
            if _gehoeren_zusammen(k1, linien[j], quader, tol):
                gruppen.vereine(i, j)
    details = []
    for gruppe in gruppen.gruppen():
        ks = [linien[i] for i in gruppe]
        r = ks[0].richtung
        bezug = mittel([k.mitte for k in ks])
        lo = min(_intervall(k, bezug, r)[0] for k in ks)
        hi = max(_intervall(k, bezug, r)[1] for k in ks)
        elemente = sorted({e for k in ks for e in k.elemente})
        details.append(Detail("linie", elemente, plus(bezug, mal(r, (lo + hi) / 2)), plus(bezug, mal(r, lo)),
                              plus(bezug, mal(r, hi)), r, round(hi - lo, 1), ks))
    return details


def bilde_punktdetails(linien: list[Detail], quader: dict[int, Quader],
                       tol: Toleranzen = TOLERANZEN) -> list[Detail]:
    enden = [(i, p) for i, d in enumerate(linien) for p in (d.start, d.ende)]
    gruppen = _Gruppen(len(enden))
    for x, (i, p) in enumerate(enden):
        for y in range(x + 1, len(enden)):
            j, q = enden[y]
            if i == j or _parallel(linien[i].richtung, linien[j].richtung, tol):
                continue
            gemeinsam = set(linien[i].elemente) & set(linien[j].elemente)
            if not gemeinsam:
                continue
            grenze = max(quader[e].dicke for e in set(linien[i].elemente) | set(linien[j].elemente))
            if abstand(p, q) <= grenze + tol.modell_mm:
                gruppen.vereine(x, y)
    punkte = []
    for gruppe in gruppen.gruppen():
        beteiligte = sorted({enden[x][0] for x in gruppe})
        if len(beteiligte) < 2:
            continue
        elemente = sorted({e for i in beteiligte for e in linien[i].elemente})
        punkte.append(Detail("punkt", elemente, mittel([enden[x][1] for x in gruppe]), linien=beteiligte))
    return punkte


def element_lage(q: Quader, tol: Toleranzen = TOLERANZEN) -> str:
    return q.lage or lage_aus_neigung(neigung_grad(q.normale), tol)


def detail_schluessel(detail: Detail, quader: dict[int, Quader], tol: Toleranzen = TOLERANZEN) -> str:
    qs = [quader[e] for e in detail.elemente]
    topologie = "+".join(sorted(element_lage(q, tol) for q in qs))
    bta = "+".join(sorted(q.bta or "?" for q in qs))
    winkel = sorted({
        int(round(winkel_grad(a.normale, b.normale) / tol.winkel_raster_grad) * tol.winkel_raster_grad)
        for i, a in enumerate(qs) for b in qs[i + 1:]
    })
    return f"{detail.art}|{topologie}|{bta}|{','.join(str(w) for w in winkel)}"


def _ort(d: Detail) -> tuple[float, float, float]:
    return tuple(round(c, 0) for c in d.lage)  # type: ignore[return-value]


def typisiere(details: list[Detail], quader: dict[int, Quader], tol: Toleranzen = TOLERANZEN) -> dict[str, str]:
    """Vergibt Detailtyp (L01, P01 …) und Detail-ID (L01-001 …). Liefert Typ → Schlüssel."""
    for d in details:
        d.schluessel = detail_schluessel(d, quader, tol)
    typen: dict[str, str] = {}
    for art, praefix in (("linie", "L"), ("punkt", "P")):
        schluessel = sorted({d.schluessel for d in details if d.art == art})
        for n, s in enumerate(schluessel, start=1):
            typ = f"{praefix}{n:02d}"
            typen[typ] = s
            gleiche = sorted((d for d in details if d.schluessel == s), key=_ort)
            for m, d in enumerate(gleiche, start=1):
                d.typ = typ
                d.detail_id = f"{typ}-{m:03d}"
    return typen
