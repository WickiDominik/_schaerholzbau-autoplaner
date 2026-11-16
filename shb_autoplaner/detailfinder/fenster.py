"""Fenster des Detailfinders: aktive Hüllenvolumen untersuchen, Details prüfen, Ergebnis schreiben."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from shb_autoplaner.common import attributes as attr
from shb_autoplaner.detailfinder import cadwork_adapter as cad
from shb_autoplaner.detailfinder.finder import Ergebnis, finde_details

SPALTEN = (("art", "Art", 60), ("anzahl", "Anzahl", 60), ("elemente", "Elemente", 330), ("info", "Schlüssel / Länge", 420))


class DetailfinderFenster:
    def __init__(self, parent: tk.Misc):
        self.ergebnis: Ergebnis | None = None
        self.win = tk.Toplevel(parent)
        self.win.title("Detailfinder: Punkt- und Liniendetails")
        rahmen = ttk.Frame(self.win, padding=12)
        rahmen.pack(fill="both", expand=True)

        ttk.Label(rahmen, text="1. Hüllenvolumen mit BTA (Matcher) aktivieren  2. Details suchen  "
                               "3. Detailtypen prüfen  4. Ergebnis schreiben").pack(anchor="w")
        oben = ttk.Frame(rahmen)
        oben.pack(fill="x", pady=8)
        ttk.Button(oben, text="Aktive Elemente untersuchen", command=self.suchen).pack(side="left")
        self.status = ttk.Label(oben, text="Noch nicht gesucht.")
        self.status.pack(side="left", padx=8)

        self.baum = ttk.Treeview(rahmen, columns=[s[0] for s in SPALTEN], height=20)
        self.baum.heading("#0", text="Typ / Detail")
        self.baum.column("#0", width=120)
        for key, titel, breite in SPALTEN:
            self.baum.heading(key, text=titel)
            self.baum.column(key, width=breite, anchor="w")
        self.baum.pack(fill="both", expand=True)

        unten = ttk.Frame(rahmen)
        unten.pack(fill="x", pady=(8, 0))
        ttk.Button(unten, text="Auswahl in Cadwork zeigen", command=self.zeigen).pack(side="left")
        ttk.Button(unten, text="JSON speichern …", command=self.json_speichern).pack(side="left", padx=8)
        ttk.Button(unten, text="Schliessen", command=self.win.destroy).pack(side="right")
        ttk.Button(unten, text="Detailtypen schreiben", command=self.schreiben).pack(side="right", padx=8)

    def suchen(self) -> None:
        import element_controller as ec

        ids = list(ec.get_active_identifiable_element_ids())
        if len(ids) < 2:
            messagebox.showinfo("Detailfinder", "Bitte mindestens zwei Hüllenvolumen aktivieren.", parent=self.win)
            return
        self.status.configure(text=f"Untersuche {len(ids)} Elemente …")
        self.win.update_idletasks()
        quader = cad.lese_quader(ids)
        strahl = cad.CadworkStrahl()
        self.ergebnis = finde_details(quader, strahl)
        self._fuellen(self.ergebnis)
        e = self.ergebnis
        ohne_bta = sum(1 for q in e.quader.values() if not q.bta)
        text = (f"{len(e.linien)} Liniendetails, {len(e.punkte)} Punktdetails in {len(e.typen)} Typen "
                f"({strahl.anzahl} Strahlen)")
        if ohne_bta:
            text += f", {ohne_bta} Elemente ohne BTA"
        self.status.configure(text=text)

    def _fuellen(self, e: Ergebnis) -> None:
        self.baum.delete(*self.baum.get_children())
        namen = {q.element_id: q.name or str(q.element_id) for q in e.quader.values()}
        anzahl = e.anzahl_je_typ()
        for typ, schluessel in e.typen.items():
            art = schluessel.split("|", 1)[0]
            self.baum.insert("", "end", iid=typ, text=typ, values=(art, anzahl.get(typ, 0), "", schluessel))
        for d in e.details:
            info = f"{d.laenge:.0f} mm" if d.art == "linie" else f"{len(d.linien)} Linien"
            self.baum.insert(d.typ, "end", iid=d.detail_id, text=d.detail_id,
                             values=(d.art, "", ", ".join(namen[i] for i in d.elemente), info))

    def _ausgewaehlte_elemente(self) -> list[int]:
        if self.ergebnis is None:
            return []
        auswahl = set(self.baum.selection())
        ids: set[int] = set()
        for d in self.ergebnis.details:
            if d.detail_id in auswahl or d.typ in auswahl:
                ids.update(d.elemente)
        return sorted(ids)

    def zeigen(self) -> None:
        ids = self._ausgewaehlte_elemente()
        if ids:
            cad.zeige(ids)

    def json_speichern(self) -> None:
        if self.ergebnis is None:
            return
        pfad = filedialog.asksaveasfilename(parent=self.win, title="Details speichern", defaultextension=".json",
                                            initialfile="details.json", filetypes=[("JSON", "*.json")])
        if pfad:
            self.ergebnis.speichern(pfad)

    def schreiben(self) -> None:
        if self.ergebnis is None:
            return
        if not messagebox.askyesno(
                "Detailfinder",
                f"Detailtypen in User-Attribut {attr.DETAIL_TYP.nummer} und Detail-IDs in "
                f"{attr.DETAIL_ID.nummer} schreiben?\n\nBestehende Werte der untersuchten Elemente werden ersetzt.",
                parent=self.win):
            return
        anzahl = cad.schreibe(self.ergebnis)
        messagebox.showinfo("Detailfinder", f"{anzahl} Elemente haben Detailtypen erhalten.", parent=self.win)


def zeige_detailfinder(parent: tk.Misc) -> DetailfinderFenster:
    return DetailfinderFenster(parent)
