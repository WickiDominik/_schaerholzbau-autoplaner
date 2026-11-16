"""Fenster des Matchers: BTA-Excel wählen, Vorschläge prüfen, Zuordnung schreiben."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from shb_autoplaner.bta.excel_reader import lese_excel
from shb_autoplaner.bta.model import BtaKatalog
from shb_autoplaner.common import attributes as attr
from shb_autoplaner.matcher import cadwork_adapter as cad
from shb_autoplaner.matcher.logik import HuellElement, Zuordnung, gebaeudemitte, ordne_zu, setze_von_hand

SPALTEN = (("id", "ID", 70), ("lage", "Lage", 60), ("neigung", "Neigung °", 70), ("dicke", "Dicke mm", 70),
           ("bta", "BTA", 140), ("sicherheit", "Zuordnung", 100), ("grund", "Grund", 330))


class MatcherFenster:
    def __init__(self, parent: tk.Misc):
        self.katalog: BtaKatalog | None = None
        self.zuordnungen: dict[int, Zuordnung] = {}
        self.elemente: dict[int, HuellElement] = {}
        self.win = tk.Toplevel(parent)
        self.win.title("Matcher: BTA dem Hüllenmodell zuordnen")
        rahmen = ttk.Frame(self.win, padding=12)
        rahmen.pack(fill="both", expand=True)

        ttk.Label(rahmen, text="1. Hüllenelemente in Cadwork aktivieren  2. BTA-Excel wählen  "
                               "3. Vorschläge prüfen  4. Zuordnung schreiben").pack(anchor="w")
        oben = ttk.Frame(rahmen)
        oben.pack(fill="x", pady=8)
        ttk.Button(oben, text="BTA-Excel wählen …", command=self.excel_waehlen).pack(side="left")
        ttk.Button(oben, text="Aktive Elemente zuordnen", command=self.zuordnen).pack(side="left", padx=8)
        self.status = ttk.Label(oben, text="Noch kein BTA-Excel geladen.")
        self.status.pack(side="left", padx=8)

        self.tabelle = ttk.Treeview(rahmen, columns=[s[0] for s in SPALTEN], show="headings", height=18)
        for key, titel, breite in SPALTEN:
            self.tabelle.heading(key, text=titel)
            self.tabelle.column(key, width=breite, anchor="w")
        for tag, farbe in ((attr.SICHER, "#e3f4e1"), (attr.VORGESCHLAGEN, "#fff4d6"), (attr.OFFEN, "#fbe3e3")):
            self.tabelle.tag_configure(tag, background=farbe)
        self.tabelle.pack(fill="both", expand=True)
        self.tabelle.bind("<<TreeviewSelect>>", self.auswahl_geaendert)

        unten = ttk.Frame(rahmen)
        unten.pack(fill="x", pady=(8, 0))
        ttk.Label(unten, text="BTA für Auswahl:").pack(side="left")
        self.wahl = ttk.Combobox(unten, width=24, state="readonly")
        self.wahl.pack(side="left", padx=4)
        ttk.Button(unten, text="Setzen", command=self.von_hand_setzen).pack(side="left")
        ttk.Button(unten, text="Schliessen", command=self.win.destroy).pack(side="right")
        ttk.Button(unten, text="Zuordnung schreiben", command=self.schreiben).pack(side="right", padx=8)

    # --- Aktionen -----------------------------------------------------------

    def excel_waehlen(self) -> None:
        pfad = filedialog.askopenfilename(parent=self.win, title="BTA-Excel wählen",
                                          filetypes=[("Excel", "*.xlsm *.xlsx")])
        if not pfad:
            return
        try:
            self.katalog = lese_excel(pfad)
        except PermissionError as fehler:
            messagebox.showerror("BTA-Excel", f"{fehler}\n\nIst das Excel noch offen oder liegt es nur in OneDrive? "
                                 "Schliessen bzw. lokal speichern und erneut versuchen.", parent=self.win)
            return
        hinweise = [f"{a.code}: {w}" for a in self.katalog.aufbauten for w in a.warnungen]
        self.status.configure(text=f"{len(self.katalog.aufbauten)} BTA geladen aus {self.katalog.quelle.get('datei')}")
        self.wahl.configure(values=[""] + [a.code for a in self.katalog.aufbauten])
        if hinweise:
            messagebox.showwarning("BTA-Excel", "\n".join(hinweise[:20]), parent=self.win)

    def zuordnen(self) -> None:
        if self.katalog is None:
            messagebox.showinfo("Matcher", "Zuerst das BTA-Excel wählen.", parent=self.win)
            return
        ids = cad.aktive_element_ids()
        if not ids:
            messagebox.showinfo("Matcher", "Keine aktiven Elemente. Bitte die Hüllenelemente aktivieren.",
                                parent=self.win)
            return
        elemente = cad.lese_elemente(ids)
        self.elemente = {e.element_id: e for e in elemente}
        ergebnisse = ordne_zu(elemente, self.katalog)
        self.zuordnungen = {z.element_id: z for z in ergebnisse}
        self.tabelle.delete(*self.tabelle.get_children())
        for z in ergebnisse:
            self.tabelle.insert("", "end", iid=str(z.element_id), values=self._werte(z), tags=(z.sicherheit,))
        zahl = {s: sum(1 for z in ergebnisse if z.sicherheit == s) for s in (attr.SICHER, attr.VORGESCHLAGEN, attr.OFFEN)}
        self.status.configure(text=f"{len(ergebnisse)} Elemente: {zahl[attr.SICHER]} sicher, "
                                   f"{zahl[attr.VORGESCHLAGEN]} vorgeschlagen, {zahl[attr.OFFEN]} offen")

    def auswahl_geaendert(self, _event=None) -> None:
        auswahl = self.tabelle.selection()
        if len(auswahl) == 1 and self.katalog is not None:
            z = self.zuordnungen[int(auswahl[0])]
            rest = [a.code for a in self.katalog.aufbauten if a.code not in z.kandidaten]
            self.wahl.configure(values=[""] + z.kandidaten + rest)
            self.wahl.set(z.bta)

    def von_hand_setzen(self) -> None:
        if self.katalog is None:
            return
        aufbau = self.katalog.finde(self.wahl.get()) if self.wahl.get() else None
        mitte = gebaeudemitte(list(self.elemente.values()))
        for iid in self.tabelle.selection():
            z = self.zuordnungen[int(iid)]
            setze_von_hand(z, self.elemente[int(iid)], aufbau, mitte)
            self.tabelle.item(iid, values=self._werte(z), tags=(z.sicherheit,))

    def schreiben(self) -> None:
        if not self.zuordnungen:
            return
        vorgeschlagen = sum(1 for z in self.zuordnungen.values() if z.sicherheit == attr.VORGESCHLAGEN)
        text = "Zuordnung ins Modell schreiben?"
        if vorgeschlagen:
            text += (f"\n\n{vorgeschlagen} Vorschläge sind nicht bestätigt. Sie erhalten nur die Attribute "
                     f"{attr.BTA_CODE.nummer}–{attr.BTA_SICHERHEIT.nummer}, nicht Attribut 13 für das BTA-Plugin.")
        if not messagebox.askyesno("Matcher", text, parent=self.win):
            return
        anzahl = cad.schreibe(list(self.zuordnungen.values()))
        messagebox.showinfo("Matcher", f"{anzahl} Elemente haben einen BTA in Attribut 13 erhalten.", parent=self.win)

    @staticmethod
    def _werte(z: Zuordnung) -> tuple:
        return (z.element_id, z.lage, f"{z.neigung_grad:g}", f"{z.dicke_mm:g}", z.bta, z.sicherheit, z.grund)


def zeige_matcher(parent: tk.Misc) -> MatcherFenster:
    return MatcherFenster(parent)
