import math
import json
import tempfile
import unittest
from pathlib import Path

from shb_autoplaner.common.config import Toleranzen
from shb_autoplaner.detailfinder.details import detail_schluessel
from shb_autoplaner.detailfinder.finder import finde_details
from shb_autoplaner.detailfinder.geometrie import Quader, strahl_quader, winkel_grad
from shb_autoplaner.detailfinder.kontakte import QuaderStrahl, finde_kontakte

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


def kiste(eid, lo, hi, xl, zl, name="", bta=""):
    ecken = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return Quader.aus_eckpunkten(eid, ecken, xl, zl, name=name, bta=bta)


def haus(luecke_og=0.0, versatz_og=0.0):
    """Zwei Geschosse, je vier Aussenwände (N/S durchlaufend, O/W dazwischen), Decke auf den EG-Wänden.

    luecke_og: Spalt zwischen Decke und OG-Wänden (ungenaues Modell).
    versatz_og: OG-Wand Nord nach innen versetzt.
    """
    t, h, d = 300.0, 2800.0, 300.0
    L, B = 10000.0, 8000.0
    teile = []
    for geschoss, z0 in (("EG", 0.0), ("OG", h + d + luecke_og)):
        basis = 10 if geschoss == "EG" else 20
        v = versatz_og if geschoss == "OG" else 0.0
        teile += [
            kiste(basis + 1, (0, 0, z0), (L, t, z0 + h), X, (0, -1, 0), f"AW {geschoss} S", "AW 1"),
            kiste(basis + 2, (0, B - t - v, z0), (L, B - v, z0 + h), X, Y, f"AW {geschoss} N", "AW 1"),
            kiste(basis + 3, (0, t, z0), (t, B - t, z0 + h), Y, (-1, 0, 0), f"AW {geschoss} W", "AW 1"),
            kiste(basis + 4, (L - t, t, z0), (L, B - t, z0 + h), Y, X, f"AW {geschoss} O", "AW 1"),
        ]
    teile.append(kiste(30, (0, 0, h), (L, B, h + d), X, Z, "DE", "DE 1"))
    return teile


class TestGeometrie(unittest.TestCase):
    def test_quader_aus_eckpunkten(self):
        q = kiste(1, (0, 0, 0), (10000, 300, 2800), X, (0, -1, 0))
        self.assertEqual(tuple(round(m) for m in q.masse), (10000, 2800, 300))
        self.assertAlmostEqual(q.dicke, 300)
        self.assertEqual(tuple(round(c) for c in q.mitte()), (5000, 150, 1400))

    def test_achsen_aus_eckpunkten_bei_nullvektor(self):
        # Hüllen liefern in Cadwork teils get_zl = (0, 0, 0): Dicke muss aus den Eckpunkten kommen
        q = kiste(1, (0, 0, 0), (5000, 300, 2800), (0, 0, 0), (0, 0, 0))
        self.assertAlmostEqual(q.dicke, 300)
        self.assertAlmostEqual(abs(q.normale[1]), 1.0)
        self.assertAlmostEqual(sorted(q.masse)[2], 5000)

    def test_nur_zl_fehlt(self):
        q = kiste(1, (0, 0, 0), (5000, 300, 2800), X, (0, 0, 0))
        self.assertEqual(q.achsen[0], X)
        self.assertAlmostEqual(q.dicke, 300)

    def test_gedrehte_platte_ohne_achsen(self):
        neigung = math.radians(30)
        ecken = [(x, s * math.cos(neigung) - d * math.sin(neigung), s * math.sin(neigung) + d * math.cos(neigung))
                 for x in (0.0, 4000.0) for s in (0.0, 3000.0) for d in (0.0, 240.0)]
        q = Quader.aus_eckpunkten(1, ecken, None, None)
        self.assertAlmostEqual(q.dicke, 240, places=3)
        self.assertAlmostEqual(winkel_grad(q.normale, Z), 30, places=3)
        self.assertAlmostEqual(q.masse[0] * q.masse[1], 4000 * 3000, places=0)

    def test_strahl(self):
        q = kiste(1, (0, 0, 0), (100, 100, 100), X, Z)
        self.assertEqual(strahl_quader((-50, 50, 50), (50, 50, 50), q), (0.0, 50.0, 50.0))
        self.assertIsNone(strahl_quader((-50, 50, 50), (-10, 50, 50), q))
        self.assertIsNotNone(strahl_quader((-50, 50, 50), (-10, 50, 50), q, radius=10))
        self.assertEqual(strahl_quader((20, 50, 50), (80, 50, 50), q), (20.0, 50.0, 50.0))

    def test_quader_strahl_liefert_ein_und_austritt(self):
        q = kiste(1, (0, 0, 0), (100, 100, 100), X, Z)
        treffer = QuaderStrahl([q])((-50, 50, 50), (150, 50, 50), 0.0, [1])
        self.assertEqual(treffer[1], [(0.0, 50.0, 50.0), (100.0, 50.0, 50.0)])


