"""Schritt 1: BTA-Excel des Projekts finden und laden."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from shb_autoplaner.bta.excel_reader import lese_excel
from shb_autoplaner.bta.suche import finde_bta_excel, startordner
from shb_autoplaner.ui.schritt_basis import Schritt
from shb_autoplaner.ui.theme import FONT_HINT, MUTED, ROW_WARNING_BG

SPALTEN = (("code", "BTA", 130), ("kategorie", "Kategorie", 100), ("dicke", "Dicke mm", 80),
           ("neigung", "Neigung °", 80), ("schichten", "Schichten", 80), ("hinweis", "Hinweise", 400))


def _zahl(wert) -> str:
    return "" if wert is None else f"{wert:g}"


class SchrittBta(Schritt):
    HINWEIS = ("BTA-Excel des Projekts wählen und laden. Das Excel muss gespeichert und geschlossen sein. "
               "Später kommen die Aufbauten direkt aus Dokwood.")

    def __init__(self, parent, fenster):
        super().__init__(parent, fenster)
        self.rahmen.rowconfigure(1, weight=1)
        self._gesucht = False

        quelle = ttk.LabelFrame(self.rahmen, text="BTA-Excel", padding=8)
        quelle.grid(row=0, column=0, sticky="ew")
        quelle.columnconfigure(0, weight=1)
        self.pfad = tk.StringVar(master=fenster.root, value="")
        self.auswahl = ttk.Combobox(quelle, textvariable=self.pfad)
        self.auswahl.grid(row=0, column=0, sticky="ew")
        ttk.Button(quelle, text="Durchsuchen …", command=self.durchsuchen).grid(row=0, column=1, padx=(6, 0))
        ttk.Button(quelle, text="Laden", style="Primary.TButton", command=self.laden).grid(row=0, column=2,
                                                                                         padx=(6, 0))
        self.fund = ttk.Label(quelle, text="", font=FONT_HINT, foreground=MUTED)
        self.fund.grid(row=1, column=0, columnspan=3, sticky="w", pady=(4, 0))

        liste = ttk.LabelFrame(self.rahmen, text="Bauteilaufbauten", padding=8)
        liste.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        liste.columnconfigure(0, weight=1)
        liste.rowconfigure(0, weight=1)
        self.tabelle_bta = self.tabelle(liste, SPALTEN)
        self.tabelle_bta.rahmen.grid(row=0, column=0, sticky="nsew")
        self.tabelle_bta.tag_configure("hinweis", background=ROW_WARNING_BG)
        self.zusammenfassung = ttk.Label(liste, text="Noch kein BTA-Excel geladen.")
        self.zusammenfassung.grid(row=1, column=0, sticky="w", pady=(6, 0))

    def fertig(self) -> bool:
        return self.sitzung.katalog is not None

    def angezeigt(self) -> None:
        if not self._gesucht:
            self._gesucht = True
            self.fenster.root.after(50, self.suche_im_projekt)

    def suche_im_projekt(self) -> None:
        letzte = self.sitzung.einstellungen.get("excel", {}).get(self.sitzung.projekt_schluessel, "")
        ordner = startordner(self.sitzung.dokument.get("pfad", ""))
        gefunden: list[Path] = []
        if ordner:
            self.fenster.beschaeftigt("Suche BTA-Excel im Projektordner …")
            try:
                gefunden = finde_bta_excel(ordner)
            finally:
                self.fenster.fertig()
        werte = [str(p) for p in gefunden]
        if letzte and letzte not in werte:
            werte.insert(0, letzte)
        self.auswahl.configure(values=werte)
        if letzte or werte:
            self.pfad.set(letzte or werte[0])
        if gefunden:
            self.fund.configure(text=f"{len(gefunden)} BTA-Excel im Projektordner gefunden, das neueste ist gewählt.")
        elif ordner:
            self.fund.configure(text="Im Projektordner kein Excel mit \"BTA\" oder \"Bauteil\" im Namen gefunden. "
                                     "Bitte über \"Durchsuchen\" wählen.")
        self.fenster.setze_status("BTA-Excel prüfen und \"Laden\" drücken." if self.pfad.get()
                                  else "BTA-Excel wählen.")

    def durchsuchen(self) -> None:
        start = self.pfad.get() or self.sitzung.dokument.get("pfad", "")
        pfad = filedialog.askopenfilename(parent=self.fenster.root, title="BTA-Excel wählen",
                                          initialdir=str(Path(start).parent) if start else None,
                                          filetypes=[("Excel", "*.xlsm *.xlsx")])
        if pfad:
            self.pfad.set(pfad)
            self.laden()

    def laden(self) -> None:
        pfad = self.pfad.get().strip().strip('"')
        if not pfad:
            self.fenster.setze_status("Zuerst ein BTA-Excel wählen.", "warning")
            return
        self.fenster.beschaeftigt("Lese BTA-Excel …")
        try:
            katalog = lese_excel(pfad)
        except PermissionError as fehler:
            self.fenster.fertig()
            self.fenster.setze_status(f"{fehler} – ist das Excel noch offen oder nur in OneDrive? "
                                      "Schliessen bzw. lokal speichern und erneut laden.", "error")
            return
        except Exception as fehler:
            self.fenster.zeige_fehler("BTA-Excel konnte nicht gelesen werden", fehler)
            return
        self.sitzung.katalog = katalog
        self.sitzung.excel_pfad = pfad
        self.sitzung.einstellungen.setdefault("excel", {})[self.sitzung.projekt_schluessel] = pfad
        self.fenster.speichere_einstellungen()
        self._fuellen()
        self.fenster.fertig()
        mit_hinweis = sum(1 for a in katalog.aufbauten if a.warnungen)
        text = f"{len(katalog.aufbauten)} Bauteilaufbauten geladen."
        if mit_hinweis:
            text += f" {mit_hinweis} mit Hinweis (gelb) prüfen."
        self.fenster.setze_status(text + " Weiter zu Schritt 2.", "warning" if mit_hinweis else "ok")

    def _fuellen(self) -> None:
        tv = self.tabelle_bta
        tv.delete(*tv.get_children())
        katalog = self.sitzung.katalog
        for a in katalog.aufbauten:
            tv.insert("", "end", values=(a.code, a.kategorie, _zahl(a.gesamtdicke_mm), _zahl(a.neigung_grad),
                                         len(a.schichten), "; ".join(a.warnungen)),
                      tags=("hinweis",) if a.warnungen else ())
        self.zusammenfassung.configure(text=f"{len(katalog.aufbauten)} Bauteilaufbauten aus "
                                            f"{Path(self.sitzung.excel_pfad).name}")
