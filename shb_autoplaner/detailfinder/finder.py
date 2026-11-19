"""Detailfinder ohne Cadwork: Quader rein, Linien- und Punktdetails mit Detailtypen raus."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from shb_autoplaner.common.config import TOLERANZEN, Toleranzen
from shb_autoplaner.detailfinder.details import (
    Detail,
    bilde_liniendetails,
    bilde_punktdetails,
    element_lage,
    typisiere,
)
from shb_autoplaner.detailfinder.geometrie import Quader, Vektor
from shb_autoplaner.detailfinder.kontakte import Fortschritt, Kontakt, Strahlwerfer, finde_kontakte

FORMAT = "shb-autoplaner-details"
VERSION = 1


@dataclass
class Ergebnis:
    quader: dict[int, Quader]
    kontakte: list[Kontakt]
    linien: list[Detail]
    punkte: list[Detail]
    typen: dict[str, str] = field(default_factory=dict)

    @property
    def details(self) -> list[Detail]:
        return self.linien + self.punkte

    @property
    def flaechenkontakte(self) -> list[Kontakt]:
        return [k for k in self.kontakte if k.art == "flaeche"]

    def je_element(self) -> dict[int, tuple[list[str], list[str]]]:
        """Element → (Detailtypen, Detail-IDs), sortiert, für die User-Attribute 910/911."""
        typen: dict[int, set[str]] = {}
        ids: dict[int, set[str]] = {}
        for d in self.details:
            for e in d.elemente:
                typen.setdefault(e, set()).add(d.typ)
                ids.setdefault(e, set()).add(d.detail_id)
        return {e: (sorted(typen[e]), sorted(ids[e])) for e in typen}

    def anzahl_je_typ(self) -> dict[str, int]:
        zahl: dict[str, int] = {}
        for d in self.details:
            zahl[d.typ] = zahl.get(d.typ, 0) + 1
        return dict(sorted(zahl.items()))

    def to_dict(self) -> dict:
        def v(p: Vektor | None):
            return None if p is None else [round(c, 1) for c in p]

        def r(p: Vektor | None):
            return None if p is None else [round(c, 4) for c in p]

        linien_ids = [d.detail_id for d in self.linien]
        return {
            "format": FORMAT,
            "version": VERSION,
            "elemente": [
                {"id": q.element_id, "name": q.name, "bta": q.bta, "lage": element_lage(q),
                 "dicke_mm": round(q.dicke, 1)}
                for q in self.quader.values()
            ],
            "typen": [
                {"typ": t, "schluessel": s, "anzahl": self.anzahl_je_typ().get(t, 0)} for t, s in self.typen.items()
            ],
            "details": [
                {
                    "id": d.detail_id,
                    "typ": d.typ,
                    "art": d.art,
                    "elemente": d.elemente,
                    "lage": v(d.lage),
                    "start": v(d.start),
                    "ende": v(d.ende),
                    "richtung": r(d.richtung),
                    "laenge_mm": d.laenge if d.art == "linie" else None,
                    "linien": [linien_ids[i] for i in d.linien],
                    "kontakte": [{"a": k.a, "b": k.b, "luecke_mm": k.luecke_max} for k in d.kontakte],
                }
                for d in self.details
            ],
            "flaechenkontakte": [{"a": k.a, "b": k.b, "breite_mm": k.breite} for k in self.flaechenkontakte],
        }

    def speichern(self, pfad: str | Path) -> None:
        Path(pfad).write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def finde_details(quader: list[Quader], strahl: Strahlwerfer | None = None,
                  tol: Toleranzen = TOLERANZEN, fortschritt: Fortschritt | None = None) -> Ergebnis:
    nach_id = {q.element_id: q for q in quader}
    kontakte = finde_kontakte(quader, strahl, tol, fortschritt)
    linien = bilde_liniendetails(kontakte, nach_id, tol)
    punkte = bilde_punktdetails(linien, nach_id, tol)
    ergebnis = Ergebnis(nach_id, kontakte, linien, punkte)
    ergebnis.typen = typisiere(ergebnis.details, nach_id, tol)
    return ergebnis