class TestKontakte(unittest.TestCase):
    def test_wand_auf_decke_ist_linie(self):
        wand = kiste(1, (0, 0, 300), (5000, 200, 3000), X, Y)
        decke = kiste(2, (0, 0, 0), (5000, 4000, 300), X, Z)
        (k,) = finde_kontakte([wand, decke])
        self.assertEqual((k.art, k.elemente), ("linie", (1, 2)))
        self.assertAlmostEqual(k.laenge, 5000, delta=1)
        self.assertAlmostEqual(k.breite, 200, delta=1)
        self.assertLess(winkel_grad(k.richtung, X), 1)
        self.assertAlmostEqual(k.mitte[2], 300, delta=1)

    def test_luecke_innerhalb_toleranz(self):
        wand = kiste(1, (0, 0, 308), (5000, 200, 3000), X, Y)
        decke = kiste(2, (0, 0, 0), (5000, 4000, 300), X, Z)
        (k,) = finde_kontakte([wand, decke])
        self.assertAlmostEqual(k.luecke_max, 8, delta=0.1)
        self.assertAlmostEqual(k.mitte[2], 304, delta=1)

    def test_luecke_ausserhalb_toleranz(self):
        wand = kiste(1, (0, 0, 315), (5000, 200, 3000), X, Y)
        decke = kiste(2, (0, 0, 0), (5000, 4000, 300), X, Z)
        self.assertEqual(finde_kontakte([wand, decke]), [])

    def test_ueberschneidung(self):
        wand = kiste(1, (0, 0, 295), (5000, 200, 3000), X, Y)
        decke = kiste(2, (0, 0, 0), (5000, 4000, 300), X, Z)
        (k,) = finde_kontakte([wand, decke])
        self.assertAlmostEqual(k.luecke_max, -5, delta=0.1)

    def test_nur_kantenberuehrung_ist_kein_kontakt(self):
        a = kiste(1, (0, 0, 0), (1000, 200, 1000), X, Y)
        b = kiste(2, (1000, 200, 0), (2000, 400, 1000), X, Y)
        self.assertEqual(finde_kontakte([a, b]), [])

    def test_aufeinander_liegende_platten_sind_flaeche(self):
        a = kiste(1, (0, 0, 0), (4000, 4000, 200), X, Z)
        b = kiste(2, (0, 0, 200), (4000, 4000, 400), X, Z)
        (k,) = finde_kontakte([a, b])
        self.assertEqual(k.art, "flaeche")

    def test_eigener_strahlwerfer_wird_benutzt(self):
        wand = kiste(1, (0, 0, 300), (5000, 200, 3000), X, Y)
        decke = kiste(2, (0, 0, 0), (5000, 4000, 300), X, Z)
        aufrufe = []
        intern = QuaderStrahl([wand, decke])

        def strahl(start, ende, radius, ids):
            aufrufe.append((radius, tuple(ids)))
            return intern(start, ende, radius, ids)

        finde_kontakte([wand, decke], strahl, Toleranzen(raster_mm=1000))
        self.assertTrue(aufrufe)
        self.assertTrue(all(ids == (1, 2) or ids == (2, 1) for _, ids in aufrufe))


class TestPaare(unittest.TestCase):
    def test_sweep_findet_dieselben_paare_wie_alle_paare(self):
        import random

        from shb_autoplaner.detailfinder.geometrie import huellen_ueberlappen
        from shb_autoplaner.detailfinder.kontakte import kandidatenpaare

        zufall = random.Random(7)
        teile = haus()
        for i in range(60):
            lo = (zufall.uniform(-2000, 8000), zufall.uniform(-2000, 8000), zufall.uniform(0, 6000))
            gross = (zufall.uniform(50, 3000), zufall.uniform(50, 3000), zufall.uniform(50, 3000))
            teile.append(kiste(100 + i, lo, tuple(lo[k] + gross[k] for k in range(3)), X, Z))
        erwartet = {(a.element_id, b.element_id) for i, a in enumerate(teile) for b in teile[i + 1:]
                    if huellen_ueberlappen(a, b, 10)}
        gefunden = {(a.element_id, b.element_id) for a, b in kandidatenpaare(teile, 5)}
        self.assertTrue(erwartet <= gefunden)

    def test_abbrechen(self):
        from shb_autoplaner.detailfinder.kontakte import Abgebrochen

        aufrufe = []

        def fortschritt(erledigt, gesamt):
            aufrufe.append((erledigt, gesamt))
            return erledigt < 3

        with self.assertRaises(Abgebrochen):
            finde_details(haus(), fortschritt=fortschritt)
        self.assertEqual(aufrufe[-1][0], 3)


