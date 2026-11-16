"""Prüft, ob die laufende Cadwork-Version alle Funktionen hat, die der Autoplaner braucht.

In cwapi3d 32 (Cadwork SP 2025) sind alle vorhanden; der Check schützt vor
älteren oder abweichenden Installationen.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass

# (Modul, Funktion, wofür)
BENOETIGT: tuple[tuple[str, str, str], ...] = (
    ("element_controller", "cast_ray_and_get_element_intersections", "Detailfinder: Raycasting mit Toleranz"),
    ("geometry_controller", "get_element_vertices", "Detailfinder: Eckpunkte der Hüllenvolumen"),
    ("visualization_controller", "set_active", "Detailfinder: Details im Modell zeigen"),
    ("geometry_controller", "get_xl", "Matcher: Elementachsen"),
    ("geometry_controller", "get_zl", "Matcher: Elementachsen"),
    ("attribute_controller", "set_user_attribute", "Matcher: BTA ins Modell schreiben"),
    ("attribute_controller", "get_user_attribute", "Matcher: BTA lesen"),
)


@dataclass(frozen=True)
class Pruefpunkt:
    modul: str
    funktion: str
    zweck: str
    vorhanden: bool


def pruefe_api(importer=importlib.import_module) -> list[Pruefpunkt]:
    """Liefert für jede benötigte Funktion, ob sie in der Cadwork-API vorhanden ist."""

    module: dict[str, object | None] = {}
    ergebnis = []
    for modul, funktion, zweck in BENOETIGT:
        if modul not in module:
            try:
                module[modul] = importer(modul)
            except ImportError:
                module[modul] = None
        mod = module[modul]
        vorhanden = mod is not None and callable(getattr(mod, funktion, None))
        ergebnis.append(Pruefpunkt(modul, funktion, zweck, vorhanden))
    return ergebnis


def fehlende(punkte: list[Pruefpunkt]) -> list[Pruefpunkt]:
    return [p for p in punkte if not p.vorhanden]
