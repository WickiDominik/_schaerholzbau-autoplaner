"""Start des Autoplaners in Cadwork: öffnet das Hauptfenster mit den drei Schritten."""

from __future__ import annotations


def cadwork_menu() -> None:
    from shb_autoplaner.ui.hauptfenster import zeige_hauptfenster

    zeige_hauptfenster()
