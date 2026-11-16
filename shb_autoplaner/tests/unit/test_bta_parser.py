import unittest
from pathlib import Path

from shb_autoplaner.bta.model import pruefe
from shb_autoplaner.bta.pdf_parser import funktion_fuer, lese_seite, lese_seiten

FIXTURE = Path(__file__).parent / "fixtures" / "bauteilkatalog_seiten.txt"


def seiten() -> list[str]:
    return FIXTURE.read_text(encoding="utf-8").split("<<<SEITE>>>")


class TestKatalog(unittest.TestCase):
    """Text des Bauteilkatalogs aus dem Hackathon-Projekt (Projektname entfernt)."""

    @classmethod
    def setUpClass(cls):
        cls.katalog = lese_seiten(seiten())

    def test_findet_vier_aufbauten_und_ueberspringt_deckblatt_legende_detail(self):
        self.assertEqual([a.schluessel for a in self.katalog.aufbauten], ["AW 1.1", "IW 3.1", "BTA DE 01", "DA 9.1"])

    def test_gesamtdicken(self):
        self.assertEqual([a.gesamtdicke_mm for a in self.katalog.aufbauten], [503, 175, 417, 546])

    def test_summe_der_ebenen_stimmt_mit_gesamtaufbau(self):
        for a in self.katalog.aufbauten:
            self.assertEqual(a.summe_ebenen_mm(), a.gesamtdicke_mm, a.schluessel)

    def test_katalog_ist_gueltig(self):
        self.assertEqual(pruefe(self.katalog), [])

    def test_aussenwand_schichten(self):
        aw = self.katalog.finde("AW 1.1")
        self.assertEqual(aw.kategorie, "aussenwand")
        self.assertEqual(aw.reihenfolge, "aussen_nach_innen")
        self.assertEqual(aw.bta_nr, "BTA AW 01")
        self.assertEqual(len(aw.schichten), 10)
        erste = aw.schichten[0]
        self.assertEqual((erste.material, erste.dicke_mm), ("Fassadenschalung vertikal Tanne", 21))
        self.assertEqual(erste.bemerkung, "sichtbar befestigt mit Linsenkopfnägel Inox")
        fassadenbahn = aw.schichten[3]
        self.assertEqual((fassadenbahn.material, fassadenbahn.dicke_mm), ("Fassadenbahn", None))

    def test_staender_und_daemmung_in_derselben_ebene(self):
        aw = self.katalog.finde("AW 1.1")
        holz, daemmung = aw.schichten[5], aw.schichten[6]
        self.assertEqual((holz.funktion, daemmung.funktion), ("tragend", "daemmung"))
        self.assertEqual(holz.ebene, daemmung.ebene)

    def test_decke_ohne_code_wird_ueber_bta_nummer_gefunden(self):
        de = self.katalog.finde("BTA DE 01")
        self.assertEqual(de.code, "")
        self.assertEqual(de.kategorie, "decke")
        self.assertEqual(de.bezeichnung, "Geschossdecke über EG")
        self.assertTrue(any("Kein Code" in w for w in de.warnungen))

    def test_tippfehler_bra_im_plankopf(self):
        da = self.katalog.finde("DA 9.1")
        self.assertEqual(da.bta_nr, "BTA DA 01")
        self.assertTrue(any("BRA DA 01" in w for w in da.warnungen))

    def test_dicke_mit_leerzeichen(self):
        iw = self.katalog.finde("IW 3.1")
        self.assertEqual(iw.schichten[0].dicke_mm, 25)


class TestEinzelfaelle(unittest.TestCase):
    def test_seite_ohne_gesamtaufbau(self):
        self.assertIsNone(lese_seite("Legende\nBrettschichtholz"))

    def test_summe_passt_nicht(self):
        text = "Bauteilaufbau\n-\nKonstruktionsholz\n100mm\n-\nGipsfaserplatte\n15mm\nGesamtaufbau\n120mm\nAussenwand AW 9.9"
        aufbau = lese_seite(text)
        self.assertTrue(any("passt nicht" in w for w in aufbau.warnungen))

    def test_funktionen(self):
        faelle = {
            "Gipskarton 2 x 12.5mm gespachtelt und gestrichen": "bekleidung",
            "Unterlagsboden Anhydrit": "schuettung",
            "Zementestrich": "schuettung",
            "Metallständerwand mit 40mm Dämmung": "installation",
            "Hohlraumdämmung Mineralfaser": "daemmung",
            "Hohlraum": "hohlraum",
            "OSB / Luftdichtigskeitschicht": "luftdicht",
            "Dreischichtplatte Fichte, statisch verleimt": "tragend",
            "Spundschalung": "beplankung",
            "Fassadenschalung vertikal Tanne": "bekleidung",
            "Akustikvlies": "sonstige",
        }
        for material, erwartet in faelle.items():
            self.assertEqual(funktion_fuer(material), erwartet, material)


if __name__ == "__main__":
    unittest.main()
