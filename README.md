# schaerholzbau Autoplaner

<img src="docs/bilder/logo.png" alt="Autoplaner-Logo" width="96">

Cadwork-3D-Plugin der schaerholzbau AG. Es soll aus dem Hüllenmodell und den Bauteilaufbauten (BTA) automatisch die Details finden und einplanen, damit LignoAI danach nach den Betriebsvorgaben auskonstruieren kann.

Plan und Entscheide: [Implementierungsplan Planungskette LignoAI](https://claude.ai/artifact/THM2GACeFZmfgqLjiRuLPP). Kurzfassung in [docs/konzept.md](docs/konzept.md).

## Stand

| Phase | Inhalt | Stand |
|---|---|---|
| 0 | Plugin-Gerüst, Prüfung der Cadwork-API | umgesetzt |
| 1 | BTA-Datenmodell `bta.json`, Leser für BTA-Excel und Bauteilkatalog-PDF | umgesetzt |
| 2 | BTA den Hüllen zuweisen, MLC-Schichtaufbau setzen (BTA später per API aus Dokwood) | umgesetzt, MLC in Cadwork noch zu prüfen |
| 3 | Detailfinder: Punkt- und Liniendetails finden | umgesetzt, an einem echten Hüllenmodell noch zu prüfen |
| 4 | HSLU Detail Generator anbinden | offen |
| 5 | LignoAI, Dokwood-Export | offen |

## Bedienung in Cadwork

Der Autoplaner öffnet ein Fenster im Design des Toolcenters. Oben stehen Projekt und Modell, darunter die drei Schritte. Jeder Schritt lässt sich auch direkt anklicken; erledigte Schritte bekommen ein Häkchen.

### 1 Bauteilaufbauten laden

![Schritt 1](docs/bilder/1_bauteilaufbauten.png)

Der Autoplaner sucht im Ordner der .3d-Datei und im Projektordner darüber (3 Ebenen tief) nach Excel-Dateien mit "BTA" oder "Bauteil" im Namen und wählt das neueste. Das zuletzt geladene Excel merkt er sich je Projekt. Sonst "Durchsuchen …". Das Excel muss gespeichert und geschlossen sein (Vorlage aus dem [BTA-Plugin](https://github.com/WickiDominik/_bta-cadwork-plugin), Versionen "Übersicht", "Projektdaten", "Hauptseite"). Später kommen die Aufbauten per API direkt aus Dokwood.

### 2 BTA zuweisen

![Schritt 2](docs/bilder/2_zuordnen.png)

Links steht eine Zeile pro BTA mit der Zahl der Hüllen, die ihn schon haben, rechts der MLC-Schichtaufbau, der aus dem gewählten BTA entsteht.

1. BTA in der Liste wählen.
2. In Cadwork die Hüllen dazu aktivieren. Unten steht laufend, wie viele Elemente aktiv sind.
3. "Aktive Hüllen → BTA" drücken. Passen Lage oder Dicke nicht (±2 mm), fragt der Autoplaner nach.

Das schreibt sofort ins Modell:

- User-Attribut **13** = BTA-Name (das BTA-Plugin liest es in `fill_volume`), **901** BTA, **902** Aussenseite (`+zl`/`-zl`), **903** "sicher"
- den **MLC-Schichtaufbau** an der Hülle (abschaltbar). Der MLC heisst wie der BTA und hat eine Schicht pro Ebene des BTA-Excels (Dicke = Summe der wirksamen Dicken, Typ Tragwerk, Lattung, Platte, Luft oder Bekleidung, Material = CAD-Material). Wand, Decke und Dach bekommen je einen MLC vom passenden Cadwork-Typ (Rahmenbau oder massiv, wenn kein Holz-Tragwerk bzw. BSP/CLT). Gibt es den MLC schon mit gleich vielen Schichten, wird er nachgeführt, sonst kommt "AW EG (2)" dazu. Fehlende Materialien werden angelegt. Nur Cadwork-Hüllen (Wand, Decke, Dach) können einen MLC tragen.

Doppelklick auf einen BTA oder "Zugewiesene zeigen" aktiviert seine Hüllen. "Zuweisung entfernen" löscht die Attribute der aktiven Elemente (der MLC bleibt). "Automatisch vorschlagen …" vergleicht die aktiven Hüllen mit den BTA (Lage, Neigung, Dicke, Name) und übernimmt auf Wunsch die sicheren Treffer.

### 3 Details finden

![Schritt 3](docs/bilder/3_details.png)

"Details suchen" untersucht die gefilterten Hüllenvolumen. Für jedes Paar, das sich bis auf die Modelltoleranz nähert, wirft der Detailfinder ein Raster von Strahlen (alle 200 mm, höchstens 40 je Richtung) mit `cast_ray_and_get_element_intersections` gegen die echte Geometrie. Ein Strahl zählt als Kontakt, wenn zwischen den Elementen höchstens die **Modelltoleranz** (Vorgabe 10 mm, im Fenster einstellbar) Lücke liegt oder sie sich überschneiden. In Cadwork 2026 dauert ein Strahl rund 0,05 ms.

- **Liniendetails**: parallele Kontakte, die ein Element teilen und höchstens um dessen Dicke versetzt sind. AW EG, Decke und AW OG ergeben so einen Geschossübergang, obwohl sich die Wände nicht berühren.
- **Punktdetails**: wo Enden von Liniendetails verschiedener Richtung zusammentreffen (Gebäudeecke, Innenwandstoss).
- **Detailtypen** (`L01`, `P01` …): gleiche Art, Lagen, BTA und Winkel (5°-Raster). Jedes Detail hat eine ID wie `L01-003`. Elemente ohne BTA erscheinen als `?`.

Typ oder Detail wählen und "In Cadwork zeigen". "JSON speichern …" schreibt alle Details neben die .3d-Datei (Grundlage für den HSLU Detail Generator). "Detailtypen schreiben" setzt User-Attribut **910** (Detailtypen) und **911** (Detail-IDs).

Grenzen: Elemente, die sich nur an einer Kante berühren, gelten nicht als Kontakt.

## BTA-Excel oder Bauteilkatalog in bta.json umwandeln

```powershell
python -m shb_autoplaner.bta "BTA_Projekt.xlsm" -o bta.json
python -m pip install pymupdf   # nur für PDF
python -m shb_autoplaner.bta "Bauteilaufbauten.pdf" -o bta.json
```

Unterstützt sind die Excel-Versionen mit Übersichtsseite "Übersicht", "Projektdaten" oder "Hauptseite". Die Ausgabe listet jeden Aufbau mit Hinweisen. Das Format beschreibt [shb_autoplaner/bta/schema/bta.schema.json](shb_autoplaner/bta/schema/bta.schema.json).

## Installation in Cadwork

Den Repo-Ordner als `_schaerholzbau-autoplaner` in den API-Ordner des Cadwork-Userprofils kopieren (z.B. `...\USERPROFIL_2026\3d\API.x64\`) und Cadwork neu starten. Der Ordnername muss zum Einstieg `_schaerholzbau-autoplaner.py` passen.

Fehlt in der Cadwork-Version eine benötigte Funktion, zeigt das Fenster das rot unter dem Projekt an.

## Aufbau

```text
_schaerholzbau-autoplaner.py   Einstieg für Cadwork
plugin_info.xml                Name, Version, Datum
shb_autoplaner/
|- app/main.py                 Start: öffnet das Hauptfenster
|- cadwork_api/api_check.py    benötigte Cadwork-Funktionen
|- common/cadwork.py           Zugriff auf die Cadwork-API (lädt cadwork vor jedem Aufruf), Element-Filter
|- common/config.py            Toleranzen (Dicke, Modell, Punkte)
|- common/attributes.py        User-Attribute: 13 (BTA-Plugin), 901–911 (Autoplaner)
|- bta/                        Datenmodell, Excel- und PDF-Leser, Schema, Kommandozeile
|- matcher/                    Phase 2: logik.py (Vorschläge, Passung), cadwork_adapter.py
|- mlc/                        MLC-Schichtaufbau aus dem BTA: logik.py, cadwork_adapter.py
|- ui/                         Hauptfenster mit den drei Schritten, Design aus dem Toolcenter (theme.py)
|- vendor/pylightxl            Excel lesen (MIT, wie im BTA-Plugin)
|- detailfinder/               Phase 3: geometrie, kontakte, details, finder, cadwork_adapter
`- tests/unit/                 automatische Tests
```

Projektdaten (PDF, IFC, .3d) gehören nicht ins Repo.

## Entwicklung

```powershell
python -m unittest discover -s shb_autoplaner/tests/unit -p "test_*.py"
ruff check .
```

Jeder Pull Request wird auf GitHub mit Python 3.12 (Cadwork SP 2025) und 3.14 (SP 2026) geprüft.
