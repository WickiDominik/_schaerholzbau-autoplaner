"""Schritt 2: BTA den Hüllen zuweisen.

Eine Zeile pro BTA. Der Werkplaner wählt einen BTA, aktiviert in Cadwork die
passenden Hüllen und drückt "Aktive Hüllen zuweisen". Das schreibt sofort ins
Modell: User-Attribut 13 (BTA-Plugin), 901–903 und den MLC-Schichtaufbau an
der Hülle. Rechts steht der MLC, der aus dem gewählten BTA entsteht.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common import cadwork as cw
from shb_autoplaner.matcher import cadwork_adapter as cad
from shb_autoplaner.matcher.logik import gebaeudemitte, ordne_zu, passung, weise_zu
from shb_autoplaner.mlc import cadwork_adapter as mlc_cad
from shb_autoplaner.mlc.logik import TYP_TEXT, cover_typ, mlc_schichten
from shb_autoplaner.ui.schritt_basis import Schritt
from shb_autoplaner.ui.theme import FONT_BOLD, FONT_HINT, MUTED, ROW_ERROR_BG, ROW_WARNING_BG

SPALTEN_BTA = (("code", "BTA", 140), ("kategorie", "Kategorie", 95), ("dicke", "Dicke mm", 75),
               ("neigung", "Neigung °", 75), ("huellen", "Hüllen", 60), ("mlc", "MLC-Typ", 160))
SPALTEN_MLC = (("nr", "#", 30), ("typ", "Typ", 80), ("name", "Schicht", 230), ("material", "Material", 80),
               ("dicke", "mm", 55))
ABFRAGE_MS = 1000


def _zahl(wert) -> str:
    return "" if wert is None else f"{wert:g}"


class SchrittZuordnen(Schritt):
    HINWEIS = ("BTA in der Liste wählen, in Cadwork die Hüllen dazu aktivieren und \"Aktive Hüllen zuweisen\". "
               "Doppelklick auf einen BTA zeigt die Hüllen, die ihn schon haben.")

    def __init__(self, parent, fenster):
        super().__init__(parent, fenster)
        self.rahmen.rowconfigure(0, weight=1)
        self.zuweisungen: dict[int, str] = {}  # Element -> BTA im Modell
        self.zugewiesen_in_sitzung = 0
        self._abfrage = None

        oben = ttk.Frame(self.rahmen)
        oben.grid(row=0, column=0, sticky="nsew")
        oben.columnconfigure(0, weight=3)
        oben.columnconfigure(1, weight=2)
        oben.rowconfigure(0, weight=1)

        links = ttk.LabelFrame(oben, text="Bauteilaufbauten", padding=8)
        links.grid(row=0, column=0, sticky="nsew")
        links.columnconfigure(0, weight=1)
        links.rowconfigure(0, weight=1)
        self.tv = self.tabelle(links, SPALTEN_BTA)
        self.tv.rahmen.grid(row=0, column=0, sticky="nsew")
        self.tv.tag_configure("ohne", foreground=MUTED)
        self.tv.bind("<<TreeviewSelect>>", lambda _e: self._bta_gewaehlt())
        self.tv.bind("<Double-1>", lambda _e: self.zugewiesene_zeigen())
        self.leer = ttk.Label(links, text="Zuerst in Schritt 1 das BTA-Excel laden.", foreground=MUTED)
        self.leer.grid(row=1, column=0, sticky="w", pady=(6, 0))

        rechts = ttk.LabelFrame(oben, text="MLC-Schichtaufbau des gewählten BTA", padding=8)
        rechts.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        rechts.columnconfigure(0, weight=1)
        rechts.rowconfigure(0, weight=1)
        self.tv_mlc = self.tabelle(rechts, SPALTEN_MLC, hoehe=10)
        self.tv_mlc.rahmen.grid(row=0, column=0, sticky="nsew")
        self.mlc_info = ttk.Label(rechts, text="", font=FONT_HINT, foreground=MUTED, wraplength=420,
                                  justify="left")
        self.mlc_info.grid(row=1, column=0, sticky="w", pady=(6, 0))

        aktion = ttk.LabelFrame(self.rahmen, text="Zuweisen", padding=8)
        aktion.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        aktion.columnconfigure(1, weight=1)
        self.aktiv_text = ttk.Label(aktion, text="Aktiv in Cadwork: –", font=FONT_BOLD)
        self.aktiv_text.grid(row=0, column=0, columnspan=2, sticky="w")
        self.mit_mlc = tk.BooleanVar(master=fenster.root, value=self.sitzung.einstellungen.get("mlc", True))
        ttk.Checkbutton(aktion, text="MLC-Schichtaufbau an der Hülle setzen", variable=self.mit_mlc,
                        command=self._mlc_umgeschaltet).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        knoepfe = ttk.Frame(aktion)
        knoepfe.grid(row=0, column=2, rowspan=2, sticky="e")
        ttk.Button(knoepfe, text="Automatisch vorschlagen …", command=self.vorschlagen).pack(side=tk.LEFT)
        ttk.Button(knoepfe, text="Zuweisung entfernen", command=self.entfernen).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(knoepfe, text="Zugewiesene zeigen", command=self.zugewiesene_zeigen).pack(side=tk.LEFT,
                                                                                              padx=(4, 0))
        self.zuweisen_knopf = ttk.Button(knoepfe, text="Aktive Hüllen zuweisen", style="Primary.TButton",
                                         command=self.zuweisen)
        self.zuweisen_knopf.pack(side=tk.LEFT, padx=(4, 0))

    # ------------------------------------------------------------------ Schritt
    def fertig(self) -> bool:
        return self.zugewiesen_in_sitzung > 0 or self.sitzung.zuordnung_geschrieben

    def angezeigt(self) -> None:
        self._fuellen()
        if self._abfrage is not None:
            self.fenster.root.after_cancel(self._abfrage)
        self._aktiv_abfragen()
        if self.sitzung.katalog is None:
            self.fenster.setze_status("Zuerst in Schritt 1 das BTA-Excel laden.", "warning")
        else:
            self.fenster.setze_status("BTA wählen, Hüllen in Cadwork aktivieren, \"Aktive Hüllen zuweisen\".")

    def _mlc_umgeschaltet(self) -> None:
        self.sitzung.einstellungen["mlc"] = bool(self.mit_mlc.get())

    def _aktiv_abfragen(self) -> None:
        """Zeigt laufend, wie viele Elemente in Cadwork aktiv sind (nur solange Schritt 2 sichtbar ist)."""
        if self.fenster.aktuell != 1:
            self._abfrage = None
            return
        try:
            anzahl = len(cw.element_ids(cw.NUR_AKTIVE))
            text = f"Aktiv in Cadwork: {anzahl} Element{'e' if anzahl != 1 else ''}"
        except Exception:
            text = "Aktiv in Cadwork: –"
        try:
            if self.aktiv_text.cget("text") != text:
                self.aktiv_text.configure(text=text)
            self._abfrage = self.fenster.root.after(ABFRAGE_MS, self._aktiv_abfragen)
        except tk.TclError:  # Fenster wurde geschlossen
            self._abfrage = None

    # ------------------------------------------------------------------ Tabellen
    def _zaehle_modell(self) -> None:
        try:
            self.zuweisungen = cad.bta_im_modell(cw.element_ids(cw.ALLE))
        except Exception:
            self.zuweisungen = {}

    def _fuellen(self) -> None:
        katalog = self.sitzung.katalog
        auswahl = self.tv.selection()
        self.tv.delete(*self.tv.get_children())
        if katalog is None:
            self.leer.grid()
            return
        self.leer.grid_remove()
        self._zaehle_modell()
        anzahl: dict[str, int] = {}
        for bta in self.zuweisungen.values():
            anzahl[bta] = anzahl.get(bta, 0) + 1
        for a in katalog.aufbauten:
            art = {"aussenwand": "wand", "innenwand": "wand", "decke": "decke", "boden": "decke",
                   "dach": "dach"}.get(a.kategorie, "")
            typ = cover_typ(a, art) or ""
            n = anzahl.get(a.code, 0)
            self.tv.insert("", "end", iid=a.code, values=(a.code, a.kategorie, _zahl(a.gesamtdicke_mm),
                                                          _zahl(a.neigung_grad), n or "", typ),
                           tags=() if n else ("ohne",))
        fremde = sorted({b for b in self.zuweisungen.values() if katalog.finde(b) is None})
        if fremde:
            self.fenster.setze_status(f"Im Modell gibt es BTA, die nicht im Excel stehen: {', '.join(fremde)}",
                                      "warning")
        gueltig = [i for i in auswahl if self.tv.exists(i)]
        if gueltig:
            self.tv.selection_set(gueltig)
        elif self.tv.get_children():
            self.tv.selection_set(self.tv.get_children()[0])
        self._bta_gewaehlt()

    def _gewaehlter_bta(self):
        auswahl = self.tv.selection()
        if not auswahl or self.sitzung.katalog is None:
            return None
        return self.sitzung.katalog.finde(auswahl[0])

    def _bta_gewaehlt(self) -> None:
        self.tv_mlc.delete(*self.tv_mlc.get_children())
        aufbau = self._gewaehlter_bta()
        if aufbau is None:
            self.zuweisen_knopf.configure(text="Aktive Hüllen zuweisen")
            self.mlc_info.configure(text="")
            return
        self.zuweisen_knopf.configure(text=f"Aktive Hüllen → {aufbau.code}")
        schichten = mlc_schichten(aufbau)
        for i, s in enumerate(schichten, start=1):
            self.tv_mlc.insert("", "end", values=(i, TYP_TEXT.get(s.typ, s.typ), s.name, s.material, _zahl(s.dicke_mm)))
        summe = sum(s.dicke_mm for s in schichten)
        reihenfolge = {"aussen_nach_innen": "von aussen nach innen", "oben_nach_unten": "von oben nach unten",
                       "seite_a_nach_b": "von Seite A nach B"}.get(aufbau.reihenfolge, "")
        self.mlc_info.configure(text=f"{len(schichten)} Schichten, {summe:g} mm, {reihenfolge}. "
                                     f"Der MLC heisst \"{aufbau.code}\".")

    # ------------------------------------------------------------------ Aktionen
    def zuweisen(self) -> None:
        from shb_autoplaner.ui.hauptfenster import frage

        aufbau = self._gewaehlter_bta()
        if aufbau is None:
            self.fenster.setze_status("Zuerst links einen BTA wählen.", "warning")
            return
        ids = cw.element_ids(cw.NUR_AKTIVE)
        if not ids:
            self.fenster.setze_status("Keine Elemente aktiv. Bitte in Cadwork die Hüllen aktivieren.", "warning")
            return
        self.fenster.beschaeftigt(f"Lese {len(ids)} aktive Elemente …")
        try:
            elemente = cad.lese_elemente(ids)
        except Exception as fehler:
            self.fenster.zeige_fehler("Elemente konnten nicht gelesen werden", fehler)
            return
        self.fenster.fertig()
        abweichend = [(e, passung(e, aufbau)) for e in elemente]
        abweichend = [(e, g) for e, g in abweichend if g]
        if abweichend:
            beispiele = "\n".join(f"• {e.name or e.element_id}: {g}" for e, g in abweichend[:6])
            mehr = f"\n… und {len(abweichend) - 6} weitere" if len(abweichend) > 6 else ""
            if not frage(self.fenster.root, f"{len(abweichend)} von {len(elemente)} Elementen passen nicht zu "
                                            f"{aufbau.code} ({aufbau.kategorie}, {_zahl(aufbau.gesamtdicke_mm)} mm):"
                                            f"\n\n{beispiele}{mehr}\n\nTrotzdem zuweisen?"):
                self.fenster.setze_status("Nicht zugewiesen.", "info")
                return
        self.fenster.beschaeftigt(f"Weise {len(elemente)} Elemente {aufbau.code} zu …")
        try:
            mitte = self._gebaeudemitte(elemente)
            zuordnungen = weise_zu(elemente, aufbau, mitte)
            cad.schreibe(zuordnungen)
            bericht = mlc_cad.setze_mlc({e.element_id: e.art for e in elemente}, aufbau) if self.mit_mlc.get() \
                else None
        except Exception as fehler:
            self.fenster.zeige_fehler("Zuweisen fehlgeschlagen", fehler)
            return
        self.zugewiesen_in_sitzung += len(elemente)
        self.sitzung.zuordnung_geschrieben = True
        self._fuellen()
        self.fenster.fertig()
        text = f"{len(elemente)} Element{'e' if len(elemente) != 1 else ''} → {aufbau.code}."
        stufe = "ok"
        if bericht is not None:
            if bericht.gesetzt:
                namen = ", ".join(sorted(set(bericht.sets.values())))
                text += f" MLC \"{namen}\" an {bericht.gesetzt} Hülle{'n' if bericht.gesetzt != 1 else ''} gesetzt."
                if bericht.umgestellt:
                    text += f" {bericht.umgestellt} davon auf den Hüllentyp des MLC umgestellt."
            if bericht.keine_huelle:
                text += (f" {len(bericht.keine_huelle)} Element(e) sind keine Cadwork-Hülle (Wand, Decke, Dach) "
                         "und haben keinen MLC erhalten.")
                stufe = "warning"
            if bericht.hinweise:
                text += " " + " ".join(bericht.hinweise)
                stufe = "warning"
        self.fenster.setze_status(text, stufe)

    def _gebaeudemitte(self, elemente):
        """Mitte aus allen sichtbaren Elementen, damit die Aussenseite auch bei wenigen aktiven Hüllen stimmt."""
        try:
            punkte = cad.schwerpunkte(cw.element_ids(cw.NUR_SICHTBARE))
        except Exception:
            punkte = []
        if not punkte:
            return gebaeudemitte(elemente)
        n = len(punkte)
        return tuple(sum(p[i] for p in punkte) / n for i in range(3))

    def entfernen(self) -> None:
        from shb_autoplaner.ui.hauptfenster import frage

        ids = cw.element_ids(cw.NUR_AKTIVE)
        if not ids:
            self.fenster.setze_status("Keine Elemente aktiv.", "warning")
            return
        if not frage(self.fenster.root, f"BTA-Zuweisung von {len(ids)} aktiven Elementen entfernen "
                                        f"(Attribute {attr.BTA_PLUGIN_NAME.nummer}, {attr.BTA_CODE.nummer}–"
                                        f"{attr.BTA_SICHERHEIT.nummer})?\n\nEin gesetzter MLC bleibt an der Hülle."):
            return
        try:
            cad.entferne(ids)
        except Exception as fehler:
            self.fenster.zeige_fehler("Entfernen fehlgeschlagen", fehler)
            return
        self._fuellen()
        self.fenster.setze_status(f"Zuweisung von {len(ids)} Elementen entfernt.", "ok")

    def zugewiesene_zeigen(self) -> None:
        aufbau = self._gewaehlter_bta()
        if aufbau is None:
            return
        ids = [eid for eid, bta in self.zuweisungen.items() if bta == aufbau.code]
        if not ids:
            self.fenster.setze_status(f"Noch keine Hülle hat {aufbau.code}.", "info")
            return
        cw.zeige(ids)
        self.fenster.setze_status(f"{len(ids)} Hüllen mit {aufbau.code} aktiviert.", "ok")

    def vorschlagen(self) -> None:
        if self.sitzung.katalog is None:
            self.fenster.setze_status("Zuerst in Schritt 1 das BTA-Excel laden.", "warning")
            return
        ids = cw.element_ids(cw.NUR_AKTIVE)
        if not ids:
            self.fenster.setze_status("Für Vorschläge die Hüllen in Cadwork aktivieren.", "warning")
            return
        self.fenster.beschaeftigt(f"Suche Vorschläge für {len(ids)} Elemente …")
        try:
            elemente = cad.lese_elemente(ids)
            vorschlaege = ordne_zu(elemente, self.sitzung.katalog)
        except Exception as fehler:
            self.fenster.zeige_fehler("Vorschläge fehlgeschlagen", fehler)
            return
        self.fenster.fertig()
        VorschlagDialog(self, elemente, vorschlaege)

    def uebernehme_vorschlaege(self, elemente, vorschlaege) -> None:
        """Vorschläge aus dem Dialog: je BTA gesammelt zuweisen."""
        nach_id = {e.element_id: e for e in elemente}
        gruppen: dict[str, list] = {}
        for z in vorschlaege:
            if z.bta:
                gruppen.setdefault(z.bta, []).append(nach_id[z.element_id])
        self.fenster.beschaeftigt("Übernehme Vorschläge …")
        meldungen = []
        try:
            mitte = self._gebaeudemitte(elemente)
            for code, gruppe in gruppen.items():
                aufbau = self.sitzung.katalog.finde(code)
                cad.schreibe(weise_zu(gruppe, aufbau, mitte))
                if self.mit_mlc.get():
                    bericht = mlc_cad.setze_mlc({e.element_id: e.art for e in gruppe}, aufbau)
                    meldungen += bericht.hinweise
                self.zugewiesen_in_sitzung += len(gruppe)
        except Exception as fehler:
            self.fenster.zeige_fehler("Übernehmen fehlgeschlagen", fehler)
            return
        self.sitzung.zuordnung_geschrieben = True
        self._fuellen()
        self.fenster.fertig()
        anzahl = sum(len(g) for g in gruppen.values())
        self.fenster.setze_status(f"{anzahl} Elemente übernommen. " + " ".join(meldungen),
                                  "warning" if meldungen else "ok")


class VorschlagDialog:
    """Automatische Vorschläge für die aktiven Hüllen prüfen und übernehmen."""

    SPALTEN = (("name", "Element", 170), ("lage", "Lage", 60), ("dicke", "Dicke mm", 75), ("bta", "Vorschlag", 120),
               ("sicherheit", "Zuordnung", 100), ("grund", "Grund", 330))
    FARBEN = {attr.SICHER: "#e3efe0", attr.VORGESCHLAGEN: ROW_WARNING_BG, attr.OFFEN: ROW_ERROR_BG}

    def __init__(self, schritt: SchrittZuordnen, elemente, vorschlaege):
        from shb_autoplaner.ui.theme import PAD, apply_theme, create_header

        self.schritt = schritt
        self.elemente = elemente
        self.vorschlaege = vorschlaege
        self.win = tk.Toplevel(schritt.fenster.root)
        apply_theme(self.win)
        self.win.title("Automatisch vorschlagen")
        self.win.transient(schritt.fenster.root)
        self.win.columnconfigure(0, weight=1)
        self.win.rowconfigure(1, weight=1)
        create_header(self.win, "Automatisch vorschlagen",
                      "Lage, Dicke und Name der aktiven Hüllen mit den BTA vergleichen").grid(row=0, column=0,
                                                                                            sticky="ew")
        body = ttk.Frame(self.win, padding=PAD)
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        tv = Schritt.tabelle(body, self.SPALTEN)
        tv.rahmen.grid(row=0, column=0, sticky="nsew")
        for tag, farbe in self.FARBEN.items():
            tv.tag_configure(tag, background=farbe)
        namen = {e.element_id: e.name or str(e.element_id) for e in elemente}
        for z in vorschlaege:
            tv.insert("", "end", values=(namen[z.element_id], z.lage, f"{z.dicke_mm:g}", z.bta, z.sicherheit, z.grund),
                      tags=(z.sicherheit,))
        sicher = [z for z in vorschlaege if z.sicherheit == attr.SICHER]
        unten = ttk.Frame(body)
        unten.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(unten, text=f"{len(sicher)} von {len(vorschlaege)} sicher. Gelbe und rote Zeilen danach von Hand "
                              "zuweisen.", foreground=MUTED).pack(side=tk.LEFT)
        ttk.Button(unten, text="Schliessen", style="Danger.TButton", command=self.win.destroy).pack(side=tk.RIGHT,
                                                                                                 padx=(4, 0))
        knopf = ttk.Button(unten, text=f"{len(sicher)} sichere übernehmen", style="Primary.TButton",
                           command=self.uebernehmen)
        knopf.pack(side=tk.RIGHT)
        if not sicher:
            knopf.state(["disabled"])
        self.win.geometry("1000x480")

    def uebernehmen(self) -> None:
        sicher = [z for z in self.vorschlaege if z.sicherheit == attr.SICHER]
        self.win.destroy()
        self.schritt.uebernehme_vorschlaege(self.elemente, sicher)
