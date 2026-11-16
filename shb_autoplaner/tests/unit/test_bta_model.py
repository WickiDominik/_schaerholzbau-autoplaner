import tempfile
import unittest
from pathlib import Path

from shb_autoplaner.bta.model import Bauteilaufbau, BtaKatalog, Schicht, pruefe


def beispiel() -> BtaKatalog:
    return BtaKatalog(
        aufbauten=[
            Bauteilaufbau(
                bta_nr="BTA AW 01",
                code="AW 1.1",
                bezeichnung="Aussenwand AW 1.1",
                kategorie="aussenwand",
                gesamtdicke_mm=335,
                schichten=[
                    Schicht(1, 1, "Gipsfaserplatte", 15, "beplankung"),
                    Schicht(2, 2, "Konstruktionsholz", 320, "tragend"),
                    Schicht(3, 2, "Wärmedämmung Mineralwolle", 320, "daemmung"),
                ],
            )
        ],
        quelle={"typ": "test"},
    )


class TestModell(unittest.TestCase):
    def test_speichern_und_laden(self):
        katalog = beispiel()
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "bta.json"
            katalog.speichern(pfad)
            geladen = BtaKatalog.laden(pfad)
        self.assertEqual(geladen.to_dict(), katalog.to_dict())
        self.assertEqual(geladen.aufbauten[0].reihenfolge, "aussen_nach_innen")

    def test_gueltig(self):
        self.assertEqual(pruefe(beispiel()), [])

    def test_fehler_werden_gemeldet(self):
        katalog = beispiel()
        a = katalog.aufbauten[0]
        a.kategorie = "wand"
        a.schichten[0].funktion = "irgendwas"
        a.gesamtdicke_mm = 400
        katalog.aufbauten.append(beispiel().aufbauten[0])
        fehler = " | ".join(pruefe(katalog))
        for teil in ("unbekannte Kategorie", "unbekannte Funktion", "Summe der Ebenen", "doppelt"):
            self.assertIn(teil, fehler)

    def test_finde_ueber_code_oder_nummer(self):
        katalog = beispiel()
        self.assertIs(katalog.finde("AW 1.1"), katalog.finde("BTA AW 01"))
        self.assertIsNone(katalog.finde("AW 2.1"))


if __name__ == "__main__":
    unittest.main()
