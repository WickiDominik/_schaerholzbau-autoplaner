import unittest

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.matcher import cadwork_adapter as cad
from shb_autoplaner.matcher.logik import HuellElement, Zuordnung, passung, setze_von_hand, weise_zu
from shb_autoplaner.tests.unit.fake_cadwork import FakeCadworkBasis, FakeElementTyp
from shb_autoplaner.tests.unit.test_matcher import KATALOG


class FakeCadwork(FakeCadworkBasis):
    """Ersetzt die Cadwork-Controller für die Tests."""

    def __init__(self):
        super().__init__()
        self.attribute: dict[tuple[int, int], str] = {(2, 13): "AW OG"}
        self.namen: dict[int, str] = {}
        ac, gc = self.ac, self.gc
        ac.get_name = lambda eid: f"Element {eid}"
        ac.get_group = lambda eid: "Hülle"
        ac.get_subgroup = lambda eid: ""
        ac.get_user_attribute = lambda eid, nr: self.attribute.get((eid, nr), "")
        ac.set_user_attribute = lambda ids, nr, wert: [self.attribute.__setitem__((i, nr), wert) for i in ids]
        ac.set_user_attribute_name = lambda nr, name: self.namen.__setitem__(nr, name)
        gc.get_height = lambda eid: 453.0
        gc.get_zl = lambda eid: self.punkt(1, 0, 0)
        gc.get_center_of_gravity = lambda eid: self.punkt(eid * 1000.0, 0, 0)
        ac.get_element_type = lambda eid: FakeElementTyp({1: "wand", 2: "decke"}.get(eid, ""))


class TestAdapter(unittest.TestCase):
    def test_lese_elemente(self):
        with FakeCadwork():
            e1, e2 = cad.lese_elemente([1, 2])
        self.assertEqual((e1.dicke_mm, e1.normale, e1.schwerpunkt), (453.0, (1.0, 0.0, 0.0), (1000.0, 0.0, 0.0)))
        self.assertEqual((e1.name, e1.hinweise, e1.bta_vorhanden), ("Element 1", ("Hülle", ""), ""))
        self.assertEqual(e2.bta_vorhanden, "AW OG")

    def test_schreibe_attribut_13_nur_wenn_sicher(self):
        zuordnungen = [
            Zuordnung(1, "wand", 90, 453, bta="AW EG", sicherheit=attr.SICHER, aussenseite="+zl"),
            Zuordnung(3, "wand", 90, 174, bta="IW OG", sicherheit=attr.VORGESCHLAGEN),
            Zuordnung(4, "wand", 90, 999, sicherheit=attr.OFFEN),
        ]
        with FakeCadwork() as fake:
            anzahl = cad.schreibe(zuordnungen)
        a = fake.attribute
        self.assertEqual(anzahl, 1)
        self.assertEqual((a[(1, 13)], a[(1, 901)], a[(1, 902)], a[(1, 903)]), ("AW EG", "AW EG", "+zl", attr.SICHER))
        self.assertNotIn((3, 13), a)
        self.assertEqual((a[(3, 901)], a[(3, 903)]), ("IW OG", attr.VORGESCHLAGEN))
        self.assertEqual(a[(4, 903)], attr.OFFEN)
        self.assertEqual(fake.namen[901], "BTA")


class TestZuweisen(unittest.TestCase):
    def test_huellen_art_und_bta_im_modell(self):
        with FakeCadwork() as fake:
            e1, e2, e3 = cad.lese_elemente([1, 2, 3])
            fake.attribute[(3, 901)] = "IW OG"
            self.assertEqual(cad.bta_im_modell([1, 2, 3]), {2: "AW OG", 3: "IW OG"})
        self.assertEqual((e1.art, e2.art, e3.art), ("wand", "decke", ""))

    def test_entfernen(self):
        with FakeCadwork() as fake:
            cad.entferne([2])
            self.assertEqual(cad.bta_im_modell([2]), {})
        self.assertEqual(fake.attribute[(2, 13)], "")

    def test_passung(self):
        wand = HuellElement(1, 453, (1.0, 0, 0), (0.0, 0, 0))
        self.assertEqual(passung(wand, KATALOG.finde("AW EG")), "")
        self.assertEqual(passung(wand, KATALOG.finde("AW OG")), "Dicke 453 mm statt 348 mm")
        self.assertTrue(passung(wand, KATALOG.finde("Decke EG")).startswith("Lage wand"))

    def test_weise_zu_und_entfernen(self):
        wand = HuellElement(1, 300, (1.0, 0, 0), (5000.0, 0, 0))
        (z,) = weise_zu([wand], KATALOG.finde("AW EG"), (0.0, 0.0, 0.0))
        self.assertEqual((z.bta, z.sicherheit, z.aussenseite, z.grund), ("AW EG", attr.SICHER, "+zl",
                                                                          "von Hand gesetzt"))
        (leer,) = weise_zu([wand], None, (0.0, 0.0, 0.0))
        self.assertEqual((leer.bta, leer.sicherheit), ("", ""))


class TestVonHand(unittest.TestCase):
    def test_setzen_und_entfernen(self):
        e = HuellElement(1, 174, (1.0, 0, 0), (5000.0, 0, 0))
        z = Zuordnung(1, "wand", 90, 174, bta="IW OG", sicherheit=attr.VORGESCHLAGEN)
        setze_von_hand(z, e, KATALOG.finde("AW EG"), (0.0, 0.0, 0.0))
        self.assertEqual((z.bta, z.sicherheit, z.aussenseite), ("AW EG", attr.SICHER, "+zl"))
        setze_von_hand(z, e, None, (0.0, 0.0, 0.0))
        self.assertEqual((z.bta, z.sicherheit, z.aussenseite), ("", attr.OFFEN, ""))


if __name__ == "__main__":
    unittest.main()

