"""Detailfinder (Phase 3): findet Punkt- und Liniendetails im Hüllenmodell.

- geometrie: Quader (Hüllenvolumen), Strahltest
- kontakte: Kontakte per Raycasting, mit Lücken und Überschneidungen bis zur Modelltoleranz
- details: Linien- und Punktdetails, Detailtypen
- finder: Ablauf und JSON-Ausgabe
- cadwork_adapter: Anbindung an Cadwork; Oberfläche in shb_autoplaner/ui/schritt_details.py
"""
