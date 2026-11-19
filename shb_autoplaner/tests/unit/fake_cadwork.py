"""Nachgebaute Cadwork-API für Tests.

Wie in Cadwork 2026 liefern Funktionen mit point_3d-Rückgabe nur dann ein
Ergebnis, wenn vorher ``import cadwork`` lief; sonst kommt derselbe Fehler wie
in Cadwork ("Unregistered type : point_3d").
"""

from __future__ import annotations

import importlib.abc
import importlib.util
import re
import sys
import types


class Punkt:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


CONTROLLER = {"ac": "attribute_controller", "ec": "element_controller", "gc": "geometry_controller",
              "mc": "material_controller", "mlc": "multi_layer_cover_controller", "uc": "utility_controller",
              "vc": "visualization_controller"}


class _CadworkFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, fake):
        self.fake = fake

    def find_spec(self, name, path=None, target=None):
        return importlib.util.spec_from_loader(name, self) if name == "cadwork" else None

    def create_module(self, spec):
        self.fake.cadwork_geladen = True
        return self.fake.cw

    def exec_module(self, module):
        pass


class FakeCadworkBasis:
    """Unterklassen füllen ``self.ac``, ``self.ec``, ``self.gc``, ``self.mc``, ``self.mlc``, ``self.uc``, ``self.vc``."""

    def __init__(self):
        self.cadwork_geladen = False
        self.cw = types.ModuleType("cadwork")
        self.cw.point_3d = Punkt
        for kurz, name in CONTROLLER.items():
            setattr(self, kurz, types.ModuleType(name))

    def punkt(self, x, y, z) -> Punkt:
        if not self.cadwork_geladen:
            raise TypeError("Unable to convert function return value to a Python type! "
                            "(Unregistered type : point_3d)")
        return Punkt(x, y, z)

    def __enter__(self):
        module = {name: getattr(self, kurz) for kurz, name in CONTROLLER.items()}
        self.alt = {k: sys.modules.get(k) for k in (*module, "cadwork")}
        sys.modules.pop("cadwork", None)
        sys.modules.update(module)
        self.finder = _CadworkFinder(self)
        sys.meta_path.insert(0, self.finder)
        return self

    def __exit__(self, *exc):
        sys.meta_path.remove(self.finder)
        for k, v in self.alt.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class FakeElementTyp:
    def __init__(self, art: str):
        self.art = art

    def is_wall(self):
        return self.art == "wand"

    def is_floor(self):
        return self.art == "decke"

    def is_roof(self):
        return self.art == "dach"


class FakeMlc:
    """Merkt sich Mehrschichtaufbauten, Materialien und welche Hülle welchen MLC trägt."""

    COVER_TYPES = ("framedWall", "solidWall", "logWall", "framedRoof", "solidRoof", "framedFloor", "solidFloor")
    LAYER_TYPES = ("undefined", "structure", "panel", "lathing", "air", "covering")

    def __init__(self, fake: FakeCadworkBasis, vorgabeschichten: int = 0):
        self.sets: dict[int, dict] = {}
        self.materialien: dict[str, int] = {"LAM": 1}
        self.an_element: dict[int, int] = {}
        self.vorgabeschichten = vorgabeschichten
        # Wie Cadwork 2026: Enum-Namen in snake_case (framed_wall), nicht wie in der Doku (framedWall)
        fake.cw.multi_layer_cover_type = types.SimpleNamespace(
            **{re.sub(r"(?<!^)([A-Z])", r"_\1", n).lower(): i for i, n in enumerate(self.COVER_TYPES)})
        fake.cw.multi_layer_type = types.SimpleNamespace(**{n: i for i, n in enumerate(self.LAYER_TYPES)})
        m, mc = fake.mlc, fake.mc
        m.get_multi_layer_sets_for_cover_type = lambda t: [i for i, s in self.sets.items() if s["typ"] == t]
        m.get_multi_layer_set_name = lambda i: self.sets[i]["name"]
        m.get_layer_count = lambda i: len(self.sets[i]["schichten"])
        m.create_multi_layer_by_cover_type = self._neu
        m.add_layer = lambda i, typ, name, mat, d: self.sets[i]["schichten"].append([typ, name, mat, d])
        m.set_layer_type = lambda i, n, v: self._setze(i, n, 0, v)
        m.set_layer_name = lambda i, n, v: self._setze(i, n, 1, v)
        m.set_layer_material = lambda i, n, v: self._setze(i, n, 2, v)
        m.set_layer_thickness = lambda i, n, v: self._setze(i, n, 3, v)
        m.set_element_multi_layer_set = lambda eid, i: self.an_element.__setitem__(eid, i)
        m.get_element_multi_layer_set = lambda eid: self.an_element.get(eid, 0)
        self.huellentyp: dict[int, str] = {}
        for typ, (pruefen, setzen) in {
            "framedWall": ("is_framed_wall", "set_framed_wall"), "solidWall": ("is_solid_wall", "set_solid_wall"),
            "framedFloor": ("is_framed_floor", "set_framed_floor"),
            "solidFloor": ("is_solid_floor", "set_solid_floor"),
            "framedRoof": ("is_framed_roof", "set_framed_roof"), "solidRoof": ("is_solid_roof", "set_solid_roof"),
        }.items():
            setattr(fake.ac, pruefen, lambda eid, t=typ: self.huellentyp.get(eid) == t)
            setattr(fake.ac, setzen, lambda ids, t=typ: self.huellentyp.update({i: t for i in ids}))
        mc.get_material_id = lambda name: self.materialien.get(name, 0)
        mc.create_material = self._material

    def _neu(self, name, typ):
        i = len(self.sets) + 100
        self.sets[i] = {"name": name, "typ": typ,
                        "schichten": [[0, "Vorgabe", 0, 100.0] for _ in range(self.vorgabeschichten)]}
        return i

    def _setze(self, i, n, feld, wert):
        self.sets[i]["schichten"][n][feld] = wert

    def _material(self, name):
        self.materialien[name] = len(self.materialien) + 1
        return self.materialien[name]
