import types
import unittest

from shb_autoplaner.bta.model import Bauteilaufbau, Schicht
from shb_autoplaner.mlc import cadwork_adapter as mlc_cad
from shb_autoplaner.mlc.logik import COVERING, LATHING, PANEL, STRUCTURE, cover_typ, mlc_schichten
from shb_autoplaner.tests.unit.fake_cadwork import FakeCadworkBasis, FakeMlc


def s(pos, ebene, material, dicke, funktion, eff=None, cad="", haupt=True):
    return Schicht(pos, ebene, material, dicke, funktion, dicke_eff_mm=eff, cad_material=cad, hauptschicht=haupt)


AW = Bauteilaufbau("1", "AW EG", "Aussenwand EG", "aussenwand", 453, [
    s(1, 1, "Fassadenschalung vertikal Tanne", 21, "bekleidung", 21, "SCH SI"),
    s(2, 2, "Lattenrost horizontal", 30, "lattung", 30, "LAM"),
    s(3, 3, "Weichfaserplatte", 40, "beplankung", 40, "HFP"),
    s(4, 4, "Wärmedämmung Zellulosefaser", 260, "daemmung", 260, "ZLF"),
    s(5, 4, "Konstruktionsholz", 260, "tragend", 0, "LAM", haupt=False),
    s(6, 5, "Dreischichtplatte Fichte", 1, "luftdicht", 18, "DSP SI"),
    s(7, 5, "Konstruktionsholz", 30, "tragend", 29, "LAM", haupt=False),
    s(8, 6, "Gipskartonplatte", 12.5, "bekleidung", 12.5, "GKP"),
], neigung_grad=90)
DECKE = Bauteilaufbau("2", "Decke EG", "Decke", "decke", 180, [s(1, 1, "Dreischichtplatte", 180, "luftdicht", 180,
                                                                 "DSP SI")], neigung_grad=0)


class TestLogik(unittest.TestCase):
    def test_eine_mlc_schicht_pro_ebene(self):
        schichten = mlc_schichten(AW)
        self.assertEqual([x.typ for x in schichten], [COVERING, LATHING, PANEL, STRUCTURE, STRUCTURE, PANEL])
        self.assertEqual(sum(x.dicke_mm for x in schichten), 21 + 30 + 40 + 260 + 47 + 12.5)
        tragwerk = schichten[3]
        self.assertEqual((tragwerk.name, tragwerk.material, tragwerk.dicke_mm),
                         ("Wärmedämmung Zellulosefaser / Konstruktionsholz", "LAM", 260))
        self.assertEqual(schichten[4].dicke_mm, 47)

    def test_ohne_wirksame_dicke_zaehlt_die_groesste(self):
        aufbau = Bauteilaufbau("3", "X", "", "aussenwand", 200, [
            s(1, 1, "Dämmung", 200, "daemmung"), s(2, 1, "Konstruktionsholz", 200, "tragend")])
        (schicht,) = mlc_schichten(aufbau)
        self.assertEqual((schicht.typ, schicht.dicke_mm), (STRUCTURE, 200))

    def test_innenseitige_bekleidung_ist_platte(self):
        self.assertEqual(mlc_schichten(AW)[-1].typ, PANEL)

    def test_cover_typ(self):
        self.assertEqual(cover_typ(AW, "wand"), "framedWall")
        self.assertEqual(cover_typ(DECKE, "decke"), "solidFloor")
        self.assertIsNone(cover_typ(AW, ""))
        bsp = Bauteilaufbau("4", "DE BSP", "", "decke", 200, [s(1, 1, "Brettsperrholz 5-schichtig", 200, "tragend")])
        self.assertEqual(cover_typ(bsp, "decke"), "solidFloor")


