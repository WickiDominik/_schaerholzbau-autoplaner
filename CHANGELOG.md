# Änderungen

## 0.2.0.0 – 2026-11-16

- Matcher (Phase 2): ordnet aktiven Hüllenvolumen einen BTA aus dem BTA-Excel zu (Lage, Neigung, Dicke, Name), Dialog zum Prüfen und Korrigieren, schreibt User-Attribut 13 für das BTA-Plugin sowie 901–903.
- Leser für das BTA-Excel (Versionen "Übersicht", "Projektdaten", "Hauptseite"), auch über die Kommandozeile.
- `bta.json`: neue Felder Neigung, wirksame Dicke, CAD-Material, Hauptschicht.

## 0.1.0.0 – 2026-11-16

- Plugin-Gerüst mit Startfenster, das die benötigten Cadwork-Funktionen prüft (Phase 0).
- Datenmodell `bta.json` mit Schema und Prüfung (Phase 1).
- Parser für den Bauteilkatalog-PDF mit Kommandozeile `python -m shb_autoplaner.bta` (Phase 1).
