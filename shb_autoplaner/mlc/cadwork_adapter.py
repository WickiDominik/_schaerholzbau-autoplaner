"""MLC in Cadwork anlegen oder nachführen und an Hüllen setzen.

Ein MLC heisst wie der BTA (z.B. "AW EG") und gehört zu einem Cadwork-Typ
(framedWall, solidFloor …). Gibt es ihn schon mit gleich vielen Schichten,
werden Name, Typ, Material und Dicke der Schichten nachgeführt; sonst wird
ein neuer angelegt ("AW EG (2)" …), weil Cadwork 32 keine Schichten löschen kann.
Fehlende Materialien legt der Adapter mit dem Namen aus dem BTA-Excel an.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from shb_autoplaner.bta.model import Bauteilaufbau
from shb_autoplaner.common.cadwork import api
from shb_autoplaner.mlc.logik import MlcSchicht, cover_typ, mlc_name, mlc_schichten


@dataclass
class MlcBericht:
    gesetzt: int = 0
    keine_huelle: list[int] = field(default_factory=list)  # Elemente ohne Wand/Decke/Dach-Typ
    sets: dict[str, str] = field(default_factory=dict)  # Cadwork-Typ -> Name des MLC
    umgestellt: int = 0  # Hüllen, deren Cadwork-Typ (Rahmenbau/Massiv) angepasst wurde
    nicht_uebernommen: list[int] = field(default_factory=list)  # Cadwork hat den MLC nicht angenommen
    hinweise: list[str] = field(default_factory=list)


# Cadwork nimmt einen MLC nur an, wenn die Hülle denselben Typ hat (Rahmenbauwand, Massivdecke …).
HUELLEN_TYP = {
    "framedWall": ("is_framed_wall", "set_framed_wall"),
    "solidWall": ("is_solid_wall", "set_solid_wall"),
    "framedFloor": ("is_framed_floor", "set_framed_floor"),
    "solidFloor": ("is_solid_floor", "set_solid_floor"),
    "framedRoof": ("is_framed_roof", "set_framed_roof"),
    "solidRoof": ("is_solid_roof", "set_solid_roof"),
}


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)([A-Z])", r"_\1", name).lower()


def enum_wert(enum, name: str):
    """Enum-Wert unter dem internen Namen ("framedWall") oder Cadworks snake_case ("framed_wall").

    Die cwapi3d-Doku schreibt camelCase, Cadwork 2026 heisst framed_wall; beides wird gefunden.
    """
    for kandidat in (name, _snake(name), name.lower(), name.upper(), _snake(name).upper()):
        if hasattr(enum, kandidat):
            return getattr(enum, kandidat)
    vorhanden = [n for n in dir(enum) if not n.startswith("_")]
    raise AttributeError(f"Cadwork kennt den Typ '{name}' nicht (vorhanden: {', '.join(vorhanden)})")


def _schichttyp(c, name: str):
    return enum_wert(c.cw.multi_layer_type, name)


def _mit_typ(funktion, *argumente):
    """Ruft eine MLC-Funktion mit dem Enum auf; will Cadwork eine Zahl, mit dessen Wert."""
    try:
        return funktion(*argumente)
    except TypeError:
        umgewandelt = [int(a.value) if hasattr(a, "value") else a for a in argumente]
        return funktion(*umgewandelt)


def _material_id(c, name: str) -> int:
    mid = c.mc.get_material_id(name)
    if not mid or int(mid) < 0:
        mid = c.mc.create_material(name)
    return mid


def _schreibe_schicht(c, set_id, index: int, schicht: MlcSchicht) -> None:
    _mit_typ(c.mlc.set_layer_type, set_id, index, _schichttyp(c, schicht.typ))
    c.mlc.set_layer_name(set_id, index, schicht.name)
    c.mlc.set_layer_material(set_id, index, _material_id(c, schicht.material))
    c.mlc.set_layer_thickness(set_id, index, float(schicht.dicke_mm))


def finde_oder_erstelle(c, name: str, typ: str, schichten: list[MlcSchicht], bericht: MlcBericht):
    cover_type = enum_wert(c.cw.multi_layer_cover_type, typ)
    sets = _mit_typ(c.mlc.get_multi_layer_sets_for_cover_type, cover_type)
    vorhanden = {c.mlc.get_multi_layer_set_name(s): s for s in sets}
    kandidat, n = name, 1
    while kandidat in vorhanden:
        set_id = vorhanden[kandidat]
        if c.mlc.get_layer_count(set_id) == len(schichten):
            for i, s in enumerate(schichten):
                _schreibe_schicht(c, set_id, i, s)
            return set_id, kandidat
        n += 1
        kandidat = f"{name} ({n})"
    set_id = _mit_typ(c.mlc.create_multi_layer_by_cover_type, kandidat, cover_type)
    vorgabe = c.mlc.get_layer_count(set_id)
    for i, s in enumerate(schichten):
        if i < vorgabe:
            _schreibe_schicht(c, set_id, i, s)
        else:
            _mit_typ(c.mlc.add_layer, set_id, _schichttyp(c, s.typ), s.name, _material_id(c, s.material),
                     float(s.dicke_mm))
    if vorgabe > len(schichten):
        bericht.hinweise.append(f"MLC '{kandidat}': Cadwork hat {vorgabe - len(schichten)} Vorgabeschicht(en) "
                                "angelegt, die von Hand zu löschen sind.")
    return set_id, kandidat


def _passe_huellentyp_an(c, eid: int, typ: str) -> bool:
    """Stellt die Hülle auf den Typ des MLC um (z.B. Wand -> Rahmenbauwand); True wenn umgestellt."""
    pruefen, setzen = HUELLEN_TYP.get(typ, (None, None))
    if not pruefen or not hasattr(c.ac, setzen):
        return False
    try:
        if getattr(c.ac, pruefen)(eid):
            return False
    except Exception:
        pass
    getattr(c.ac, setzen)([eid])
    return True


def _set_an_element(c, eid: int):
    try:
        return c.mlc.get_element_multi_layer_set(eid)
    except Exception:
        return None


def _neu_zeichnen(c) -> None:
    for name in ("refresh", "update"):
        funktion = getattr(c.vc, name, None)
        if funktion:
            try:
                funktion()
            except Exception:
                pass
            return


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
        if _passe_huellentyp_an(c, eid, typ):
            bericht.umgestellt += 1
        c.mlc.set_element_multi_layer_set(eid, sets[typ])
        gelesen = _set_an_element(c, eid)
        if gelesen is not None and int(gelesen) != int(sets[typ]):
            bericht.nicht_uebernommen.append(eid)
            continue
        bericht.gesetzt += 1
    if bericht.nicht_uebernommen:
        bericht.hinweise.append(f"Cadwork hat den MLC an {len(bericht.nicht_uebernommen)} Hülle(n) nicht "
                                "übernommen (Hüllentyp prüfen).")
    _neu_zeichnen(c)
    return bericht
