import unittest

from shb_autoplaner.bta.excel_reader import aktive_bta_namen, lese_arbeitsmappe, lese_blatt
from shb_autoplaner.bta.model import pruefe

KOPF_NEU = ["Nr", "Sortierung", "Text BTA", "CAD", "Mat.-Typ", "Ausrichtung", "Dicke", "Breite", "Sprungmass",
            "Schicht?", "Dicke eff."]
KOPF_ALT = ["Nr", "Sortierung", "Beschreibung", "Material", "Produkt", "Dicke", "Breite", "Sprungmass",
            "d-relevant", "Dicke eff."]


def blatt(typ: str, kopf: list, schichten: list[list], dicke: str, neigung) -> list[list]:
    """Baut ein BTA-Blatt wie in der Excel-Vorlage (Zeilennummern wie im Original)."""
    zeilen = [["Bauteilaufbau"], [""], [typ], [""], ["Schichtaufbau"], [""], ["aussen/oben"], kopf, [""]]
    zeilen += schichten
    zeilen += [[0] * len(kopf)] * 2  # leere Vorlagezeilen
    zeilen += [["innen/unten"], [""], ["TOTAL"], [""], ["Bauteileigenschaften"], ["", "", "", "", "Wert", "Nachweis"]]
    zeilen += [["Brandschutz", "", "", True, "REI60", "Lignum"], ["Dicke", "", "", True, dicke, ""],
               ["Neigung", "", "", True, neigung, "Wände=90°"]]
    return zeilen


AW_NEU = blatt("Aussenwand", KOPF_NEU, [
    [1, 1, "Fassadenschalung Fi/Ta,\nsichtbar befestigt mit Linsenkopfnägel Inox", "SCH SI", "x", "vertikal", 21, 1000, 1000, True, 21],
    [2, 2, "Lattenrost", "FI/TA C24", "x", "horizontal", 30, 60, 600, True, 30],
    [3, 3, "Wärmedämmung Zellulosefaser", "ZLF", "x", "vertikal", 280, 540, 600, True, 280],
    [3, 4, "Konstruktionsholz", "LAM", "x", "vertikal", 280, 60, 600, False, 0],
    [4, 5, "Gipsfaserplatte", "GFP", "x", "vertikal", 15, 1000, 1000, True, 15],
], "346mm", 90)

DACH_ALT = blatt("Dach", KOPF_ALT, [
    [1, 1, "Dreischichtplatte Fichte", "DSP SI", "DSP 27", 27, 1000, 1, True, 27],
    [2, 2, "Konstruktionsholz", "LAM", "LAM 200", 200, 100, 0.6, True, 200],
], "227mm", 21)


class TestBlatt(unittest.TestCase):
    def test_neue_vorlage(self):
        a = lese_blatt("AW EG", AW_NEU)
        self.assertEqual((a.code, a.kategorie, a.gesamtdicke_mm, a.neigung_grad), ("AW EG", "aussenwand", 346, 90))
        self.assertEqual(len(a.schichten), 5)
        erste = a.schichten[0]
        self.assertEqual(erste.material, "Fassadenschalung Fi/Ta")
        self.assertEqual(erste.bemerkung, "sichtbar befestigt mit Linsenkopfnägel Inox")
        self.assertEqual((erste.cad_material, erste.dicke_eff_mm, erste.funktion), ("SCH SI", 21, "bekleidung"))
        holz = a.schichten[3]
        self.assertEqual((holz.ebene, holz.pos, holz.hauptschicht, holz.funktion), (3, 4, False, "tragend"))
        self.assertEqual(a.summe_ebenen_mm(), 346)
        self.assertEqual(a.warnungen, [])

    def test_alte_vorlage_andere_spaltennamen(self):
        a = lese_blatt("Dach", DACH_ALT)
        self.assertEqual((a.kategorie, a.gesamtdicke_mm, a.neigung_grad), ("dach", 227, 21))
        self.assertEqual([s.material for s in a.schichten], ["Dreischichtplatte Fichte", "Konstruktionsholz"])

    def test_summe_passt_nicht(self):
        zeilen = [list(r) for r in AW_NEU]
        for r in zeilen:
            if r and r[0] == "Dicke":
                r[4] = "400mm"
        a = lese_blatt("AW EG", zeilen)
        self.assertTrue(any("Summe der Schichten" in w for w in a.warnungen))

    def test_blatt_ohne_kopfzeile(self):
        self.assertIsNone(lese_blatt("Grundlagen", [["Materialliste"], ["x"]]))


class TestUebersicht(unittest.TestCase):
    def test_uebersicht_nur_aktive(self):
        uebersicht = [[""] * 12 for _ in range(30)]
        uebersicht[2][2], uebersicht[2][10] = "AW EG", True
        uebersicht[3][2], uebersicht[3][10] = "Dach", False
        self.assertEqual(aktive_bta_namen({"Übersicht": uebersicht}), ["AW EG"])

    def test_projektdaten(self):
        z = [[""] * 4 for _ in range(32)]
        z[6][2], z[7][2], z[30][2] = "AW 121", "Dach", "Vorlage"
        self.assertEqual(aktive_bta_namen({"Projektdaten": z}), ["AW 121", "Dach"])

    def test_hauptseite(self):
        z = [["Projektdaten"]] + [[""]] * 6 + [["Dach"], ["AW EG"], [""], ["nicht mehr"]]
        self.assertEqual(aktive_bta_namen({"Hauptseite": z}), ["Dach", "AW EG"])

    def test_ohne_uebersicht_alle_blaetter_mit_kopfzeile(self):
        namen = aktive_bta_namen({"AW EG": AW_NEU, "Vorlage": AW_NEU, "Grundlagen": [["x"]]})
        self.assertEqual(namen, ["AW EG"])

    def test_arbeitsmappe(self):
        mappe = {"Hauptseite": [[""]] * 7 + [["AW EG"], ["Dach"], ["Fehlt"]], "AW EG": AW_NEU, "Dach": DACH_ALT}
        katalog = lese_arbeitsmappe(mappe, {"typ": "bta_excel"})
        self.assertEqual([a.code for a in katalog.aufbauten], ["AW EG", "Dach", "Fehlt"])
        fehler = pruefe(katalog)
        self.assertEqual(fehler, ["Fehlt: keine Schichten"])
        self.assertIn("kein Blatt", katalog.aufbauten[2].warnungen[0])


if __name__ == "__main__":
    unittest.main()
