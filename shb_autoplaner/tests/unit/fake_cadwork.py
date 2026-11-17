"""Nachgebaute Cadwork-API für Tests.

Wie in Cadwork 2026 liefern Funktionen mit point_3d-Rückgabe nur dann ein
Ergebnis, wenn vorher ``import cadwork`` lief; sonst kommt derselbe Fehler wie
in Cadwork ("Unregistered type : point_3d").
"""

from __future__ import annotations

import importlib.abc
import importlib.util
import sys
import types


class Punkt:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


CONTROLLER = ("attribute_controller", "element_controller", "geometry_controller", "utility_controller",
              "visualization_controller")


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
    """Unterklassen füllen ``self.ac``, ``self.ec``, ``self.gc``, ``self.vc``, ``self.uc``."""

    def __init__(self):
        self.cadwork_geladen = False
        self.cw = types.ModuleType("cadwork")
        self.cw.point_3d = Punkt
        for name in CONTROLLER:
            setattr(self, name.split("_")[0][:1] + "c", types.ModuleType(name))

    def punkt(self, x, y, z) -> Punkt:
        if not self.cadwork_geladen:
            raise TypeError("Unable to convert function return value to a Python type! "
                            "(Unregistered type : point_3d)")
        return Punkt(x, y, z)

    def __enter__(self):
        module = {"attribute_controller": self.ac, "element_controller": self.ec, "geometry_controller": self.gc,
                  "utility_controller": self.uc, "visualization_controller": self.vc}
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
