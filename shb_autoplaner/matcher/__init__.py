"""Matcher (Phase 2): ordnet den Hüllenelementen einen Bauteilaufbau (BTA) zu.

Noch nicht umgesetzt. Ablauf laut Plan:
1. Hüllenelemente lesen, Kategorie aus der Lage bestimmen (stehend = Wand,
   liegend = Decke, geneigt = Dach).
2. Dicke mit der BTA-Gesamtdicke vergleichen (Toleranz in common.config),
   Name oder Material als Hinweis nutzen.
3. Aussenseite bestimmen und alles als User-Attribute schreiben
   (Nummern in common.attributes).
"""
