# Änderungen

## 0.5.4.0 – 2026-11-27

- Neues Logo (shb / Dach / AUTO, in der Art des Toolcenter-Icons): `icon.png` für das Plugin-Menü in Cadwork, auch als Fenstersymbol. Vorlage als SVG unter `docs/bilder/logo.svg`.

## 0.5.3.0 – 2026-11-19

- Details suchen viel schneller bei grossen Auswahlen: Paare werden über eine sortierte Bounding-Box-Suche gebildet statt jedes Element mit jedem zu vergleichen (5000 Elemente: unter 1 s statt Minuten).
- Linien, Flächen (z.B. Gebäudeschnitte), Bemassungen, Texte, Achsen, Container, Hilfselemente und flache Elemente (Dicke unter 1 mm) werden nicht geprüft.
- Neu "Nur Elemente mit BTA" (Standard an): bei "Alle Elemente" werden Stäbe und Platten ohne BTA übersprungen.
- Fortschritt mit Restzeit in der Statuszeile; "Details suchen" wird während der Suche zu "Abbrechen".

## 0.5.2.0 – 2026-11-19

- Fehler behoben: Zuweisen mit MLC brach ab mit "type object 'cadwork.multi_layer' has no attribute 'framedWall'". Cadwork 2026 nennt die Typen framed_wall, solid_floor usw. (die Doku schreibt framedWall). Der Autoplaner findet jetzt beide Schreibweisen.

## 0.5.1.0 – 2026-11-19

- Fehler behoben: "Details suchen" brach mit "Nullvektor hat keine Richtung" ab, wenn Cadwork für eine Hülle keine Elementachse liefert. Die Achsen werden dann aus den Eckpunkten bestimmt (Dicke = kleinste Ausdehnung).
- MLC: Cadwork nimmt einen Mehrschichtaufbau nur an, wenn die Hülle denselben Typ hat. Die Hülle wird deshalb vor dem Setzen auf den Typ des MLC umgestellt (z.B. Wand → Rahmenbauwand, Decke → Massivdecke). Danach liest der Autoplaner den MLC zurück und meldet Hüllen, an denen er nicht angekommen ist; die Ansicht wird neu gezeichnet.

## 0.5.0.0 – 2026-11-19

- Schritt 2 neu: eine Zeile pro BTA; BTA wählen, Hüllen in Cadwork aktivieren, "Aktive Hüllen → BTA". Schreibt sofort ins Modell, mit Rückfrage, wenn Lage oder Dicke nicht passen. Anzeige der aktiven Elemente, Zahl der Hüllen je BTA, Zugewiesene zeigen, Zuweisung entfernen.
- MLC-Schichtaufbau an der Hülle: aus den Ebenen des BTA-Excels wird ein Cadwork-Mehrschichtaufbau (Name = BTA) gebildet oder nachgeführt und an Wand-, Decken- und Dachhüllen gesetzt; Vorschau im Fenster.
- Die automatische Zuordnung bleibt als "Automatisch vorschlagen …" mit Übernahme der sicheren Treffer.

## 0.4.0.0 – 2026-11-17

- Fehler behoben: "TypeError: Unregistered type : point_3d" beim Detailfinder in Cadwork 2026. Alle Cadwork-Aufrufe laufen jetzt über `common/cadwork.py`, das vorher `cadwork` lädt.
- Ein Hauptfenster mit geführtem Ablauf statt Startfenster und zwei Einzelfenstern: 1 Bauteilaufbauten laden, 2 BTA zuordnen, 3 Details finden. Design (Kopfband, Farben, Knöpfe, Statuszeile) aus dem Toolcenter.
- BTA-Excel wird im Projektordner gesucht und je Projekt gemerkt; Element-Filter (aktive, sichtbare, alle) wie im Toolcenter; Modelltoleranz im Fenster einstellbar.
- Fehler erscheinen in der Statuszeile und als Meldung statt nur in der Konsole.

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
