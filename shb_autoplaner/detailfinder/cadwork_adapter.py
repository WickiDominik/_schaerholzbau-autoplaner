"""Detailfinder in Cadwork: Hüllenvolumen lesen, Strahlen in Cadwork werfen, Detailtypen schreiben."""

from __future__ import annotations

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common.cadwork import api
from shb_autoplaner.detailfinder.finder import Ergebnis
from shb_autoplaner.detailfinder.geometrie import Quader, Vektor


def _vektor(p) -> Vektor:
    return (float(p.x), float(p.y), float(p.z))


def _achse(funktion, eid: int) -> Vektor | None:
    """Elementachse oder None; Hüllen liefern teils einen Nullvektor, dann zählen die Eckpunkte."""
    try:
        return _vektor(funktion(eid))
    except Exception:
        return None


def lese_quader(element_ids: list[int]) -> list[Quader]:
    """Eckpunkte und Achsen je Element; BTA aus Attribut 901 (Matcher), sonst 13 (BTA-Plugin)."""

    c = api()
    ac, gc = c.ac, c.gc
    quader = []
    for eid in element_ids:
        ecken = [_vektor(p) for p in gc.get_element_vertices(eid)]
        if not ecken:
            continue
        bta = ac.get_user_attribute(eid, attr.BTA_CODE.nummer).strip() or \
            ac.get_user_attribute(eid, attr.BTA_PLUGIN_NAME.nummer).strip()
        quader.append(Quader.aus_eckpunkten(eid, ecken, _achse(gc.get_xl, eid), _achse(gc.get_zl, eid),
                                            name=ac.get_name(eid), bta=bta))
    return quader


class CadworkStrahl:
    """Strahlwerfer über element_controller.cast_ray_and_get_element_intersections.

    Trifft die echte Elementgeometrie, also auch Abschrägungen und Ausschnitte.
    """

    def __init__(self):
        c = api()
        self._punkt = c.cw.point_3d
        self._ec = c.ec
        self.anzahl = 0

    def __call__(self, start: Vektor, ende: Vektor, radius: float, ids: list[int]) -> dict[int, list[Vektor]]:
        self.anzahl += 1
        ergebnis = self._ec.cast_ray_and_get_element_intersections(
            list(ids), self._punkt(*start), self._punkt(*ende), float(radius))
        treffer = {}
        for eid in ergebnis.get_hit_element_ids():
            punkte = [_vektor(p) for p in ergebnis.get_hit_vertices_by_element(eid)]
            if punkte:
                treffer[int(eid)] = punkte
        return treffer


def benenne_attribute() -> None:
    ac = api().ac
    for a in (attr.DETAIL_TYP, attr.DETAIL_ID):
        ac.set_user_attribute_name(a.nummer, a.name)


def schreibe(ergebnis: Ergebnis) -> int:
    """Schreibt Detailtypen (910) und Detail-IDs (911) an alle untersuchten Elemente.

    Elemente ohne Detail erhalten leere Werte, damit alte Ergebnisse verschwinden.
    Liefert die Anzahl Elemente mit mindestens einem Detail.
    """

    ac = api().ac
    benenne_attribute()
    je_element = ergebnis.je_element()
    for eid in ergebnis.quader:
        typen, ids = je_element.get(eid, ([], []))
        ac.set_user_attribute([eid], attr.DETAIL_TYP.nummer, ", ".join(typen))
        ac.set_user_attribute([eid], attr.DETAIL_ID.nummer, ", ".join(ids))
    return len(je_element)

