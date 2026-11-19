"""Geometrie für den Detailfinder: Vektoren, Quader (Hüllenvolumen) und Strahltest.

Ein Hüllenvolumen wird als gedrehter Quader beschrieben: Ursprung (Ecke mit den
kleinsten lokalen Koordinaten), die drei Elementachsen xl, yl, zl und die Masse
entlang dieser Achsen. Die Dicke ist das Mass entlang zl, wie im Matcher.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

Vektor = tuple[float, float, float]


def plus(a: Vektor, b: Vektor) -> Vektor:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def minus(a: Vektor, b: Vektor) -> Vektor:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mal(a: Vektor, s: float) -> Vektor:
    return (a[0] * s, a[1] * s, a[2] * s)


def punkt(a: Vektor, b: Vektor) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def kreuz(a: Vektor, b: Vektor) -> Vektor:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def laenge(a: Vektor) -> float:
    return math.sqrt(punkt(a, a))


def einheit(a: Vektor) -> Vektor:
    l = laenge(a)
    if l == 0:
        raise ValueError("Nullvektor hat keine Richtung")
    return mal(a, 1.0 / l)


def abstand(a: Vektor, b: Vektor) -> float:
    return laenge(minus(a, b))


def winkel_grad(a: Vektor, b: Vektor) -> float:
    """Winkel zwischen zwei Richtungen ohne Vorzeichen, 0–90°."""
    c = abs(punkt(einheit(a), einheit(b)))
    return math.degrees(math.acos(min(1.0, c)))


def mittel(punkte: list[Vektor]) -> Vektor:
    n = len(punkte)
    return (sum(p[0] for p in punkte) / n, sum(p[1] for p in punkte) / n, sum(p[2] for p in punkte) / n)


EPS = 1e-9


def _richtung(v: Vektor | None) -> Vektor | None:
    if v is None:
        return None
    l = laenge(v)
    return mal(v, 1.0 / l) if l > EPS else None


def _senkrecht(v: Vektor, n: Vektor) -> Vektor | None:
    """Anteil von v senkrecht zu n als Einheitsvektor, None wenn (fast) parallel."""
    r = minus(v, mal(n, punkt(v, n)))
    return mal(r, 1.0 / laenge(r)) if laenge(r) > 1e-6 * max(laenge(v), EPS) else None


def _ausdehnung(punkte: list[Vektor], n: Vektor) -> float:
    werte = [punkt(p, n) for p in punkte]
    return max(werte) - min(werte)


def _verschiedene(punkte: list[Vektor], hoechstens: int = 32) -> list[Vektor]:
    eindeutig = list(dict.fromkeys((round(p[0], 3), round(p[1], 3), round(p[2], 3)) for p in punkte))
    if len(eindeutig) > hoechstens:
        schritt = len(eindeutig) / hoechstens
        eindeutig = [eindeutig[int(i * schritt)] for i in range(hoechstens)]
    return eindeutig


def _dickenrichtung(punkte: list[Vektor]) -> Vektor | None:
    """Normale mit der kleinsten Ausdehnung der Punktwolke (Kandidaten: Normalen aus Punkt-Dreiecken)."""
    beste, kleinste = None, math.inf
    n = len(punkte)
    for i in range(n):
        for j in range(i + 1, n):
            a = minus(punkte[j], punkte[i])
            for k in range(j + 1, n):
                normale = _richtung(kreuz(a, minus(punkte[k], punkte[i])))
                if normale is None:
                    continue
                d = _ausdehnung(punkte, normale)
                if d < kleinste - 1e-6:
                    beste, kleinste = normale, d
    return beste


def _laengsrichtung(punkte: list[Vektor], z: Vektor) -> Vektor | None:
    """Kantenrichtung in der Ebene senkrecht zu z mit dem kleinsten umschliessenden Rechteck."""
    beste, kleinste = None, math.inf
    n = len(punkte)
    for i in range(n):
        for j in range(i + 1, n):
            x = _senkrecht(minus(punkte[j], punkte[i]), z)
            if x is None:
                continue
            y = kreuz(z, x)
            flaeche = _ausdehnung(punkte, x) * _ausdehnung(punkte, y)
            if flaeche < kleinste - 1e-6:
                beste, kleinste = x, flaeche
    return beste


def elementachsen(eckpunkte: list[Vektor], xl: Vektor | None = None,
                  zl: Vektor | None = None) -> tuple[Vektor, Vektor, Vektor]:
    """Rechtshändige Achsen (x, y, z); fehlende oder unbrauchbare Cadwork-Achsen aus den Eckpunkten."""
    x, z = _richtung(xl), _richtung(zl)
    if x is not None and z is not None:
        z = _senkrecht(z, x)
    if z is None:
        punkte = _verschiedene(eckpunkte)
        z = _dickenrichtung(punkte) if len(punkte) >= 3 else None
        if z is None:
            z = (0.0, 0.0, 1.0)
        if x is not None:
            x = _senkrecht(x, z)
    if x is None:
        punkte = _verschiedene(eckpunkte)
        x = _laengsrichtung(punkte, z) if len(punkte) >= 2 else None
        if x is None:
            x = _senkrecht((1.0, 0.0, 0.0), z) or _senkrecht((0.0, 1.0, 0.0), z)
    y = einheit(kreuz(z, x))
    return x, y, z


@dataclass
class Quader:
    element_id: int
    ursprung: Vektor
    achsen: tuple[Vektor, Vektor, Vektor]  # xl, yl, zl als Einheitsvektoren
    masse: Vektor  # Länge entlang xl, yl, zl
    name: str = ""
    bta: str = ""
    lage: str = ""
    extra: dict = field(default_factory=dict)

    @classmethod
    def aus_eckpunkten(cls, element_id: int, eckpunkte: list[Vektor], xl: Vektor | None, zl: Vektor | None,
                       **kw) -> Quader:
        """Umhüllender Quader der Eckpunkte in den Elementachsen (so liefert Cadwork die Geometrie).

        Liefert Cadwork keine brauchbaren Achsen (Nullvektor, z.B. bei Hüllen), werden sie aus den
        Eckpunkten bestimmt: zl in Richtung der kleinsten Ausdehnung (Dicke), xl entlang einer Kante.
        """
        achsen = elementachsen(eckpunkte, xl, zl)
        x, y, z = achsen
        lokal = [tuple(punkt(p, a) for a in achsen) for p in eckpunkte]
        mins = [min(p[i] for p in lokal) for i in range(3)]
        maxs = [max(p[i] for p in lokal) for i in range(3)]
        ursprung = plus(plus(mal(x, mins[0]), mal(y, mins[1])), mal(z, mins[2]))
        masse = (maxs[0] - mins[0], maxs[1] - mins[1], maxs[2] - mins[2])
        return cls(element_id, ursprung, achsen, masse, **kw)

    @property
    def dicke(self) -> float:
        return self.masse[2]

    @property
    def normale(self) -> Vektor:
        return self.achsen[2]

    def lokal(self, p: Vektor) -> Vektor:
        d = minus(p, self.ursprung)
        return (punkt(d, self.achsen[0]), punkt(d, self.achsen[1]), punkt(d, self.achsen[2]))

    def welt(self, l: Vektor) -> Vektor:
        p = self.ursprung
        for i in range(3):
            p = plus(p, mal(self.achsen[i], l[i]))
        return p

    def eckpunkte(self) -> list[Vektor]:
        mx, my, mz = self.masse
        return [self.welt((a, b, c)) for a in (0, mx) for b in (0, my) for c in (0, mz)]

    def mitte(self) -> Vektor:
        return self.welt(mal(self.masse, 0.5))

    def huelle(self, zuschlag: float = 0.0) -> tuple[Vektor, Vektor]:
        """Achsparallele Bounding-Box in Weltkoordinaten, um den Zuschlag vergrössert."""
        ecken = self.eckpunkte()
        lo = tuple(min(p[i] for p in ecken) - zuschlag for i in range(3))
        hi = tuple(max(p[i] for p in ecken) + zuschlag for i in range(3))
        return lo, hi  # type: ignore[return-value]


def huellen_ueberlappen(a: Quader, b: Quader, zuschlag: float) -> bool:
    (alo, ahi), (blo, bhi) = a.huelle(zuschlag), b.huelle(0.0)
    return all(alo[i] <= bhi[i] and blo[i] <= ahi[i] for i in range(3))


def strahl_quader(start: Vektor, ende: Vektor, quader: Quader, radius: float = 0.0) -> Vektor | None:
    """Erster Treffpunkt der Strecke start→ende mit dem Quader (um radius vergrössert), sonst None.

    Liegt der Start im Quader, ist der Start der Treffpunkt. Der Radius entspricht
    näherungsweise dem Strahlzylinder von Cadwork.
    """
    s = quader.lokal(start)
    e = quader.lokal(ende)
    t0, t1 = 0.0, 1.0
    for i in range(3):
        lo, hi = -radius, quader.masse[i] + radius
        d = e[i] - s[i]
        if abs(d) < 1e-12:
            if s[i] < lo or s[i] > hi:
                return None
            continue
        ta, tb = (lo - s[i]) / d, (hi - s[i]) / d
        if ta > tb:
            ta, tb = tb, ta
        t0, t1 = max(t0, ta), min(t1, tb)
        if t0 > t1:
            return None
    return plus(start, mal(minus(ende, start), t0))
