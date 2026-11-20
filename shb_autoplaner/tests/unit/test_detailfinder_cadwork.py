import os
import types
import unittest

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common import cadwork as cw
from shb_autoplaner.detailfinder import cadwork_adapter as cad
from shb_autoplaner.detailfinder.finder import finde_details
from shb_autoplaner.tests.unit.fake_cadwork import FakeCadworkBasis, Punkt
from shb_autoplaner.tests.unit.test_detailfinder import haus


class Treffer:
    def __init__(self, daten):
        self.daten = daten

    def get_hit_element_ids(self):
        return list(self.daten)

    def get_hit_vertices_by_element(self, eid):
        return self.daten[eid]


class FakeCadwork(FakeCadworkBasis):
    def __init__(self, quader):
        super().__init__()
        self.quader = {q.element_id: q for q in quader}
        self.attribute: dict[tuple[int, int], str] = {(30, 13): "DE 1"}
        self.namen: dict[int, str] = {}
        self.aktiv: set[int] = set(self.quader)
        self.strahlen = []
        ac, gc, ec, vc = self.ac, self.gc, self.ec, self.vc
        ac.get_name = lambda eid: self.quader[eid].name
        ac.get_user_attribute = lambda eid, nr: self.attribute.get((eid, nr), "")
        ac.set_user_attribute = lambda ids, nr, wert: [self.attribute.__setitem__((i, nr), wert) for i in ids]
        ac.set_user_attribute_name = lambda nr, name: self.namen.__setitem__(nr, name)
        gc.get_element_vertices = lambda eid: [self.punkt(*p) for p in self.quader[eid].eckpunkte()]
        gc.get_xl = lambda eid: self.punkt(*self.quader[eid].achsen[0])
        gc.get_zl = lambda eid: self.punkt(*self.quader[eid].achsen[2])
        ec.get_all_identifiable_element_ids = lambda: list(self.quader)
        ec.get_active_identifiable_element_ids = lambda: sorted(self.aktiv)
        ec.cast_ray_and_get_element_intersections = self._strahl
        vc.set_inactive = lambda ids: self.aktiv.difference_update(ids)
        vc.set_active = lambda ids: self.aktiv.update(ids)
        vc.zoom_active_elements = lambda: None

    def _strahl(self, ids, start, ende, radius):
        from shb_autoplaner.detailfinder.kontakte import QuaderStrahl

        self.strahlen.append(radius)
        roh = QuaderStrahl(list(self.quader.values()))((start.x, start.y, start.z), (ende.x, ende.y, ende.z),
                                                      radius, ids)
        return Treffer({eid: [Punkt(*p) for p in pts] for eid, pts in roh.items()})


class TestAdapter(unittest.TestCase):
    def setUp(self):
        self.vorlage = haus()

    def test_ohne_import_cadwork_kommt_der_fehler_aus_cadwork_2026(self):
        with FakeCadwork(self.vorlage) as fake:
            with self.assertRaisesRegex(TypeError, "Unregistered type"):
                fake.gc.get_element_vertices(11)
            cad.lese_quader([11])  # der Adapter lädt cadwork vorher
            self.assertTrue(fake.cadwork_geladen)

    def test_element_ids_nach_filter(self):
        with FakeCadwork(self.vorlage) as fake:
            fake.aktiv = {11, 12}
            fake.ec.get_visible_identifiable_element_ids = lambda: [11, 12, 13]
            self.assertEqual(cw.element_ids(cw.NUR_AKTIVE), [11, 12])
            self.assertEqual(cw.element_ids(cw.NUR_SICHTBARE), [11, 12, 13])
            self.assertEqual(len(cw.element_ids(cw.ALLE)), 9)

    def test_dokument(self):
        with FakeCadwork(self.vorlage) as fake:
            fake.uc.get_project_number = lambda: "26.0095"
            fake.uc.get_project_name = lambda: "Neubau MFH"
            fake.uc.get_3d_file_path = lambda: "W:/Projekte/26.0095/Plan/26.0095 APL.3d"
            self.assertEqual(cw.dokument(), {"nummer": "26.0095", "name": "Neubau MFH",
                                             "pfad": os.path.normpath("W:/Projekte/26.0095/Plan/26.0095 APL.3d")})

    def test_lese_quader_bta_aus_901_sonst_13(self):
        with FakeCadwork(self.vorlage) as fake:
            fake.attribute[(11, attr.BTA_CODE.nummer)] = "AW 1"
            quader = {q.element_id: q for q in cad.lese_quader([11, 12, 30])}
        self.assertEqual((quader[11].bta, quader[12].bta, quader[30].bta), ("AW 1", "", "DE 1"))
        self.assertAlmostEqual(quader[11].dicke, 300)
        self.assertEqual(quader[30].name, "DE")

    def test_linien_flaechen_und_ohne_bta_werden_uebersprungen(self):
        from shb_autoplaner.detailfinder.geometrie import Quader

        flach = Quader(90, (0.0, 0.0, 0.0), ((1.0, 0, 0), (0, 1.0, 0), (0, 0, 1.0)), (5000.0, 5000.0, 0.0), "Schnitt")
        with FakeCadwork(self.vorlage + [flach]) as fake:
            fake.quader[91] = self.vorlage[0]  # Linie mit Eckpunkten, am Typ erkannt
            fake.ac.get_element_type = lambda eid: types.SimpleNamespace(is_line=lambda: eid == 91,
                                                                         is_surface=lambda: False)
            fake.attribute[(11, attr.BTA_CODE.nummer)] = "AW 1"
            bericht = cad.Lesebericht()
            alle = cad.lese_quader([11, 12, 30, 90, 91], bericht=bericht)
            self.assertEqual([q.element_id for q in alle], [11, 12, 30])
            self.assertEqual((bericht.gelesen, bericht.ohne_volumen, bericht.ohne_bta), (3, 2, 0))
            bericht = cad.Lesebericht()
            mit_bta = cad.lese_quader([11, 12, 30, 90, 91], nur_mit_bta=True, bericht=bericht)
        self.assertEqual([q.element_id for q in mit_bta], [11, 30])
        self.assertEqual(bericht.ohne_bta, 3)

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
            cw.zeige([11, 30])
        self.assertEqual(fake.aktiv, {11, 30})


if __name__ == "__main__":
    unittest.main()
