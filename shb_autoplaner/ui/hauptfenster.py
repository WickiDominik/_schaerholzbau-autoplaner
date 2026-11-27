"""Hauptfenster des Autoplaners: ein geführter Ablauf in drei Schritten.

1. Bauteilaufbauten laden (BTA-Excel aus dem Projektordner)
2. BTA zuordnen (Matcher) und ins Modell schreiben
3. Details finden (Detailfinder) und Detailtypen schreiben

Aussehen wie im Toolcenter: Kopfband, Rahmen mit Titeln, Statuszeile und
Knöpfe unten rechts, "Schliessen" rot. Jeder Schritt kann auch direkt
angeklickt werden, z.B. Details suchen in einem Modell, das schon BTA hat.
"""

from __future__ import annotations

import traceback
import tkinter as tk
from pathlib import Path
from dataclasses import dataclass, field
from tkinter import messagebox, ttk

from shb_autoplaner.bta.model import BtaKatalog
from shb_autoplaner.cadwork_api.api_check import fehlende, pruefe_api
from shb_autoplaner.common import cadwork as cw
from shb_autoplaner.common.config import APP_TITEL
from shb_autoplaner.detailfinder.finder import Ergebnis
from shb_autoplaner.matcher.logik import HuellElement, Zuordnung
from shb_autoplaner.ui import einstellungen
from shb_autoplaner.ui.theme import (
    BG, BUTTON_VARIANTS, ERROR, FONT_BOLD, FONT_HINT, MUTED, PAD, SUCCESS, TEXT, WARNING, apply_theme,
    create_header, place_window,
)

STATUS_FARBEN = {"info": MUTED, "ok": SUCCESS, "warning": WARNING, "error": ERROR}
FENSTER_GROESSE = (1100, 760)
ICON_PFAD = Path(__file__).resolve().parents[2] / "icon.png"


@dataclass
class Sitzung:
    """Was die Schritte teilen."""

    dokument: dict = field(default_factory=dict)
    katalog: BtaKatalog | None = None
    excel_pfad: str = ""
    elemente: dict[int, HuellElement] = field(default_factory=dict)
    zuordnungen: dict[int, Zuordnung] = field(default_factory=dict)
    zuordnung_geschrieben: bool = False
    ergebnis: Ergebnis | None = None
    details_geschrieben: bool = False
    einstellungen: dict = field(default_factory=dict)

    @property
    def projekt_schluessel(self) -> str:
        return self.dokument.get("nummer") or self.dokument.get("pfad") or "ohne Projekt"


