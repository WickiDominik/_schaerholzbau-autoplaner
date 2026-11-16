"""Zentrale Einstellungen des Autoplaners."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Toleranzen:
    """Toleranzen in Millimeter (Cadwork rechnet in mm)."""

    # Matcher: erlaubte Abweichung Elementdicke zu BTA-Gesamtdicke
    dicke_mm: float = 2.0
    # Matcher: erlaubte Abweichung der Neigung in Grad (Dach gegen BTA-Neigung)
    neigung_grad: float = 2.0
    # Matcher: Neigung, ab der ein Element als Wand (>= 90 - x) bzw. Decke (<= x) gilt
    lage_grad: float = 5.0
    # Detailfinder: Strahlradius und Lückenbreite, die noch als Anschluss gilt
    modell_mm: float = 10.0
    # Detailfinder: Punkte näher als dieser Abstand werden zusammengefasst
    punkt_mm: float = 1.0
    # Detailfinder: Strahlabstand auf einer Kontaktfläche und Höchstzahl Strahlen je Richtung
    raster_mm: float = 200.0
    strahlen_max: int = 40
    # Detailfinder: Radius des Strahlzylinders in Cadwork
    strahl_radius_mm: float = 1.0
    # Detailfinder: Winkel zwischen Bauteilen werden für den Detailtyp darauf gerundet
    winkel_raster_grad: float = 5.0


TOLERANZEN = Toleranzen()

APP_TITEL = "schaerholzbau Autoplaner"
