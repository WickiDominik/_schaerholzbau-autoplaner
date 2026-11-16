# schaerholzbau Autoplaner

Cadwork-3D-Plugin der schaerholzbau AG. Es soll aus dem Hüllenmodell und den Bauteilaufbauten (BTA) automatisch die Details finden und einplanen, damit LignoAI danach nach den Betriebsvorgaben auskonstruieren kann.

Plan und Entscheide: [Implementierungsplan Planungskette LignoAI](https://claude.ai/artifact/THM2GACeFZmfgqLjiRuLPP). Kurzfassung in [docs/konzept.md](docs/konzept.md).

## Stand

| Phase | Inhalt | Stand |
|---|---|---|
| 0 | Plugin-Gerüst, Prüfung der Cadwork-API | umgesetzt |
| 1 | BTA-Datenmodell `bta.json`, Parser für den Bauteilkatalog-PDF | umgesetzt |
| 2 | Matcher: BTA den Hüllenelementen zuordnen | offen |
| 3 | Detailfinder: Punkt- und Liniendetails finden | offen |
| 4 | HSLU Detail Generator anbinden | offen |
| 5 | LignoAI, Dokwood-Export | offen |

## Bauteilkatalog in bta.json umwandeln

```powershell
python -m pip install pymupdf
python -m shb_autoplaner.bta "Bauteilaufbauten.pdf" -o bta.json
```

Die Ausgabe listet jeden gefundenen Aufbau mit Hinweisen (fehlender Code, Summe der Schichten passt nicht). Das Format beschreibt [shb_autoplaner/bta/schema/bta.schema.json](shb_autoplaner/bta/schema/bta.schema.json). Sobald Dokwood exportieren kann, ersetzt ein Adapter den PDF-Parser; das Format bleibt.

## Installation in Cadwork

Den Repo-Ordner als `_schaerholzbau-autoplaner` ins Cadwork-Plugin-Verzeichnis kopieren (z.B. `C:\ProgramData\Cadwork\Userprofil\<Version>\3d\Plugins\`) und Cadwork neu starten. Der Ordnername muss zum Einstieg `_schaerholzbau-autoplaner.py` passen.

Heute zeigt das Plugin nur, ob die Cadwork-Version alle Funktionen hat, die Matcher und Detailfinder brauchen (Kontakte, Raycasting, User-Attribute).

## Aufbau

```text
_schaerholzbau-autoplaner.py   Einstieg für Cadwork
plugin_info.xml                Name, Version, Datum
shb_autoplaner/
|- app/main.py                 Startfenster (Phase 0: API-Prüfung)
|- cadwork_api/api_check.py    benötigte Cadwork-Funktionen
|- common/config.py            Toleranzen (Dicke, Modell, Punkte)
|- common/attributes.py        User-Attribute für BTA und Details (Nummern noch abzugleichen)
|- bta/                        Datenmodell, Parser, Schema, Kommandozeile
|- matcher/                    Phase 2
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