class Hauptfenster:
    SCHRITTE = (
        ("bta", "Bauteilaufbauten laden"),
        ("zuordnen", "BTA zuordnen"),
        ("details", "Details finden"),
    )

    def __init__(self, root: tk.Tk | tk.Toplevel | None = None):
        from shb_autoplaner.ui.schritt_bta import SchrittBta
        from shb_autoplaner.ui.schritt_details import SchrittDetails
        from shb_autoplaner.ui.schritt_zuordnen import SchrittZuordnen

        self.root = root or tk.Tk()
        apply_theme(self.root)
        self.root.title(APP_TITEL)
        self._icon_setzen()
        from shb_autoplaner.ui.fensterlage import get_window_geometry

        place_window(self.root, *FENSTER_GROESSE, offset=get_window_geometry(), min_size=(860, 600))
        self.root.report_callback_exception = self._unerwarteter_fehler
        self.root.protocol("WM_DELETE_WINDOW", self.schliessen)

        self.sitzung = Sitzung(dokument=cw.dokument(), einstellungen=einstellungen.laden())
        self.root.columnconfigure(0, weight=1)
        create_header(self.root, APP_TITEL,
                      "Bauteilaufbauten dem Hüllenmodell zuordnen und Punkt- und Liniendetails finden").grid(
            row=0, column=0, sticky="ew")

        body = ttk.Frame(self.root, padding=PAD)
        body.grid(row=1, column=0, sticky="nsew")
        self.root.rowconfigure(1, weight=1)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)

        self._projekt_rahmen(body).grid(row=0, column=0, sticky="ew")
        self._api_hinweis(body)
        self.schrittleiste = ttk.Frame(body)
        self.schrittleiste.grid(row=2, column=0, sticky="ew", pady=(10, 6))
        self.schritt_knoepfe: list[tk.Label] = []
        for i, (_, titel) in enumerate(self.SCHRITTE):
            knopf = tk.Label(self.schrittleiste, text=f"{i + 1}   {titel}", font=FONT_BOLD, padx=14, pady=6,
                             cursor="hand2", anchor="w")
            knopf.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0))
            knopf.bind("<Button-1>", lambda _e, n=i: self.zeige_schritt(n))
            self.schrittleiste.columnconfigure(i, weight=1)
            self.schritt_knoepfe.append(knopf)

        inhalt = ttk.Frame(body)
        inhalt.grid(row=3, column=0, sticky="nsew")
        inhalt.columnconfigure(0, weight=1)
        inhalt.rowconfigure(0, weight=1)
        self.schritte = [SchrittBta(inhalt, self), SchrittZuordnen(inhalt, self), SchrittDetails(inhalt, self)]
        for s in self.schritte:
            s.rahmen.grid(row=0, column=0, sticky="nsew")

        self._fusszeile(body).grid(row=4, column=0, sticky="ew", pady=(8, 0))
        self.aktuell = 0
        self.zeige_schritt(0)

    # ------------------------------------------------------------------ Aufbau
    def _projekt_rahmen(self, parent) -> ttk.LabelFrame:
        rahmen = ttk.LabelFrame(parent, text="Projekt", padding=(10, 4))
        d = self.sitzung.dokument
        zeilen = (("Projekt:", " ".join(t for t in (d.get("nummer"), d.get("name")) if t) or "–"),
                  ("Geöffnetes Modell:", d.get("pfad") or "–"))
        for r, (titel, wert) in enumerate(zeilen):
            ttk.Label(rahmen, text=titel).grid(row=r, column=0, sticky="w", padx=(0, 12))
            ttk.Label(rahmen, text=wert).grid(row=r, column=1, sticky="w")
        return rahmen

    def _api_hinweis(self, parent) -> None:
        try:
            fehlt = fehlende(pruefe_api())
        except Exception:
            fehlt = []
        if fehlt:
            text = ("Diese Cadwork-Version hat nicht alle Funktionen: "
                    + ", ".join(f"{p.modul}.{p.funktion}" for p in fehlt))
            ttk.Label(parent, text=text, foreground=ERROR, wraplength=900).grid(row=1, column=0, sticky="w",
                                                                                pady=(6, 0))

    def _fusszeile(self, parent) -> ttk.Frame:
        rahmen = ttk.Frame(parent)
        ttk.Separator(rahmen).pack(side=tk.TOP, fill=tk.X, pady=(0, 6))
        self.status = ttk.Label(rahmen, text="Bereit", foreground=MUTED)
        self.status.pack(side=tk.TOP, fill=tk.X)
        self.hinweis = ttk.Label(rahmen, text="", font=FONT_HINT, foreground=MUTED)
        self.hinweis.pack(side=tk.TOP, fill=tk.X, pady=(2, 6))
        ttk.Button(rahmen, text="Schliessen", style="Danger.TButton", command=self.schliessen).pack(
            side=tk.RIGHT, padx=(4, 0))
        self.weiter = ttk.Button(rahmen, text="Weiter ›", style="Primary.TButton", command=self.naechster)
        self.weiter.pack(side=tk.RIGHT, padx=(4, 0))
        self.zurueck = ttk.Button(rahmen, text="‹ Zurück", command=self.vorheriger)
        self.zurueck.pack(side=tk.RIGHT, padx=(4, 0))
        return rahmen

    # ------------------------------------------------------------------ Schritte
    def zeige_schritt(self, n: int) -> None:
        self.aktuell = n
        self.schritte[n].rahmen.tkraise()
        self.schritte[n].angezeigt()
        self.aktualisiere_leiste()
        self.zurueck.state(["disabled"] if n == 0 else ["!disabled"])
        letzter = n == len(self.schritte) - 1
        self.weiter.state(["disabled"] if letzter else ["!disabled"])
        self.hinweis.configure(text=self.schritte[n].HINWEIS)

    def naechster(self) -> None:
        if self.aktuell < len(self.schritte) - 1:
            self.zeige_schritt(self.aktuell + 1)

    def vorheriger(self) -> None:
        if self.aktuell > 0:
            self.zeige_schritt(self.aktuell - 1)

    def aktualisiere_leiste(self) -> None:
        for i, knopf in enumerate(self.schritt_knoepfe):
            fertig = self.schritte[i].fertig()
            titel = self.SCHRITTE[i][1]
            if i == self.aktuell:
                bg, fg = BUTTON_VARIANTS["primary"]
            elif fertig:
                bg, fg = "#e3efe0", SUCCESS
            else:
                bg, fg = BUTTON_VARIANTS["secondary"][0], TEXT
            knopf.configure(text=f"{'✓' if fertig else i + 1}   {titel}", bg=bg, fg=fg)

    # ------------------------------------------------------------------ Status und Fehler
    def setze_status(self, text: str, stufe: str = "info") -> None:
        self.status.configure(text=text, foreground=STATUS_FARBEN.get(stufe, MUTED))
        self.root.update_idletasks()

    def beschaeftigt(self, text: str) -> None:
        self.setze_status(text)
        self.root.configure(cursor="watch")
        self.root.update()

    def fertig(self) -> None:
        self.root.configure(cursor="")
        self.aktualisiere_leiste()

    def zeige_fehler(self, titel: str, fehler: BaseException) -> None:
        self.root.configure(cursor="")
        self.setze_status(f"{titel}: {fehler}", "error")
        details = "".join(traceback.format_exception(fehler)[-4:])
        messagebox.showerror(APP_TITEL, f"{titel}:\n{fehler}\n\n{details}", parent=self.root)

    def _unerwarteter_fehler(self, typ, wert, tb) -> None:
        self.zeige_fehler("Unerwarteter Fehler", wert)

    def speichere_einstellungen(self) -> None:
        einstellungen.speichern(self.sitzung.einstellungen)

    def _icon_setzen(self) -> None:
        """Plugin-Icon auch als Fenstersymbol zeigen (fehlt es, bleibt das Tk-Symbol)."""
        try:
            self._icon = tk.PhotoImage(file=str(ICON_PFAD))
            self.root.iconphoto(False, self._icon)
        except (tk.TclError, OSError):
            pass

    def schliessen(self) -> None:
        self.speichere_einstellungen()
        self.root.destroy()


def frage(parent, text: str) -> bool:
    return messagebox.askyesno(APP_TITEL, text, parent=parent)


def zeige_hauptfenster() -> None:
    fenster = Hauptfenster()
    fenster.root.configure(bg=BG)
    fenster.root.mainloop()
