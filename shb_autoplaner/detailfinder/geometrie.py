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
    def aus_eckpunkten(cls, element_id: int, eckpunkte: list[Vektor], xl: Vektor, zl: Vektor, **kw) -> Quader:
        """Umhüllender Quader der Eckpunkte in den Elementachsen (so liefert Cadwork die Geometrie)."""
        x = einheit(xl)
        z = einheit(zl)
        y = einheit(kreuz(z, x))
        achsen = (x, y, z)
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
