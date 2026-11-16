import types
import unittest

from shb_autoplaner.cadwork_api.api_check import BENOETIGT, fehlende, pruefe_api


def _fake_importer(fehlend: set[str]):
    def importer(name):
        if name == "geometry_controller" and "ganzes_modul" in fehlend:
            raise ImportError(name)
        mod = types.SimpleNamespace()
        for modul, funktion, _ in BENOETIGT:
            if modul == name and funktion not in fehlend:
                setattr(mod, funktion, lambda *a: None)
        return mod

    return importer


class TestApiCheck(unittest.TestCase):
    def test_alles_vorhanden(self):
        punkte = pruefe_api(_fake_importer(set()))
        self.assertEqual(len(punkte), len(BENOETIGT))
        self.assertEqual(fehlende(punkte), [])

    def test_fehlende_funktion(self):
        punkte = pruefe_api(_fake_importer({"cast_ray_and_get_element_intersections"}))
        self.assertEqual([p.funktion for p in fehlende(punkte)], ["cast_ray_and_get_element_intersections"])

    def test_fehlendes_modul(self):
        punkte = pruefe_api(_fake_importer({"ganzes_modul"}))
        self.assertTrue(all(not p.vorhanden for p in punkte if p.modul == "geometry_controller"))

    def test_ohne_cadwork(self):
        # Ausserhalb von Cadwork gibt es die Module nicht: alles fehlt, aber kein Absturz.
        punkte = pruefe_api()
        self.assertEqual(len(fehlende(punkte)), len(BENOETIGT))

    def test_startfenster_text(self):
        from shb_autoplaner.app import main

        text = main._api_text()
        self.assertIn("fehlen", text)
        self.assertIn("cast_ray_and_get_element_intersections", text)


if __name__ == "__main__":
    unittest.main()
