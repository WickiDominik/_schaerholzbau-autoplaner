import unittest

from shb_autoplaner.bta.model import Bauteilaufbau, BtaKatalog
from shb_autoplaner.common import attributes as attr
from shb_autoplaner.matcher.logik import HuellElement, lage, neigung_grad, ordne_zu


def bta(code, kategorie, dicke, neigung):
    return Bauteilaufbau(bta_nr="", code=code, bezeichnung=code, kategorie=kategorie, gesamtdicke_mm=dicke,
                         neigung_grad=neigung)


# Auszug aus BTA_MFH Steiger_Kriens.xlsm
KATALOG = BtaKatalog(aufbauten=[
    bta("Dach", "dach", 307, 21),
    bta("Dach quer", "dach", 307, 40),
    bta("AW EG", "aussenwand", 453, 90),
    bta("AW OG", "aussenwand", 348, 90),
    bta("Decke EG", "decke", 180, 0),
    bta("IW OG", "innenwand", 174, 90),
    bta("IW OG B", "innenwand", 174, 90),
])

WAND_X = (1.0, 0.0, 0.0)  # Wand, Dicke in x-Richtung
DECKE = (0.0, 0.0, 1.0)


def dach(grad):
    import math
    r = math.radians(grad)
    return (math.sin(r), 0.0, math.cos(r))


def el(i, dicke, normale, schwerpunkt=(0.0, 0.0, 0.0), **kw):
    return HuellElement(element_id=i, dicke_mm=dicke, normale=normale, schwerpunkt=schwerpunkt, **kw)


class TestLage(unittest.TestCase):
    def test_neigung_und_lage(self):
        self.assertAlmostEqual(neigung_grad(WAND_X), 90)
        self.assertAlmostEqual(neigung_grad(DECKE), 0)
        self.assertAlmostEqual(neigung_grad(dach(21)), 21)
        self.assertAlmostEqual(neigung_grad((0, 0, -1)), 0)  # Normale nach unten: trotzdem Decke
        self.assertEqual([lage(90), lage(87), lage(0), lage(3), lage(21)], ["wand", "wand", "decke", "decke", "dach"])


class TestZuordnung(unittest.TestCase):
    def zuordnung(self, element, katalog=KATALOG):
        return ordne_zu([element], katalog)[0]

    def test_einzige_passende_dicke_ist_sicher(self):
        z = self.zuordnung(el(1, 453, WAND_X))
        self.assertEqual((z.bta, z.sicherheit, z.lage), ("AW EG", attr.SICHER, "wand"))

    def test_toleranz_dicke(self):
        self.assertEqual(self.zuordnung(el(1, 454.5, WAND_X)).bta, "AW EG")
        self.assertEqual(self.zuordnung(el(1, 456, WAND_X)).sicherheit, attr.OFFEN)

    def test_dach_ueber_neigung(self):
        self.assertEqual(self.zuordnung(el(1, 307, dach(21))).bta, "Dach")
        self.assertEqual(self.zuordnung(el(1, 307, dach(40))).bta, "Dach quer")
        self.assertEqual(self.zuordnung(el(1, 307, dach(30))).sicherheit, attr.OFFEN)

    def test_decke(self):
        z = self.zuordnung(el(1, 180, DECKE))
        self.assertEqual((z.bta, z.sicherheit, z.aussenseite), ("Decke EG", attr.SICHER, "+zl"))

    def test_mehrdeutig_wird_vorgeschlagen(self):
        z = self.zuordnung(el(1, 174, WAND_X))
        self.assertEqual(z.sicherheit, attr.VORGESCHLAGEN)
        self.assertEqual(z.kandidaten, ["IW OG", "IW OG B"])

    def test_name_entscheidet_bei_mehrdeutigkeit(self):
        z = self.zuordnung(el(1, 174, WAND_X, name="IW OG B Achse 3"))
        self.assertEqual((z.bta, z.sicherheit), ("IW OG B", attr.SICHER))
        # "IW OG" ist kein ganzes Wort in "IW OG B" -> nur ein Treffer
        z = self.zuordnung(el(1, 174, WAND_X, hinweise=("Gruppe IW OG",)))
        self.assertEqual((z.bta, z.sicherheit), ("IW OG", attr.SICHER))

    def test_name_ohne_passende_dicke(self):
        z = self.zuordnung(el(1, 400, WAND_X, name="AW OG"))
        self.assertEqual((z.bta, z.sicherheit), ("AW OG", attr.VORGESCHLAGEN))
        self.assertIn("Dicke 400", z.grund)

    def test_vorhandenes_attribut_13_bleibt(self):
        z = self.zuordnung(el(1, 999, WAND_X, bta_vorhanden="AW OG"))
        self.assertEqual((z.bta, z.sicherheit, z.grund), ("AW OG", attr.SICHER, "bereits im Modell zugeordnet"))

    def test_unbekanntes_attribut_13(self):
        z = self.zuordnung(el(1, 999, WAND_X, bta_vorhanden="AW 9"))
        self.assertEqual(z.sicherheit, attr.OFFEN)
        self.assertIn("AW 9", z.grund)

    def test_aussenseite_aussenwand_zeigt_von_der_mitte_weg(self):
        elemente = [
            el(1, 453, (1.0, 0, 0), schwerpunkt=(5000.0, 0, 1000)),   # Ostwand, Normale nach aussen
            el(2, 453, (1.0, 0, 0), schwerpunkt=(-5000.0, 0, 1000)),  # Westwand, Normale nach innen
            el(3, 174, (0, 1.0, 0), schwerpunkt=(0.0, 0, 1000)),      # Innenwand
        ]
        z1, z2, z3 = ordne_zu(elemente, KATALOG)
        self.assertEqual((z1.aussenseite, z2.aussenseite, z3.aussenseite), ("+zl", "-zl", ""))

    def test_leere_liste(self):
        self.assertEqual(ordne_zu([], KATALOG), [])


if __name__ == "__main__":
    unittest.main()
