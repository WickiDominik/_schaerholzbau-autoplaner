import json
import unittest
from pathlib import Path

from shb_autoplaner.bta import model

SCHEMA = Path(model.__file__).parent / "schema" / "bta.schema.json"


class TestSchema(unittest.TestCase):
    """Schema-Datei und Python-Modell müssen dieselben Werte kennen."""

    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
        cls.aufbau = cls.schema["properties"]["aufbauten"]["items"]

    def test_version(self):
        self.assertEqual(self.schema["properties"]["schema_version"]["const"], model.SCHEMA_VERSION)

    def test_kategorien(self):
        self.assertEqual(tuple(self.aufbau["properties"]["kategorie"]["enum"]), model.KATEGORIEN)

    def test_funktionen(self):
        schicht = self.aufbau["properties"]["schichten"]["items"]
        self.assertEqual(tuple(schicht["properties"]["funktion"]["enum"]), model.FUNKTIONEN)

    def test_reihenfolge(self):
        self.assertEqual(set(self.aufbau["properties"]["reihenfolge"]["enum"]), set(model.REIHENFOLGE.values()))

    def test_felder_wie_modell(self):
        beispiel = model.BtaKatalog(
            aufbauten=[model.Bauteilaufbau("BTA AW 01", "AW 1.1", "x", "aussenwand", 15, [model.Schicht(1, 1, "x", 15)])]
        ).to_dict()["aufbauten"][0]
        self.assertTrue(set(self.aufbau["required"]) <= set(beispiel))
        schicht = self.aufbau["properties"]["schichten"]["items"]
        self.assertTrue(set(schicht["required"]) <= set(beispiel["schichten"][0]))


if __name__ == "__main__":
    unittest.main()
