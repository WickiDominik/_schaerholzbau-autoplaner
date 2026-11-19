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
from shb_autoplaner.tests.unit.fake_cadwork import FakeElementTyp, FakeMlc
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
        f.ec.get_visible_identifiable_element_ids = lambda: list(f.quader)
        f.ac.get_element_type = lambda eid: FakeElementTyp("decke" if eid == 30 else "wand")
        self.mlc = FakeMlc(f)
        f.__enter__()

    def tearDown(self):
        self.fake.__exit__(None, None, None)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_ablauf(self):
        from shb_autoplaner.bta.model import Bauteilaufbau, BtaKatalog
        from shb_autoplaner.tests.unit.test_mlc import s as schicht
        from shb_autoplaner.ui import hauptfenster

        katalog = BtaKatalog(aufbauten=[
            Bauteilaufbau("1", "AW 1", "", "aussenwand", 300, [
                schicht(1, 1, "Weichfaserplatte", 60, "beplankung", 60, "HFP"),
                schicht(2, 2, "Dämmung", 240, "daemmung", 240, "ZLF"),
                schicht(3, 2, "Konstruktionsholz", 240, "tragend", 0, "LAM", haupt=False)], neigung_grad=90),
            Bauteilaufbau("2", "DE 1", "", "decke", 300, [schicht(1, 1, "Brettsperrholz", 300, "tragend", 300,
                                                                    "BSP")], neigung_grad=0),
        ])
        with mock.patch("shb_autoplaner.ui.schritt_bta.lese_excel", return_value=katalog), \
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
                self.assertEqual(zuordnen.tv.get_children(), ("AW 1", "DE 1"))
                self.assertEqual(len(zuordnen.tv_mlc.get_children()), 2)  # MLC-Vorschau von AW 1

                # eine Zeile pro BTA: aktive Hüllen zuweisen
                self.fake.aktiv = {11, 12}
                zuordnen.tv.selection_set("AW 1")
                f.root.update()
                zuordnen.zuweisen()
                self.assertEqual(self.fake.attribute[(11, 13)], "AW 1")
                self.assertEqual(zuordnen.tv.set("AW 1", "huellen"), "2")
                (set_id,) = self.mlc.sets
                self.assertEqual(self.mlc.sets[set_id]["name"], "AW 1")
                self.assertEqual(self.mlc.an_element, {11: set_id, 12: set_id})
                self.assertTrue(zuordnen.fertig())

                # Zuweisung entfernen
                self.fake.aktiv = {12}
                zuordnen.entfernen()
                self.assertEqual(zuordnen.tv.set("AW 1", "huellen"), "1")

                # automatisch vorschlagen und sichere übernehmen
                self.fake.aktiv = set(self.fake.quader)
                with mock.patch("shb_autoplaner.ui.schritt_zuordnen.VorschlagDialog") as dialog:
                    zuordnen.vorschlagen()
                elemente, vorschlaege = dialog.call_args.args[1:]
                zuordnen.uebernehme_vorschlaege(elemente, [z for z in vorschlaege if z.bta])
                self.assertEqual(zuordnen.tv.set("DE 1", "huellen"), "1")
                self.assertEqual(self.fake.attribute[(30, 13)], "DE 1")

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
