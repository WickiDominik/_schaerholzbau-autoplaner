"""Startfenster des Autoplaners in Cadwork.

Zeigt, ob die Cadwork-API alle benötigten Funktionen hat, und startet den
Matcher (Phase 2) und den Detailfinder (Phase 3).
"""

from __future__ import annotations

from shb_autoplaner.cadwork_api.api_check import fehlende, pruefe_api
from shb_autoplaner.common.config import APP_TITEL


def _api_text() -> str:
    punkte = pruefe_api()
    zeilen = [f"{'OK ' if p.vorhanden else 'FEHLT'}  {p.modul}.{p.funktion}  ({p.zweck})" for p in punkte]
    fehlt = fehlende(punkte)
    kopf = "Alle benötigten Cadwork-Funktionen sind vorhanden." if not fehlt else (
        f"{len(fehlt)} Cadwork-Funktion(en) fehlen. Matcher und Detailfinder laufen so nicht."
    )
    return kopf + "\n\n" + "\n".join(zeilen)


def cadwork_menu() -> None:
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title(APP_TITEL)
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)

    ttk.Label(frame, text=APP_TITEL, font=("Segoe UI", 14, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Prüfung der Cadwork-Version").pack(anchor="w", pady=(0, 8))

    text = tk.Text(frame, width=100, height=14, wrap="none")
    text.insert("1.0", _api_text())
    text.configure(state="disabled")
    text.pack(fill="both", expand=True)

    knoepfe = ttk.Frame(frame)
    knoepfe.pack(fill="x", pady=(8, 0))
    def matcher_oeffnen() -> None:
        from shb_autoplaner.matcher.fenster import zeige_matcher

        zeige_matcher(root)

    ttk.Button(knoepfe, text="Matcher: BTA zuordnen", command=matcher_oeffnen).pack(side="left")
    def detailfinder_oeffnen() -> None:
        from shb_autoplaner.detailfinder.fenster import zeige_detailfinder

        zeige_detailfinder(root)

    ttk.Button(knoepfe, text="Detailfinder: Details suchen", command=detailfinder_oeffnen).pack(side="left", padx=8)
    ttk.Button(knoepfe, text="Schliessen", command=root.destroy).pack(side="right")

    root.mainloop()
