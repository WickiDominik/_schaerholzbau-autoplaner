"""User-Attribute, in die der Autoplaner schreibt.

Der 900er-Bereich ist im Betrieb frei (Domi, 16.11.2026). Das BTA-Plugin nutzt
300–399 und liest den BTA-Namen eines Hüllenvolumens aus User-Attribut 13.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UserAttribut:
    nummer: int
    name: str


# vom BTA-Plugin (_bta-cadwork-plugin, fill_volume) gelesen: BTA-Name am Hüllenvolumen
BTA_PLUGIN_NAME = UserAttribut(13, "BTA-Name")

BTA_CODE = UserAttribut(901, "BTA")
BTA_AUSSENSEITE = UserAttribut(902, "BTA Aussenseite")
BTA_SICHERHEIT = UserAttribut(903, "BTA Zuordnung")
DETAIL_TYP = UserAttribut(910, "Detailtyp")
DETAIL_ID = UserAttribut(911, "Detail-ID")

ALLE = (BTA_CODE, BTA_AUSSENSEITE, BTA_SICHERHEIT, DETAIL_TYP, DETAIL_ID)

# Werte für BTA_SICHERHEIT
SICHER = "sicher"
VORGESCHLAGEN = "vorgeschlagen"
OFFEN = "offen"
