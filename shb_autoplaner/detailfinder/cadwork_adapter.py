"""Detailfinder in Cadwork: Hüllenvolumen lesen, Strahlen in Cadwork werfen, Detailtypen schreiben."""

from __future__ import annotations

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.detailfinder.finder import Ergebnis
from shb_autoplaner.detailfinder.geometrie import Quader, Vektor


def _vektor(p) -> Vektor:
    return (float(p.x), float(p.y), float(p.z))


def lese_quader(element_ids: list[int]) -> list[Quader]:
    """Eckpunkte und Achsen je Element; BTA aus Attribut 901 (Matcher), sonst 13 (BTA-Plugin)."""

    import attribute_controller as ac
    import geometry_controller as gc

    quader = []
    for eid in element_ids:
        ecken = [_vektor(p) for p in gc.get_element_vertices(eid)]
        if not ecken:
            continue
        bta = ac.get_user_attribute(eid, attr.BTA_CODE.nummer).strip() or \
            ac.get_user_attribute(eid, attr.BTA_PLUGIN_NAME.nummer).strip()
        quader.append(Quader.aus_eckpunkten(eid, ecken, _vektor(gc.get_xl(eid)), _vektor(gc.get_zl(eid)),
                                            name=ac.get_name(eid), bta=bta))
    return quader


class CadworkStrahl:
    """Strahlwerfer über element_controller.cast_ray_and_get_element_intersections.

    Trifft die echte Elementgeometrie, also auch Abschrägungen und Ausschnitte.
    """

    def __init__(self):
        import cadwork
        import element_controller as ec

        self._punkt = cadwork.point_3d
        self._ec = ec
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
    import attribute_controller as ac

    for a in (attr.DETAIL_TYP, attr.DETAIL_ID):
        ac.set_user_attribute_name(a.nummer, a.name)


def schreibe(ergebnis: Ergebnis) -> int:
    """Schreibt Detailtypen (910) und Detail-IDs (911) an alle untersuchten Elemente.

    Elemente ohne Detail erhalten leere Werte, damit alte Ergebnisse verschwinden.
    Liefert die Anzahl Elemente mit mindestens einem Detail.
    """

    import attribute_controller as ac

    benenne_attribute()
    je_element = ergebnis.je_element()
    for eid in ergebnis.quader:
        typen, ids = je_element.get(eid, ([], []))
        ac.set_user_attribute([eid], attr.DETAIL_TYP.nummer, ", ".join(typen))
        ac.set_user_attribute([eid], attr.DETAIL_ID.nummer, ", ".join(ids))
    return len(je_element)


def zeige(element_ids: list[int]) -> None:
    """Aktiviert nur die genannten Elemente und zoomt darauf."""

    import element_controller as ec
    import visualization_controller as vc

    vc.set_inactive(list(ec.get_all_identifiable_element_ids()))
    vc.set_active(list(element_ids))
    vc.zoom_active_elements()
