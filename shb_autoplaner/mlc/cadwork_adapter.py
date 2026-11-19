"""MLC in Cadwork anlegen oder nachführen und an Hüllen setzen.

Ein MLC heisst wie der BTA (z.B. "AW EG") und gehört zu einem Cadwork-Typ
(framedWall, solidFloor …). Gibt es ihn schon mit gleich vielen Schichten,
werden Name, Typ, Material und Dicke der Schichten nachgeführt; sonst wird
ein neuer angelegt ("AW EG (2)" …), weil Cadwork 32 keine Schichten löschen kann.
Fehlende Materialien legt der Adapter mit dem Namen aus dem BTA-Excel an.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from shb_autoplaner.bta.model import Bauteilaufbau
from shb_autoplaner.common.cadwork import api
from shb_autoplaner.mlc.logik import MlcSchicht, cover_typ, mlc_name, mlc_schichten


@dataclass
class MlcBericht:
    gesetzt: int = 0
    keine_huelle: list[int] = field(default_factory=list)  # Elemente ohne Wand/Decke/Dach-Typ
    sets: dict[str, str] = field(default_factory=dict)  # Cadwork-Typ -> Name des MLC
    hinweise: list[str] = field(default_factory=list)


def _material_id(c, name: str) -> int:
    mid = c.mc.get_material_id(name)
    if not mid or int(mid) < 0:
        mid = c.mc.create_material(name)
    return mid


def _schreibe_schicht(c, set_id, index: int, schicht: MlcSchicht) -> None:
    c.mlc.set_layer_type(set_id, index, getattr(c.cw.multi_layer_type, schicht.typ))
    c.mlc.set_layer_name(set_id, index, schicht.name)
    c.mlc.set_layer_material(set_id, index, _material_id(c, schicht.material))
    c.mlc.set_layer_thickness(set_id, index, float(schicht.dicke_mm))


def finde_oder_erstelle(c, name: str, typ: str, schichten: list[MlcSchicht], bericht: MlcBericht):
    cover_type = getattr(c.cw.multi_layer_cover_type, typ)
    vorhanden = {c.mlc.get_multi_layer_set_name(s): s for s in c.mlc.get_multi_layer_sets_for_cover_type(cover_type)}
    kandidat, n = name, 1
    while kandidat in vorhanden:
        set_id = vorhanden[kandidat]
        if c.mlc.get_layer_count(set_id) == len(schichten):
            for i, s in enumerate(schichten):
                _schreibe_schicht(c, set_id, i, s)
            return set_id, kandidat
        n += 1
        kandidat = f"{name} ({n})"
    set_id = c.mlc.create_multi_layer_by_cover_type(kandidat, cover_type)
    vorgabe = c.mlc.get_layer_count(set_id)
    for i, s in enumerate(schichten):
        if i < vorgabe:
            _schreibe_schicht(c, set_id, i, s)
        else:
            c.mlc.add_layer(set_id, getattr(c.cw.multi_layer_type, s.typ), s.name, _material_id(c, s.material),
                            float(s.dicke_mm))
    if vorgabe > len(schichten):
        bericht.hinweise.append(f"MLC '{kandidat}': Cadwork hat {vorgabe - len(schichten)} Vorgabeschicht(en) "
                                "angelegt, die von Hand zu löschen sind.")
    return set_id, kandidat


def setze_mlc(arten: dict[int, str], aufbau: Bauteilaufbau) -> MlcBericht:
    """Setzt den MLC des BTA an alle Hüllen; arten = Element-ID -> "wand" / "decke" / "dach" / ""."""
    c = api()
    bericht = MlcBericht()
    schichten = mlc_schichten(aufbau)
    if not schichten:
        bericht.hinweise.append(f"BTA '{aufbau.code}' hat keine Schichten mit Dicke, kein MLC gesetzt.")
        return bericht
    sets: dict[str, int] = {}
    for eid, art in arten.items():
        typ = cover_typ(aufbau, art)
        if typ is None:
            bericht.keine_huelle.append(eid)
            continue
        if typ not in sets:
            sets[typ], bericht.sets[typ] = finde_oder_erstelle(c, mlc_name(aufbau), typ, schichten, bericht)
        c.mlc.set_element_multi_layer_set(eid, sets[typ])
        bericht.gesetzt += 1
    return bericht
