# schaerholzbau Autoplaner

Cadwork-3D-Plugin der schaerholzbau AG. Es soll aus dem Hüllenmodell und den Bauteilaufbauten (BTA) automatisch die Details finden und einplanen, damit LignoAI danach nach den Betriebsvorgaben auskonstruieren kann.

Plan und Entscheide: [Implementierungsplan Planungskette LignoAI](https://claude.ai/artifact/THM2GACeFZmfgqLjiRuLPP). Kurzfassung in [docs/konzept.md](docs/konzept.md).

## Stand

| Phase | Inhalt | Stand |
|---|---|---|
| 0 | Plugin-Gerüst, Prüfung der Cadwork-API | umgesetzt |
| 1 | BTA-Datenmodell `bta.json`, Leser für BTA-Excel und Bauteilkatalog-PDF | umgesetzt |
| 2 | Matcher: BTA aus dem BTA-Excel den Hüllenelementen zuordnen | umgesetzt, in Cadwork noch nicht getestet |
| 3 | Detailfinder: Punkt- und Liniendetails finden | offen |
| 4 | HSLU Detail Generator anbinden | offen |
| 5 | LignoAI, Dokwood-Export | offen |

## Matcher (Phase 2)

Der Matcher liest das BTA-Excel des Projekts (Vorlage aus dem [BTA-Plugin](https://github.com/WickiDominik/_bta-cadwork-plugin)) und ordnet jedem aktiven Hüllenvolumen einen BTA zu:

1. Hüllenvolumen in Cadwork aktivieren, Autoplaner starten, "Matcher: BTA zuordnen".
2. BTA-Excel wählen (gespeichert und geschlossen; liegt es nur in OneDrive, zuerst lokal speichern).
3. "Aktive Elemente zuordnen": Der Matcher vergleicht Lage (Wand, Decke, Dach), Neigung (Spalte "Neigung" im Excel), Dicke des Volumens (Toleranz ±2 mm) und Name bzw. Gruppe mit den BTA-Blättern.
   - grün **sicher**: genau ein BTA passt, der Name ist eindeutig oder Attribut 13 war schon gesetzt
   - gelb **vorgeschlagen**: mehrere BTA passen (z.B. zwei Innenwände mit 174 mm); der beste steht vorne
   - rot **offen**: kein BTA passt
4. Zeilen prüfen, bei Bedarf unten einen BTA wählen und "Setzen" (gilt dann als sicher).
5. "Zuordnung schreiben":
   - User-Attribut **13** = BTA-Name, nur bei "sicher". Das BTA-Plugin liest es in `fill_volume` und modelliert die Schichten ins Volumen.
   - **901** BTA, **902** Aussenseite (`+zl`/`-zl`: Seite der ersten Schicht; Aussenwand von der Gebäudemitte weg, Dach und Decke oben), **903** Zuordnung (sicher, vorgeschlagen, offen).

Die Logik steckt in `matcher/logik.py` und läuft ohne Cadwork; Toleranzen in `common/config.py`.

## BTA-Excel oder Bauteilkatalog in bta.json umwandeln

```powershell
python -m shb_autoplaner.bta "BTA_Projekt.xlsm" -o bta.json
python -m pip install pymupdf   # nur für PDF
python -m shb_autoplaner.bta "Bauteilaufbauten.pdf" -o bta.json
```

Unterstützt sind die Excel-Versionen mit Übersichtsseite "Übersicht", "Projektdaten" oder "Hauptseite". Die Ausgabe listet jeden Aufbau mit Hinweisen. Das Format beschreibt [shb_autoplaner/bta/schema/bta.schema.json](shb_autoplaner/bta/schema/bta.schema.json).

## Installation in Cadwork

Den Repo-Ordner als `_schaerholzbau-autoplaner` ins Cadwork-Plugin-Verzeichnis kopieren (z.B. `C:\ProgramData\Cadwork\Userprofil\<Version>\3d\Plugins\`) und Cadwork neu starten. Der Ordnername muss zum Einstieg `_schaerholzbau-autoplaner.py` passen.

Das Startfenster zeigt, ob die Cadwork-Version alle Funktionen hat, die Matcher und Detailfinder brauchen (Kontakte, Raycasting, User-Attribute), und öffnet den Matcher.

## Aufbau

```text
_schaerholzbau-autoplaner.py   Einstieg für Cadwork
plugin_info.xml                Name, Version, Datum
shb_autoplaner/
|- app/main.py                 Startfenster (Phase 0: API-Prüfung)
|- cadwork_api/api_check.py    benötigte Cadwork-Funktionen
|- common/config.py            Toleranzen (Dicke, Modell, Punkte)
|- common/attributes.py        User-Attribute: 13 (BTA-Plugin), 901–911 (Autoplaner)
|- bta/                        Datenmodell, Excel- und PDF-Leser, Schema, Kommandozeile
|- matcher/                    Phase 2: logik.py, cadwork_adapter.py, fenster.py
|- vendor/pylightxl            Excel lesen (MIT, wie im BTA-Plugin)
|- detailfinder/               Phase 3
`- tests/unit/                 automatische Tests
```

Projektdaten (PDF, IFC, .3d) gehören nicht ins Repo.

## Entwicklung

```powershell
python -m unittest discover -s shb_autoplaner/tests/unit -p "test_*.py"
ruff check .
```

Jeder Pull Request wird auf GitHub mit Python 3.12 (Cadwork SP 2025) und 3.14 (SP 2026) geprüft.
