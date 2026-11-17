"""Gemeinsames der drei Schritte: Rahmen, Element-Filter, Tabelle mit Bildlaufleisten."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from shb_autoplaner.common import cadwork as cw
from shb_autoplaner.ui.theme import FONT_HINT, MUTED


class Schritt:
    HINWEIS = ""

    def __init__(self, parent, fenster):
        self.fenster = fenster
        self.sitzung = fenster.sitzung
        self.rahmen = ttk.Frame(parent)
        self.rahmen.columnconfigure(0, weight=1)

    def fertig(self) -> bool:
        return False

    def angezeigt(self) -> None:
        """Wird aufgerufen, wenn der Schritt nach vorne kommt."""

    # ------------------------------------------------------------------ Bausteine
    def element_filter(self, parent, hinweis: str = "") -> ttk.LabelFrame:
        """Element-Filter wie im Toolcenter; alle Schritte teilen sich dieselbe Auswahl."""
        if not hasattr(self.fenster, "filter_var"):
            wert = self.sitzung.einstellungen.get("filter", cw.NUR_AKTIVE)
            self.fenster.filter_var = tk.StringVar(master=self.fenster.root, value=wert)
        rahmen = ttk.LabelFrame(parent, text="Element-Filter", padding=8)
        for spalte, (wert, text) in enumerate(cw.FILTER_TEXTE):
            ttk.Radiobutton(rahmen, text=text, value=wert, variable=self.fenster.filter_var,
                            command=self._filter_gewechselt).grid(row=0, column=spalte, sticky="w", padx=6)
        if hinweis:
            ttk.Label(rahmen, text=hinweis, font=FONT_HINT, foreground=MUTED).grid(
                row=1, column=0, columnspan=3, sticky="w", padx=6, pady=(4, 0))
        return rahmen

    def _filter_gewechselt(self) -> None:
        self.sitzung.einstellungen["filter"] = self.fenster.filter_var.get()

    def gewaehlte_ids(self) -> list[int]:
        return cw.element_ids(self.fenster.filter_var.get())

    def filter_text(self) -> str:
        return dict(cw.FILTER_TEXTE)[self.fenster.filter_var.get()].lower()

    @staticmethod
    def tabelle(parent, spalten, hoehe: int = 14, baum: bool = False) -> ttk.Treeview:
        """Treeview mit Bildlaufleisten; spalten = ((Schlüssel, Titel, Breite), ...)."""
        rahmen = ttk.Frame(parent)
        rahmen.columnconfigure(0, weight=1)
        rahmen.rowconfigure(0, weight=1)
        tv = ttk.Treeview(rahmen, columns=[s[0] for s in spalten], show="tree headings" if baum else "headings",
                          height=hoehe)
        for key, titel, breite in spalten:
            tv.heading(key, text=titel)
            tv.column(key, width=breite, anchor="w", stretch=key == spalten[-1][0])
        y = ttk.Scrollbar(rahmen, orient="vertical", command=tv.yview)
        x = ttk.Scrollbar(rahmen, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=y.set, xscrollcommand=x.set)
        tv.grid(row=0, column=0, sticky="nsew")
        y.grid(row=0, column=1, sticky="ns")
        x.grid(row=1, column=0, sticky="ew")
        tv.rahmen = rahmen
        return tv
