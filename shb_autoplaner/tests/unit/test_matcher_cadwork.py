import sys
import types
import unittest

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.matcher import cadwork_adapter as cad
from shb_autoplaner.matcher.logik import HuellElement, Zuordnung, setze_von_hand
from shb_autoplaner.tests.unit.test_matcher import KATALOG


class Punkt:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


class FakeCadwork:
    """Ersetzt attribute_/geometry_controller für die Tests."""

    def __init__(self):
        self.attribute: dict[tuple[int, int], str] = {(2, 13): "AW OG"}
        self.namen: dict[int, str] = {}
        ac = types.ModuleType("attribute_controller")
        ac.get_name = lambda eid: f"Element {eid}"
        ac.get_group = lambda eid: "Hülle"
        ac.get_subgroup = lambda eid: ""
        ac.get_user_attribute = lambda eid, nr: self.attribute.get((eid, nr), "")
        ac.set_user_attribute = lambda ids, nr, wert: [self.attribute.__setitem__((i, nr), wert) for i in ids]
        ac.set_user_attribute_name = lambda nr, name: self.namen.__setitem__(nr, name)
        gc = types.ModuleType("geometry_controller")
        gc.get_height = lambda eid: 453.0
        gc.get_zl = lambda eid: Punkt(1, 0, 0)
        gc.get_center_of_gravity = lambda eid: Punkt(eid * 1000.0, 0, 0)
        self.module = {"attribute_controller": ac, "geometry_controller": gc}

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


try:
    import tkinter  # noqa: F401
    HAT_TK = True
except ImportError:  # in manchen Python-Builds fehlt tkinter
    HAT_TK = False


@unittest.skipUnless(HAT_TK, "tkinter nicht installiert")
class TestFensterImport(unittest.TestCase):
    def test_fenster_laesst_sich_laden(self):
        from shb_autoplaner.matcher import fenster

        self.assertTrue(callable(fenster.zeige_matcher))
