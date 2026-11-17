"""Schritt 2: Hüllenvolumen einen BTA zuordnen, prüfen und ins Modell schreiben."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.common import cadwork as cw
from shb_autoplaner.matcher import cadwork_adapter as cad
from shb_autoplaner.matcher.logik import gebaeudemitte, ordne_zu, setze_von_hand
from shb_autoplaner.ui.schritt_basis import Schritt
from shb_autoplaner.ui.theme import ROW_ERROR_BG, ROW_WARNING_BG

SPALTEN = (("name", "Element", 170), ("lage", "Lage", 60), ("neigung", "Neigung °", 70), ("dicke", "Dicke mm", 75),
           ("bta", "BTA", 120), ("sicherheit", "Zuordnung", 100), ("grund", "Grund", 360))
FARBEN = {attr.SICHER: "#e3efe0", attr.VORGESCHLAGEN: ROW_WARNING_BG, attr.OFFEN: ROW_ERROR_BG}


class SchrittZuordnen(Schritt):
    HINWEIS = ("Grün = sicher, gelb = Vorschlag prüfen, rot = kein BTA passt. Zeilen wählen, BTA setzen, "
               "dann \"Zuordnung schreiben\". Mehrere Zeilen mit Ctrl oder Shift wählen.")

    def __init__(self, parent, fenster):
        super().__init__(parent, fenster)
        self.rahmen.rowconfigure(1, weight=1)

        oben = ttk.Frame(self.rahmen)
        oben.grid(row=0, column=0, sticky="ew")
        oben.columnconfigure(0, weight=1)
        self.element_filter(oben, "Nur die Hüllenvolumen auswählen, keine Stäbe oder Platten des Aufbaus.").grid(
            row=0, column=0, sticky="ew")
        ttk.Button(oben, text="Zuordnen", style="Primary.TButton", command=self.zuordnen).grid(
            row=0, column=1, sticky="se", padx=(8, 0))

        rahmen = ttk.LabelFrame(self.rahmen, text="Zuordnung", padding=8)
        rahmen.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        rahmen.columnconfigure(0, weight=1)
        rahmen.rowconfigure(0, weight=1)
        self.tv = self.tabelle(rahmen, SPALTEN)
        self.tv.rahmen.grid(row=0, column=0, sticky="nsew")
        for tag, farbe in FARBEN.items():
            self.tv.tag_configure(tag, background=farbe)
        self.tv.bind("<<TreeviewSelect>>", self.auswahl_geaendert)
        self.tv.bind("<Double-1>", lambda _e: self.zeigen())
        self.zusammenfassung = ttk.Label(rahmen, text="Noch nicht zugeordnet.")
        self.zusammenfassung.grid(row=1, column=0, sticky="w", pady=(6, 0))

        aktionen = ttk.Frame(rahmen)
        aktionen.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Label(aktionen, text="BTA für Auswahl:").pack(side=tk.LEFT)
        self.wahl = ttk.Combobox(aktionen, width=22, state="readonly")
        self.wahl.pack(side=tk.LEFT, padx=4)
        ttk.Button(aktionen, text="Setzen", command=self.von_hand_setzen).pack(side=tk.LEFT)
        ttk.Button(aktionen, text="In Cadwork zeigen", command=self.zeigen).pack(side=tk.LEFT, padx=(12, 0))
        ttk.Button(aktionen, text="Zuordnung schreiben", style="Primary.TButton", command=self.schreiben).pack(
            side=tk.RIGHT)

    def fertig(self) -> bool:
        return self.sitzung.zuordnung_geschrieben

    def angezeigt(self) -> None:
        if self.sitzung.katalog is None:
            self.fenster.setze_status("Zuerst in Schritt 1 das BTA-Excel laden.", "warning")
        elif not self.sitzung.zuordnungen:
            self.fenster.setze_status(f"Hüllenvolumen wählen ({self.filter_text()}) und \"Zuordnen\" drücken.")

    # ------------------------------------------------------------------ Aktionen
    def zuordnen(self) -> None:
        if self.sitzung.katalog is None:
            self.fenster.setze_status("Zuerst in Schritt 1 das BTA-Excel laden.", "warning")
            self.fenster.zeige_schritt(0)
            return
        ids = self.gewaehlte_ids()
        if not ids:
            self.fenster.setze_status(f"Keine Elemente ({self.filter_text()}). Bitte die Hüllenvolumen aktivieren.",
                                      "warning")
            return
        self.fenster.beschaeftigt(f"Ordne {len(ids)} Elemente zu …")
        try:
            elemente = cad.lese_elemente(ids)
            ergebnisse = ordne_zu(elemente, self.sitzung.katalog)
        except Exception as fehler:
            self.fenster.zeige_fehler("Zuordnung fehlgeschlagen", fehler)
            return
        self.sitzung.elemente = {e.element_id: e for e in elemente}
        self.sitzung.zuordnungen = {z.element_id: z for z in ergebnisse}
        self.sitzung.zuordnung_geschrieben = False
        self.wahl.configure(values=[""] + [a.code for a in self.sitzung.katalog.aufbauten])
        self._fuellen()
        self.fenster.fertig()
        offen = sum(1 for z in ergebnisse if z.sicherheit != attr.SICHER)
        self.fenster.setze_status(self._zaehlung() + (" – gelbe und rote Zeilen prüfen." if offen else
                                                      " – alles sicher, \"Zuordnung schreiben\"."),
                                  "warning" if offen else "ok")

    def _zaehlung(self) -> str:
        zs = self.sitzung.zuordnungen.values()
        zahl = {s: sum(1 for z in zs if z.sicherheit == s) for s in FARBEN}
        return (f"{len(self.sitzung.zuordnungen)} Elemente: {zahl[attr.SICHER]} sicher, "
                f"{zahl[attr.VORGESCHLAGEN]} vorgeschlagen, {zahl[attr.OFFEN]} offen")

    def _werte(self, z) -> tuple:
        name = self.sitzung.elemente[z.element_id].name or str(z.element_id)
        return (name, z.lage, f"{z.neigung_grad:.0f}", f"{z.dicke_mm:g}", z.bta, z.sicherheit, z.grund)

    def _fuellen(self) -> None:
        self.tv.delete(*self.tv.get_children())
        reihenfolge = {attr.OFFEN: 0, attr.VORGESCHLAGEN: 1, attr.SICHER: 2}
        for z in sorted(self.sitzung.zuordnungen.values(),
                        key=lambda z: (reihenfolge.get(z.sicherheit, 3), z.lage, z.bta)):
            self.tv.insert("", "end", iid=str(z.element_id), values=self._werte(z), tags=(z.sicherheit,))
        self.zusammenfassung.configure(text=self._zaehlung())

    def auswahl_geaendert(self, _event=None) -> None:
        auswahl = self.tv.selection()
        if not auswahl or self.sitzung.katalog is None:
            return
        z = self.sitzung.zuordnungen[int(auswahl[0])]
        rest = [a.code for a in self.sitzung.katalog.aufbauten if a.code not in z.kandidaten]
        self.wahl.configure(values=[""] + z.kandidaten + rest)
        self.wahl.set(z.bta)

    def von_hand_setzen(self) -> None:
        if self.sitzung.katalog is None or not self.tv.selection():
            self.fenster.setze_status("Zuerst Zeilen wählen.", "warning")
            return
        aufbau = self.sitzung.katalog.finde(self.wahl.get()) if self.wahl.get() else None
        mitte = gebaeudemitte(list(self.sitzung.elemente.values()))
        for iid in self.tv.selection():
            z = self.sitzung.zuordnungen[int(iid)]
            setze_von_hand(z, self.sitzung.elemente[int(iid)], aufbau, mitte)
            self.tv.item(iid, values=self._werte(z), tags=(z.sicherheit,))
        self.sitzung.zuordnung_geschrieben = False
        self.zusammenfassung.configure(text=self._zaehlung())
        self.fenster.setze_status(f"{len(self.tv.selection())} Zeilen gesetzt.", "ok")
        self.fenster.aktualisiere_leiste()

    def zeigen(self) -> None:
        ids = [int(i) for i in self.tv.selection()]
        if ids:
            cw.zeige(ids)

    def schreiben(self) -> None:
        if not self.sitzung.zuordnungen:
            self.fenster.setze_status("Zuerst \"Zuordnen\".", "warning")
            return
        from shb_autoplaner.ui.hauptfenster import frage

        vorgeschlagen = sum(1 for z in self.sitzung.zuordnungen.values() if z.sicherheit == attr.VORGESCHLAGEN)
        text = f"Zuordnung von {len(self.sitzung.zuordnungen)} Elementen ins Modell schreiben?"
        if vorgeschlagen:
            text += (f"\n\n{vorgeschlagen} Vorschläge sind nicht bestätigt. Sie erhalten nur die Attribute "
                     f"{attr.BTA_CODE.nummer}–{attr.BTA_SICHERHEIT.nummer}, nicht Attribut "
                     f"{attr.BTA_PLUGIN_NAME.nummer} für das BTA-Plugin.")
        if not frage(self.fenster.root, text):
            return
        try:
            anzahl = cad.schreibe(list(self.sitzung.zuordnungen.values()))
        except Exception as fehler:
            self.fenster.zeige_fehler("Schreiben fehlgeschlagen", fehler)
            return
        self.sitzung.zuordnung_geschrieben = True
        self.fenster.aktualisiere_leiste()
        self.fenster.setze_status(f"{anzahl} Elemente haben einen BTA erhalten. Weiter zu Schritt 3.", "ok")
