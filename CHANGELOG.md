# Änderungen

## 0.3.0.0 – 2026-11-16

- Detailfinder (Phase 3): findet in den aktiven Hüllenvolumen Linien- und Punktdetails per Raycasting in Cadwork, mit 10 mm Toleranz für Lücken und Überschneidungen. Details zwischen drei Bauteilen, die sich nicht alle berühren (AW EG, Decke, AW OG), werden ein Detail.
- Gleiche Details werden zu Detailtypen zusammengefasst (Lagen, BTA, Winkel); Fenster zum Prüfen und Zeigen in Cadwork, Export als JSON, User-Attribute 910 (Detailtyp) und 911 (Detail-ID).
- API-Prüfung im Startfenster auf die tatsächlich genutzten Funktionen angepasst.

## 0.2.0.0 – 2026-11-16

- Matcher (Phase 2): ordnet aktiven Hüllenvolumen einen BTA aus dem BTA-Excel zu (Lage, Neigung, Dicke, Name), Dialog zum Prüfen und Korrigieren, schreibt User-Attribut 13 für das BTA-Plugin sowie 901–903.
- Leser für das BTA-Excel (Versionen "Übersicht", "Projektdaten", "Hauptseite"), auch über die Kommandozeile.
- `bta.json`: neue Felder Neigung, wirksame Dicke, CAD-Material, Hauptschicht.

## 0.1.0.0 – 2026-11-16

- Plugin-Gerüst mit Startfenster, das die benötigten Cadwork-Funktionen prüft (Phase 0).
- Datenmodell `bta.json` mit Schema und Prüfung (Phase 1).
- Parser für den Bauteilkatalog-PDF mit Kommandozeile `python -m shb_autoplaner.bta` (Phase 1).
