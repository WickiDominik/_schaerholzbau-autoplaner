"""Zugriff auf die Cadwork-API an einer Stelle.

Wichtig: Das Modul ``cadwork`` muss geladen sein, bevor eine Funktion einen
``point_3d`` zurückgibt. Sonst bricht Cadwork 2026 (Python 3.14) mit
"TypeError: Unregistered type : point_3d" ab, z.B. bei
geometry_controller.get_element_vertices. Deshalb holen alle Adapter die
Controller über :func:`api`.
"""

from __future__ import annotations

import os
from types import SimpleNamespace

NUR_AKTIVE = "aktive"
NUR_SICHTBARE = "sichtbare"
ALLE = "alle"
FILTER_TEXTE = (
    (NUR_AKTIVE, "Nur aktive Elemente"),
    (NUR_SICHTBARE, "Nur sichtbare Elemente"),
    (ALLE, "Alle Elemente"),
)


def api() -> SimpleNamespace:
    """Die Cadwork-Controller; lädt vorher ``cadwork``, damit point_3d registriert ist."""

    import cadwork  # noqa: F401  (registriert point_3d & Co.)
    import attribute_controller
    import element_controller
    import geometry_controller
    import material_controller
    import multi_layer_cover_controller
    import utility_controller
    import visualization_controller

    return SimpleNamespace(cw=cadwork, ac=attribute_controller, ec=element_controller, gc=geometry_controller,
                           mc=material_controller, mlc=multi_layer_cover_controller, uc=utility_controller,
                           vc=visualization_controller)


def element_ids(auswahl: str = NUR_AKTIVE) -> list[int]:
    ec = api().ec
    if auswahl == NUR_AKTIVE:
        return list(ec.get_active_identifiable_element_ids())
    if auswahl == NUR_SICHTBARE:
        return list(ec.get_visible_identifiable_element_ids())
    return list(ec.get_all_identifiable_element_ids())


def zeige(ids: list[int]) -> None:
    """Aktiviert nur die genannten Elemente und zoomt darauf."""
    c = api()
    c.vc.set_inactive(list(c.ec.get_all_identifiable_element_ids()))
    c.vc.set_active(list(ids))
    c.vc.zoom_active_elements()


def _text(funktion) -> str:
    try:
        return str(funktion() or "") if callable(funktion) else ""
    except Exception:
        return ""


def _pfad(text: str) -> str:
    return os.path.normpath(text) if text else ""


def dokument() -> dict[str, str]:
    """Projektnummer, Projektname und Pfad der offenen .3d-Datei (leer, wenn nicht verfügbar)."""
    try:
        uc = api().uc
    except ImportError:
        return {"nummer": "", "name": "", "pfad": ""}
    return {
        "nummer": _text(getattr(uc, "get_project_number", None)),
        "name": _text(getattr(uc, "get_project_name", None)),
        "pfad": _pfad(_text(getattr(uc, "get_3d_file_path", None))),
    }


def fenster_handle() -> int | None:
    try:
        return int(api().uc.get_3d_hwnd())
    except Exception:
        return None