class TestHaus(unittest.TestCase):
    def setUp(self):
        self.erg = finde_details(haus())

    def linie_mit(self, *elemente):
        return [d for d in self.erg.linien if set(elemente) <= set(d.elemente)]

    def test_drei_bauteile_ohne_gegenseitige_beruehrung(self):
        # AW EG N (12) und AW OG N (22) berühren sich nicht, nur über die Decke (30)
        (d,) = self.linie_mit(12, 30, 22)
        self.assertEqual(d.elemente, [12, 22, 30])
        self.assertAlmostEqual(d.laenge, 10000, delta=1)

    def test_ecklinien(self):
        # vertikale Ecke EG Süd/West
        (d,) = self.linie_mit(11, 13)
        self.assertLess(winkel_grad(d.richtung, Z), 1)
        self.assertAlmostEqual(d.laenge, 2800, delta=1)

    def test_anzahl_details(self):
        # 4 Geschossübergänge (je Wand EG/Decke/OG) + 8 vertikale Ecken
        self.assertEqual(len(self.erg.linien), 12)
        # 4 Gebäudeecken auf Deckenhöhe; die Ecken am Fuss und oben haben nur eine Linie
        self.assertEqual(len(self.erg.punkte), 4)
        for p in self.erg.punkte:
            self.assertEqual(len(p.elemente), 5)  # 2 Wände EG, Decke, 2 Wände OG
            self.assertAlmostEqual(p.lage[2], 2950, delta=200)

    def test_detailtypen(self):
        anzahl = self.erg.anzahl_je_typ()
        schluessel = self.erg.typen
        self.assertEqual(sum(anzahl.values()), 16)
        self.assertIn("linie|decke+wand+wand|AW 1+AW 1+DE 1|0,90", schluessel.values())
        self.assertIn("linie|wand+wand|AW 1+AW 1|90", schluessel.values())
        ecke = [t for t, s in schluessel.items() if s.startswith("punkt|")]
        self.assertEqual(len(ecke), 1)
        self.assertEqual(anzahl[ecke[0]], 4)
        # gleiche Details haben fortlaufende IDs
        ids = sorted(d.detail_id for d in self.erg.details if d.typ == ecke[0])
        self.assertEqual(ids, [f"{ecke[0]}-00{i}" for i in range(1, 5)])

    def test_je_element(self):
        decke = self.erg.je_element()[30]
        self.assertEqual(len(decke[1]), 8)  # 4 Geschossübergänge + 4 Ecken

    def test_ungenaues_modell(self):
        ungenau = finde_details(haus(luecke_og=6.0, versatz_og=40.0))
        self.assertEqual(len(ungenau.linien), 12)
        self.assertEqual(len(ungenau.punkte), 4)
        self.assertEqual(sorted(ungenau.typen.values()), sorted(self.erg.typen.values()))

    def test_zu_grosse_luecke(self):
        offen = finde_details(haus(luecke_og=50.0))
        # OG-Wände haben keinen Anschluss mehr an die Decke
        self.assertFalse([d for d in offen.linien if 30 in d.elemente and 22 in d.elemente])

    def test_innenwand_t_stoss(self):
        teile = haus() + [kiste(40, (4900, 300, 0), (5100, 7700, 2800), Y, X, "IW EG", "IW 1")]
        erg = finde_details(teile)
        self.assertEqual(len(erg.linien), 15)  # + IW/Süd, IW/Nord, IW/Decke
        t_stoesse = [p for p in erg.punkte if 40 in p.elemente]
        self.assertEqual(len(t_stoesse), 2)
        for p in t_stoesse:
            self.assertAlmostEqual(p.lage[0], 5000, delta=200)
        self.assertEqual(len({p.schluessel for p in t_stoesse}), 1)

    def test_dach_winkel_im_schluessel(self):
        import math

        neigung = math.radians(30)
        zl = (0.0, -math.sin(neigung), math.cos(neigung))
        wand = kiste(1, (0, 0, 0), (5000, 300, 2800), X, (0, -1, 0), "AW", "AW 1")
        # Dachscheibe, die auf der Wandkrone aufliegt (Quader in Dachachsen)
        ecken = []
        for x in (0.0, 5000.0):
            for s in (-500.0, 3000.0):
                for d in (0.0, 240.0):
                    ecken.append((x, s * math.cos(neigung) - d * math.sin(neigung) + 150,
                                  2800 + s * math.sin(neigung) + d * math.cos(neigung)))
        dach = Quader.aus_eckpunkten(2, ecken, X, zl, name="DA", bta="DA 1")
        erg = finde_details([wand, dach], tol=Toleranzen(modell_mm=150))
        self.assertTrue(erg.linien)
        self.assertEqual(erg.linien[0].schluessel, "linie|dach+wand|AW 1+DA 1|60")

    def test_json(self):
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "details.json"
            self.erg.speichern(pfad)
            daten = json.loads(pfad.read_text(encoding="utf-8"))
        self.assertEqual(daten["format"], "shb-autoplaner-details")
        self.assertEqual(len(daten["details"]), 16)
        punkt = next(d for d in daten["details"] if d["art"] == "punkt")
        self.assertEqual(len(punkt["linien"]), 4)
        self.assertTrue(all(i.startswith("L") for i in punkt["linien"]))

    def test_schluessel_ohne_bta(self):
        teile = haus()
        for q in teile:
            q.bta = ""
        erg = finde_details(teile)
        self.assertTrue(all("?" in s for s in erg.typen.values()))
        d = erg.linien[0]
        self.assertEqual(detail_schluessel(d, erg.quader), d.schluessel)


if __name__ == "__main__":
    unittest.main()
