"""Schritt 3: Punkt- und Liniendetails suchen, prüfen, als JSON speichern und Detailtypen schreiben."""

from __future__ import annotations

import dataclasses
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common import cadwork as cw
from shb_autoplaner.common.config import TOLERANZEN
from shb_autoplaner.detailfinder import cadwork_adapter as cad
from shb_autoplaner.detailfinder.finder import finde_details
from shb_autoplaner.ui.schritt_basis import Schritt
from shb_autoplaner.ui.theme import FONT_BOLD, FONT_HINT, MUTED

SPALTEN = (("art", "Art", 70), ("anzahl", "Anzahl", 60), ("elemente", "Elemente", 340),
           ("info", "Lagen | BTA | Winkel  bzw. Länge", 420))
ART_TEXT = {"linie": "Linie", "punkt": "Punkt"}


class SchrittDetails(Schritt):
    HINWEIS = ("Gleiche Anschlüsse (gleiche Lagen, BTA und Winkel) sind ein Detailtyp. Typ oder Detail wählen "
               "und \"In Cadwork zeigen\". Doppelklick zeigt ebenfalls.")

    def __init__(self, parent, fenster):
        super().__init__(parent, fenster)
        self.rahmen.rowconfigure(1, weight=1)

        oben = ttk.Frame(self.rahmen)
        oben.grid(row=0, column=0, sticky="ew")
        oben.columnconfigure(0, weight=1)
        self.element_filter(oben, "Am besten dieselben Hüllenvolumen wie in Schritt 2.").grid(
            row=0, column=0, sticky="ew")
        toleranz = ttk.LabelFrame(oben, text="Modelltoleranz", padding=8)
        toleranz.grid(row=0, column=1, sticky="ns", padx=(8, 0))
        wert = self.sitzung.einstellungen.get("toleranz_mm", TOLERANZEN.modell_mm)
        self.toleranz = tk.StringVar(master=fenster.root, value=f"{wert:g}")
        ttk.Label(toleranz, text="Lücke bis").grid(row=0, column=0)
        ttk.Spinbox(toleranz, from_=1, to=200, increment=1, width=5, textvariable=self.toleranz).grid(
            row=0, column=1, padx=4)
        ttk.Label(toleranz, text="mm").grid(row=0, column=2)
        ttk.Label(toleranz, text="gilt noch als Anschluss", font=FONT_HINT, foreground=MUTED).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))
        ttk.Button(oben, text="Details suchen", style="Primary.TButton", command=self.suchen).grid(
            row=0, column=2, sticky="se", padx=(8, 0))

        rahmen = ttk.LabelFrame(self.rahmen, text="Detailtypen und Details", padding=8)
        rahmen.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        rahmen.columnconfigure(0, weight=1)
        rahmen.rowconfigure(0, weight=1)
        self.tv = self.tabelle(rahmen, SPALTEN, baum=True)
        self.tv.heading("#0", text="Typ / Detail")
        self.tv.column("#0", width=120, stretch=False)
        self.tv.tag_configure("typ", font=FONT_BOLD)
        self.tv.rahmen.grid(row=0, column=0, sticky="nsew")
        self.tv.bind("<Double-1>", lambda _e: self.zeigen())
        self.zusammenfassung = ttk.Label(rahmen, text="Noch nicht gesucht.")
        self.zusammenfassung.grid(row=1, column=0, sticky="w", pady=(6, 0))

        aktionen = ttk.Frame(rahmen)
        aktionen.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Button(aktionen, text="In Cadwork zeigen", command=self.zeigen).pack(side=tk.LEFT)
        ttk.Button(aktionen, text="JSON speichern …", command=self.json_speichern).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Button(aktionen, text="Detailtypen schreiben", style="Primary.TButton", command=self.schreiben).pack(
            side=tk.RIGHT)

    def fertig(self) -> bool:
        return self.sitzung.details_geschrieben

    def angezeigt(self) -> None:
        if self.sitzung.ergebnis is None:
            self.fenster.setze_status(f"Hüllenvolumen wählen ({self.filter_text()}) und \"Details suchen\".")

    def _toleranz(self) -> float | None:
        try:
            wert = float(self.toleranz.get().replace(",", "."))
        except ValueError:
            return None
        return wert if 0 < wert <= 500 else None

    # ------------------------------------------------------------------ Aktionen
    def suchen(self) -> None:
        tol_mm = self._toleranz()
        if tol_mm is None:
            self.fenster.setze_status("Modelltoleranz: bitte eine Zahl zwischen 1 und 500 mm.", "warning")
            return
        ids = self.gewaehlte_ids()
        if len(ids) < 2:
            self.fenster.setze_status(f"Mindestens zwei Hüllenvolumen nötig ({self.filter_text()}).", "warning")
            return
        self.sitzung.einstellungen["toleranz_mm"] = tol_mm
        self.fenster.beschaeftigt(f"Suche Details in {len(ids)} Elementen …")
        try:
            quader = cad.lese_quader(ids)
            strahl = cad.CadworkStrahl()
            ergebnis = finde_details(quader, strahl, dataclasses.replace(TOLERANZEN, modell_mm=tol_mm))
        except Exception as fehler:
            self.fenster.zeige_fehler("Detailsuche fehlgeschlagen", fehler)
            return
        self.sitzung.ergebnis = ergebnis
        self.sitzung.details_geschrieben = False
        self._fuellen()
        self.fenster.fertig()
        ohne_bta = sum(1 for q in ergebnis.quader.values() if not q.bta)
        text = (f"{len(ergebnis.linien)} Liniendetails und {len(ergebnis.punkte)} Punktdetails in "
                f"{len(ergebnis.typen)} Typen ({strahl.anzahl} Strahlen).")
        if ohne_bta:
            text += (f" {ohne_bta} {'Element' if ohne_bta == 1 else 'Elemente'} ohne BTA (\"?\" im Typ) – "
                     "Schritt 2 prüfen.")
        self.fenster.setze_status(text, "warning" if ohne_bta or not ergebnis.details else "ok")

    def _fuellen(self) -> None:
        e = self.sitzung.ergebnis
        self.tv.delete(*self.tv.get_children())
        namen = {q.element_id: q.name or str(q.element_id) for q in e.quader.values()}
        anzahl = e.anzahl_je_typ()
        for typ, schluessel in e.typen.items():
            art, rest = schluessel.split("|", 1)
            self.tv.insert("", "end", iid=typ, text=typ, values=(ART_TEXT.get(art, art), anzahl.get(typ, 0), "",
                                                                 rest.replace("|", "  |  ")), tags=("typ",))
        for d in sorted(e.details, key=lambda d: d.detail_id):
            info = f"{d.laenge:.0f} mm" if d.art == "linie" else f"Ende von {len(d.linien)} Liniendetails"
            self.tv.insert(d.typ, "end", iid=d.detail_id, text=d.detail_id,
                           values=(ART_TEXT.get(d.art, d.art), "", ", ".join(namen[i] for i in d.elemente), info))
        flaechen = len(e.flaechenkontakte)
        self.zusammenfassung.configure(
            text=f"{len(e.typen)} Detailtypen, {len(e.details)} Details"
                 + (f", {flaechen} Flächenkontakte (kein Detail)" if flaechen else ""))

    def _gewaehlte_elemente(self) -> list[int]:
        e = self.sitzung.ergebnis
        if e is None:
            return []
        auswahl = set(self.tv.selection())
        return sorted({i for d in e.details if d.detail_id in auswahl or d.typ in auswahl for i in d.elemente})

    def zeigen(self) -> None:
        ids = self._gewaehlte_elemente()
        if ids:
            cw.zeige(ids)
        else:
            self.fenster.setze_status("Zuerst einen Typ oder ein Detail wählen.", "warning")

    def json_speichern(self) -> None:
        if self.sitzung.ergebnis is None:
            self.fenster.setze_status("Zuerst \"Details suchen\".", "warning")
            return
        modell = self.sitzung.dokument.get("pfad", "")
        name = (Path(modell).stem + "_details.json") if modell else "details.json"
        pfad = filedialog.asksaveasfilename(parent=self.fenster.root, title="Details speichern",
                                            defaultextension=".json", initialfile=name,
                                            initialdir=str(Path(modell).parent) if modell else None,
                                            filetypes=[("JSON", "*.json")])
        if pfad:
            self.sitzung.ergebnis.speichern(pfad)
            self.fenster.setze_status(f"Gespeichert: {pfad}", "ok")

    def schreiben(self) -> None:
        e = self.sitzung.ergebnis
        if e is None:
            self.fenster.setze_status("Zuerst \"Details suchen\".", "warning")
            return
        from shb_autoplaner.ui.hauptfenster import frage

        if not frage(self.fenster.root,
                     f"Detailtypen in User-Attribut {attr.DETAIL_TYP.nummer} und Detail-IDs in "
                     f"{attr.DETAIL_ID.nummer} an {len(e.quader)} Elemente schreiben?\n\n"
                     "Bestehende Werte dieser Elemente werden ersetzt."):
            return
        try:
            anzahl = cad.schreibe(e)
        except Exception as fehler:
            self.fenster.zeige_fehler("Schreiben fehlgeschlagen", fehler)
            return
        self.sitzung.details_geschrieben = True
        self.fenster.aktualisiere_leiste()
        self.fenster.setze_status(f"{anzahl} Elemente haben Detailtypen erhalten.", "ok")
