"""User-Attribute, in die der Autoplaner schreibt.

Die Nummern sind Vorschläge und müssen mit der Attributbelegung im Betrieb
abgeglichen werden, bevor der Matcher schreibt (Phase 2).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UserAttribut:
    nummer: int
    name: str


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
