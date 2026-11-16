import sys
import types
import unittest

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.detailfinder import cadwork_adapter as cad
from shb_autoplaner.detailfinder.finder import finde_details
from shb_autoplaner.tests.unit.test_detailfinder import haus

try:
    import tkinter  # noqa: F401

    HAT_TK = True
except ImportError:
    HAT_TK = False


class Punkt:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


class Treffer:
    def __init__(self, daten):
        self.daten = daten

    def get_hit_element_ids(self):
        return list(self.daten)

    def get_hit_vertices_by_element(self, eid):
        return self.daten[eid]


class FakeCadwork:
    def __init__(self, quader):
        self.quader = {q.element_id: q for q in quader}
        self.attribute: dict[tuple[int, int], str] = {(30, 13): "DE 1"}
        self.namen: dict[int, str] = {}
        self.aktiv: set[int] = set(self.quader)
        self.strahlen = []
        ac = types.ModuleType("attribute_controller")
        ac.get_name = lambda eid: self.quader[eid].name
        ac.get_user_attribute = lambda eid, nr: self.attribute.get((eid, nr), "")
        ac.set_user_attribute = lambda ids, nr, wert: [self.attribute.__setitem__((i, nr), wert) for i in ids]
        ac.set_user_attribute_name = lambda nr, name: self.namen.__setitem__(nr, name)
        gc = types.ModuleType("geometry_controller")
        gc.get_element_vertices = lambda eid: [Punkt(*p) for p in self.quader[eid].eckpunkte()]
        gc.get_xl = lambda eid: Punkt(*self.quader[eid].achsen[0])
        gc.get_zl = lambda eid: Punkt(*self.quader[eid].achsen[2])
        ec = types.ModuleType("element_controller")
        ec.get_all_identifiable_element_ids = lambda: list(self.quader)
        ec.cast_ray_and_get_element_intersections = self._strahl
        vc = types.ModuleType("visualization_controller")
        vc.set_inactive = lambda ids: self.aktiv.difference_update(ids)
        vc.set_active = lambda ids: self.aktiv.update(ids)
        vc.zoom_active_elements = lambda: None
        cw = types.ModuleType("cadwork")
        cw.point_3d = Punkt
        self.module = {"attribute_controller": ac, "geometry_controller": gc, "element_controller": ec,
                       "visualization_controller": vc, "cadwork": cw}

    def _strahl(self, ids, start, ende, radius):
        from shb_autoplaner.detailfinder.kontakte import QuaderStrahl

        self.strahlen.append(radius)
        roh = QuaderStrahl(list(self.quader.values()))((start.x, start.y, start.z), (ende.x, ende.y, ende.z),
                                                      radius, ids)
        return Treffer({eid: [Punkt(*p) for p in pts] for eid, pts in roh.items()})

    def __enter__(self):
        self.alt = {k: sys.modules.get(k) for k in self.module}
        sys.modules.update(self.module)
        return self

    def __exit__(self, *exc):
        for k, v in self.alt.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


class TestAdapter(unittest.TestCase):
    def setUp(self):
        self.vorlage = haus()

    def test_lese_quader_bta_aus_901_sonst_13(self):
        with FakeCadwork(self.vorlage) as fake:
            fake.attribute[(11, attr.BTA_CODE.nummer)] = "AW 1"
            quader = {q.element_id: q for q in cad.lese_quader([11, 12, 30])}
        self.assertEqual((quader[11].bta, quader[12].bta, quader[30].bta), ("AW 1", "", "DE 1"))
        self.assertAlmostEqual(quader[11].dicke, 300)
        self.assertEqual(quader[30].name, "DE")

    def test_ganzer_ablauf_mit_cadwork_strahlen(self):
        with FakeCadwork(self.vorlage) as fake:
            quader = cad.lese_quader(list(fake.quader))
            strahl = cad.CadworkStrahl()
            erg = finde_details(quader, strahl)
            anzahl = cad.schreibe(erg)
        self.assertEqual((len(erg.linien), len(erg.punkte)), (12, 4))
        self.assertEqual(strahl.anzahl, len(fake.strahlen))
        self.assertEqual(anzahl, 9)
        self.assertEqual(fake.namen[attr.DETAIL_TYP.nummer], attr.DETAIL_TYP.name)
        self.assertEqual(len(fake.attribute[(30, attr.DETAIL_ID.nummer)].split(", ")), 8)

    def test_schreiben_leert_elemente_ohne_detail(self):
        with FakeCadwork(self.vorlage) as fake:
            fake.attribute[(11, attr.DETAIL_TYP.nummer)] = "alt"
            erg = finde_details(cad.lese_quader([11, 22]))
            cad.schreibe(erg)
        self.assertEqual(fake.attribute[(11, attr.DETAIL_TYP.nummer)], "")

    def test_zeige(self):
        with FakeCadwork(self.vorlage) as fake:
            cad.zeige([11, 30])
        self.assertEqual(fake.aktiv, {11, 30})


@unittest.skipUnless(HAT_TK, "tkinter fehlt")
class TestFensterImport(unittest.TestCase):
    def test_import(self):
        from shb_autoplaner.detailfinder import fenster

        self.assertTrue(callable(fenster.zeige_detailfinder))


if __name__ == "__main__":
    unittest.main()
