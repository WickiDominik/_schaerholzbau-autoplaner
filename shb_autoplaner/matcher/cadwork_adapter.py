"""Matcher in Cadwork: Hüllenelemente lesen und Zuordnungen als User-Attribute schreiben."""

from __future__ import annotations

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common.cadwork import api
from shb_autoplaner.matcher.logik import HuellElement, Zuordnung


def _vektor(p) -> tuple[float, float, float]:
    return (float(p.x), float(p.y), float(p.z))


def lese_elemente(element_ids: list[int]) -> list[HuellElement]:
    """Liest Dicke (Höhe des Volumens), z-Achse, Schwerpunkt, Name, Gruppe und Attribut 13."""

    c = api()
    ac, gc = c.ac, c.gc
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
                art=huellen_art(ac, eid),
            )
        )
    return elemente


def huellen_art(ac, eid: int) -> str:
    """"wand", "decke" oder "dach", wenn das Element eine Cadwork-Hülle ist (nur Hüllen tragen einen MLC)."""
    try:
        typ = ac.get_element_type(eid)
        for art, pruefung in (("wand", "is_wall"), ("decke", "is_floor"), ("dach", "is_roof")):
            if getattr(typ, pruefung)():
                return art
    except Exception:
        pass
    return ""


def bta_im_modell(element_ids: list[int]) -> dict[int, str]:
    """BTA je Element aus Attribut 901 (Autoplaner), sonst 13 (BTA-Plugin); nur Elemente mit BTA."""
    ac = api().ac
    ergebnis = {}
    for eid in element_ids:
        bta = ac.get_user_attribute(eid, attr.BTA_CODE.nummer).strip() or \
            ac.get_user_attribute(eid, attr.BTA_PLUGIN_NAME.nummer).strip()
        if bta:
            ergebnis[eid] = bta
    return ergebnis


def schwerpunkte(element_ids: list[int], hoechstens: int = 2000) -> list[tuple[float, float, float]]:
    """Schwerpunkte für die Gebäudemitte; bei grossen Modellen eine gleichmässige Auswahl."""
    gc = api().gc
    schritt = max(1, len(element_ids) // hoechstens)
    return [_vektor(gc.get_center_of_gravity(eid)) for eid in element_ids[::schritt]]


def entferne(element_ids: list[int]) -> None:
    """Löscht BTA (13, 901), Aussenseite und Zuordnung an den Elementen. Ein gesetzter MLC bleibt."""
    ac = api().ac
    for nr in (attr.BTA_PLUGIN_NAME.nummer, attr.BTA_CODE.nummer, attr.BTA_AUSSENSEITE.nummer,
               attr.BTA_SICHERHEIT.nummer):
        ac.set_user_attribute(list(element_ids), nr, "")


def benenne_attribute() -> None:
    ac = api().ac
    for a in (attr.BTA_CODE, attr.BTA_AUSSENSEITE, attr.BTA_SICHERHEIT):
        ac.set_user_attribute_name(a.nummer, a.name)


def schreibe(zuordnungen: list[Zuordnung]) -> int:
    """Schreibt BTA, Aussenseite und Sicherheit. Attribut 13 (BTA-Plugin) nur bei "sicher".

    Liefert die Anzahl Elemente, die einen BTA erhalten haben.
    """

    ac = api().ac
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
