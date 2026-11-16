# Konzept Autoplaner

Ausführlicher Plan mit Entscheiden und offenen Fragen: [Implementierungsplan Planungskette LignoAI](https://claude.ai/artifact/THM2GACeFZmfgqLjiRuLPP).

## Kette

1. **Dokwood** (Webplattform von schaerholzbau und Gump & Meier für die Bauteilfreigabe) liefert die Bauteilaufbauten (BTA). Bis Dokwood exportieren kann, liest `shb_autoplaner.bta` den Bauteilkatalog-PDF.
2. **Matcher** (Cadwork) ordnet jedem Element des Hüllenmodells einen BTA zu und schreibt BTA, Aussenseite und Sicherheit der Zuordnung als User-Attribute.
3. **Detailfinder** (Cadwork) findet Liniendetails (Kontaktkante zweier Elemente, z.B. Geschossübergang) und Punktdetails (Knoten aus drei oder mehr Elementen, z.B. AW EG, AW 1.OG und Decke). Erkennung mit Raycasting und einstellbarer Toleranz, damit ungenaue Modelle mit Lücken funktionieren; die Kontaktfunktionen von Cadwork sind nur Vorfilter.
4. **HSLU Detail Generator** erzeugt je Detailtyp ein parametrisches Detail und plant es entlang der Ausbreitung ins Modell.
5. **LignoAI** konstruiert nach den Betriebsvorgaben aus.

## Detailtyp

Art + Topologie + beide BTA sortiert + Winkelklasse, z.B. `Linie|Wand-Decke|AW 1.1|DE 11.1|90`. Gleiche Typen werden im Projekt gleich gelöst.

## Schichten und Ebenen

`bta.json` führt die Schichten in der Reihenfolge des Katalogs (Aussenwand und Dach aussen nach innen, Decke oben nach unten). Schichten in derselben Ebene, etwa Konstruktionsholz und Dämmung dazwischen, haben dieselbe Ebenen-Nummer; die Gesamtdicke ist die Summe der Ebenen. Die Funktion jeder Schicht (tragend, Dämmung, luftdicht, ...) leitet der Parser aus dem Materialtext ab; sie ist eine Vorgabe und kann im JSON korrigiert werden.

## Cadwork-API

Alle benötigten Funktionen sind in cwapi3d 32 (Cadwork SP 2025) vorhanden: `get_elements_in_contact`, `get_element_contact_vertices`, `get_element_contact_facets`, `cast_ray_and_get_element_intersections`, `get_element_facets`, `set_user_attribute`. Das Startfenster prüft das bei jeder Installation.