class TestCadwork(unittest.TestCase):
    def test_enum_namen_snake_und_camel_case(self):
        snake = types.SimpleNamespace(framed_wall=0, solid_floor=6)
        camel = types.SimpleNamespace(framedWall=0, solidFloor=6)
        for enum in (snake, camel):
            self.assertEqual(mlc_cad.enum_wert(enum, "framedWall"), 0)
            self.assertEqual(mlc_cad.enum_wert(enum, "solidFloor"), 6)
        with self.assertRaisesRegex(AttributeError, "framed_wall"):
            mlc_cad.enum_wert(snake, "logWall")

    def test_anlegen_setzen_und_nachfuehren(self):
        fake = FakeCadworkBasis()
        mlc = FakeMlc(fake, vorgabeschichten=1)
        with fake:
            b1 = mlc_cad.setze_mlc({1: "wand", 2: "wand", 3: ""}, AW)
            b2 = mlc_cad.setze_mlc({4: "wand"}, AW)
        self.assertEqual((b1.gesetzt, b1.keine_huelle, b1.sets), (2, [3], {"framedWall": "AW EG"}))
        self.assertEqual(len(mlc.sets), 1)  # beim zweiten Mal nachgeführt statt neu
        (set_id,) = mlc.sets
        self.assertEqual(mlc.an_element, {1: set_id, 2: set_id, 4: set_id})
        schichten = mlc.sets[set_id]["schichten"]
        self.assertEqual(len(schichten), 6)
        self.assertEqual(schichten[0][1:], ["Fassadenschalung vertikal Tanne", mlc.materialien["SCH SI"], 21.0])
        self.assertEqual(schichten[3][0], 1)  # structure
        self.assertIn("GKP", mlc.materialien)
        self.assertEqual(b2.hinweise, [])
        # Hüllen auf Rahmenbauwand umgestellt, sonst nimmt Cadwork den MLC nicht an
        self.assertEqual(mlc.huellentyp, {1: "framedWall", 2: "framedWall", 4: "framedWall"})
        self.assertEqual((b1.umgestellt, b2.umgestellt), (2, 1))

    def test_bereits_passender_huellentyp_bleibt(self):
        fake = FakeCadworkBasis()
        mlc = FakeMlc(fake)
        mlc.huellentyp[1] = "framedWall"
        with fake:
            bericht = mlc_cad.setze_mlc({1: "wand"}, AW)
        self.assertEqual((bericht.gesetzt, bericht.umgestellt), (1, 0))

    def test_nicht_uebernommener_mlc_wird_gemeldet(self):
        fake = FakeCadworkBasis()
        FakeMlc(fake)
        fake.mlc.set_element_multi_layer_set = lambda eid, i: None  # Cadwork ignoriert den Aufruf
        with fake:
            bericht = mlc_cad.setze_mlc({1: "wand"}, AW)
        self.assertEqual((bericht.gesetzt, bericht.nicht_uebernommen), (0, [1]))
        self.assertTrue(any("nicht" in h for h in bericht.hinweise))

    def test_anderer_aufbau_mit_gleichem_namen_gibt_neuen_mlc(self):
        fake = FakeCadworkBasis()
        mlc = FakeMlc(fake)
        with fake:
            mlc_cad.setze_mlc({1: "wand"}, AW)
            kurz = Bauteilaufbau("1", "AW EG", "", "aussenwand", 351, AW.schichten[:5])
            bericht = mlc_cad.setze_mlc({2: "wand"}, kurz)
        self.assertEqual(bericht.sets, {"framedWall": "AW EG (2)"})
        self.assertEqual(len(mlc.sets), 2)

    def test_decke_und_wand_getrennt(self):
        fake = FakeCadworkBasis()
        mlc = FakeMlc(fake)
        with fake:
            mlc_cad.setze_mlc({1: "decke"}, DECKE)
        (eintrag,) = mlc.sets.values()
        self.assertEqual(eintrag["typ"], FakeMlc.COVER_TYPES.index("solidFloor"))


if __name__ == "__main__":
    unittest.main()
