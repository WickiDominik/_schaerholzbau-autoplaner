"""Ablauf durch alle drei Schritte des Hauptfensters mit nachgebauter Cadwork-API.

Braucht tkinter und eine Anzeige; ohne beides wird der Test übersprungen.
"""

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shb_autoplaner.bta.suche import finde_bta_excel, startordner
from shb_autoplaner.tests.unit.test_detailfinder import haus
from shb_autoplaner.tests.unit.test_detailfinder_cadwork import FakeCadwork

try:
    import tkinter as tk

    _root = tk.Tk()
    _root.destroy()
    HAT_ANZEIGE = True
except Exception:  # kein tkinter oder keine Anzeige (CI)
    HAT_ANZEIGE = False


class TestExcelSuche(unittest.TestCase):
    def test_findet_bta_excel_im_projektordner(self):
        with tempfile.TemporaryDirectory() as tmp:
            projekt = Path(tmp) / "26.0095 Test"
            (projekt / "Plan").mkdir(parents=True)
            (projekt / "BTA" / "alt").mkdir(parents=True)
            (projekt / "BTA" / "BTA_26.0095.xlsm").write_bytes(b"")
            (projekt / "BTA" / "~$BTA_26.0095.xlsm").write_bytes(b"")
            (projekt / "BTA" / "alt" / "Bauteilaufbauten.xlsx").write_bytes(b"")
            (projekt / "Plan" / "Kosten.xlsx").write_bytes(b"")
            modell = projekt / "Plan" / "26.0095.3d"
            ordner = startordner(str(modell))
            self.assertEqual(ordner, [projekt / "Plan", projekt])
            namen = sorted(p.name for p in finde_bta_excel(ordner))
            self.assertEqual(namen, ["BTA_26.0095.xlsm", "Bauteilaufbauten.xlsx"])
            self.assertEqual(finde_bta_excel(ordner, max_tiefe=1), [projekt / "BTA" / "BTA_26.0095.xlsm"])

    def test_ohne_modell(self):
        self.assertEqual(startordner(""), [])
        self.assertEqual(finde_bta_excel([Path("/gibt/es/nicht")]), [])


@unittest.skipUnless(HAT_ANZEIGE, "tkinter oder Anzeige fehlt")
class TestHauptfenster(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        os.environ["APPDATA"] = self.tmp
        projekt = Path(self.tmp) / "26.0095 Test"
        (projekt / "Plan").mkdir(parents=True)
        self.excel = projekt / "BTA_26.0095.xlsm"
        self.excel.write_bytes(b"")
        self.fake = FakeCadwork(haus())
        f = self.fake
        f.ac.get_group = lambda eid: ""
        f.ac.get_subgroup = lambda eid: ""
        f.gc.get_height = lambda eid: f.quader[eid].dicke
        f.gc.get_center_of_gravity = lambda eid: f.punkt(*f.quader[eid].mitte())
        f.uc.get_project_number = lambda: "26.0095"
        f.uc.get_project_name = lambda: "Test"
        f.uc.get_3d_file_path = lambda: str(projekt / "Plan" / "26.0095.3d")
        f.uc.get_3d_hwnd = lambda: 0
        f.__enter__()

    def tearDown(self):
        self.fake.__exit__(None, None, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ablauf(self):
        from shb_autoplaner.tests.unit.test_matcher import KATALOG
        from shb_autoplaner.ui import hauptfenster

        with mock.patch("shb_autoplaner.ui.schritt_bta.lese_excel", return_value=KATALOG), \
                mock.patch.object(hauptfenster, "frage", return_value=True):
            f = hauptfenster.Hauptfenster()
            try:
                bta, zuordnen, details = f.schritte
                bta.suche_im_projekt()
                self.assertEqual(bta.pfad.get(), str(self.excel))
                bta.laden()
                self.assertTrue(bta.fertig())
                f.naechster()
                self.assertEqual(f.aktuell, 1)
                zuordnen.zuordnen()
                self.assertEqual(len(zuordnen.tv.get_children()), 9)
                zuordnen.schreiben()
                self.assertTrue(zuordnen.fertig())
                f.naechster()
                details.suchen()
                self.assertEqual(len(f.sitzung.ergebnis.linien), 12)
                details.schreiben()
                self.assertTrue(details.fertig())
                self.assertIn("✓", f.schritt_knoepfe[2].cget("text"))
            finally:
                f.schliessen()
        gespeichert = (Path(self.tmp) / "schaerholzbau" / "autoplaner.json").read_text(encoding="utf-8")
        self.assertIn("26.0095", gespeichert)


if __name__ == "__main__":
    unittest.main()
