"""Matcher in Cadwork: Hüllenelemente lesen und Zuordnungen als User-Attribute schreiben."""

from __future__ import annotations

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.matcher.logik import HuellElement, Zuordnung


def _vektor(p) -> tuple[float, float, float]:
    return (float(p.x), float(p.y), float(p.z))


def aktive_element_ids() -> list[int]:
    import element_controller as ec

    return list(ec.get_active_identifiable_element_ids())


def lese_elemente(element_ids: list[int]) -> list[HuellElement]:
    """Liest Dicke (Höhe des Volumens), z-Achse, Schwerpunkt, Name, Gruppe und Attribut 13."""

    import attribute_controller as ac
    import geometry_controller as gc

    elemente = []
    for eid in element_ids:
        elemente.append(
            HuellElement(
                element_id=eid,
                dicke_mm=round(float(gc.get_height(eid)), 1),
                normale=_vektor(gc.get_zl(eid)),
                schwerpunkt=_vektor(gc.get_center_of_gravity(eid)),
                name=ac.get_name(eid),
                bta_vorhanden=ac.get_user_attribute(eid, attr.BTA_PLUGIN_NAME.nummer).strip(),
                hinweise=(ac.get_group(eid), ac.get_subgroup(eid)),
            )
        )
    return elemente


def benenne_attribute() -> None:
    import attribute_controller as ac

    for a in (attr.BTA_CODE, attr.BTA_AUSSENSEITE, attr.BTA_SICHERHEIT):
        ac.set_user_attribute_name(a.nummer, a.name)


def schreibe(zuordnungen: list[Zuordnung]) -> int:
    """Schreibt BTA, Aussenseite und Sicherheit. Attribut 13 (BTA-Plugin) nur bei "sicher".

    Liefert die Anzahl Elemente, die einen BTA erhalten haben.
    """

    import attribute_controller as ac

    benenne_attribute()
    anzahl = 0
    for z in zuordnungen:
        ids = [z.element_id]
        ac.set_user_attribute(ids, attr.BTA_SICHERHEIT.nummer, z.sicherheit)
        ac.set_user_attribute(ids, attr.BTA_CODE.nummer, z.bta)
        ac.set_user_attribute(ids, attr.BTA_AUSSENSEITE.nummer, z.aussenseite)
        if z.bta and z.sicherheit == attr.SICHER:
            ac.set_user_attribute(ids, attr.BTA_PLUGIN_NAME.nummer, z.bta)
            anzahl += 1
    return anzahl
