# Konzept Autoplaner

Ausführlicher Plan mit Entscheiden und offenen Fragen: [Implementierungsplan Planungskette LignoAI](https://claude.ai/artifact/THM2GACeFZmfgqLjiRuLPP).

## Kette

1. **Dokwood** (Webplattform von schaerholzbau und Gump & Meier für die Bauteilfreigabe) liefert die Bauteilaufbauten (BTA). Heute kommen sie aus dem BTA-Excel des Projekts; `shb_autoplaner.bta` liest auch den Bauteilkatalog-PDF. Dokwood exportiert bereits ein "buildup"-JSON (Beispiel im BTA-Plugin-Repo), das BTA-Plugin liest es schon; ein Adapter für den Autoplaner folgt.
2. **Matcher** (Cadwork) ordnet jedem Volumen des Hüllenmodells einen BTA aus dem BTA-Excel zu und schreibt den Namen in User-Attribut 13. Damit kann das bestehende BTA-Plugin (`_bta-cadwork-plugin`, `fill_volume`) die Schichten direkt ins Volumen modellieren. Zusätzlich: 901 BTA, 902 Aussenseite, 903 Sicherheit der Zuordnung.
3. **Detailfinder** (Cadwork) findet Liniendetails (Kontaktkante zweier Elemente, z.B. Geschossübergang) und Punktdetails (Knoten aus drei oder mehr Elementen, z.B. AW EG, AW 1.OG und Decke). Erkennung mit Raycasting und einstellbarer Toleranz, damit ungenaue Modelle mit Lücken funktionieren; als Vorfilter dienen die um die Toleranz vergrösserten Bounding-Boxen.
4. **HSLU Detail Generator** erzeugt je Detailtyp ein parametrisches Detail und plant es entlang der Ausbreitung ins Modell.
5. **LignoAI** konstruiert nach den Betriebsvorgaben aus.

## Detailtyp

Art + Topologie + beide BTA sortiert + Winkelklasse, z.B. `Linie|Wand-Decke|AW 1.1|DE 11.1|90`. Gleiche Typen werden im Projekt gleich gelöst.

## Schichten und Ebenen

`bta.json` führt die Schichten in der Reihenfolge des Katalogs (Aussenwand und Dach aussen nach innen, Decke oben nach unten). Schichten in derselben Ebene, etwa Konstruktionsholz und Dämmung dazwischen, haben dieselbe Ebenen-Nummer; die Gesamtdicke ist die Summe der Ebenen. Die Funktion jeder Schicht (tragend, Dämmung, luftdicht, ...) leitet der Parser aus dem Materialtext ab; sie ist eine Vorgabe und kann im JSON korrigiert werden.

## Cadwork-API

Alle benötigten Funktionen sind in cwapi3d 32 (Cadwork SP 2025) vorhanden, u.a. `cast_ray_and_get_element_intersections`, `get_element_vertices` und `set_user_attribute`. Das Hauptfenster prüft das bei jedem Start. Vor jedem Aufruf muss `cadwork` geladen sein, sonst kennt Python den Typ `point_3d` nicht.
