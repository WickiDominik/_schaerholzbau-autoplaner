"""Kommandozeile: Bauteilkatalog-PDF in bta.json umwandeln.

    python -m shb_autoplaner.bta katalog.pdf -o bta.json
"""

from __future__ import annotations

import argparse
import sys

from shb_autoplaner.bta.model import pruefe
from shb_autoplaner.bta.pdf_parser import lese_pdf


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bauteilkatalog (PDF) in bta.json umwandeln")
    parser.add_argument("pdf", help="Bauteilkatalog als PDF")
    parser.add_argument("-o", "--ausgabe", default="bta.json", help="Zieldatei (Vorgabe: bta.json)")
    args = parser.parse_args(argv)

    katalog = lese_pdf(args.pdf)
    for a in katalog.aufbauten:
        print(f"{a.schluessel:<12} {a.kategorie:<11} {a.gesamtdicke_mm} mm, {len(a.schichten)} Schichten  {a.bezeichnung}")
        for w in a.warnungen:
            print(f"    Hinweis: {w}")
    fehler = pruefe(katalog)
    for f in fehler:
        print(f"FEHLER: {f}")
    katalog.speichern(args.ausgabe)
    print(f"{len(katalog.aufbauten)} Aufbauten nach {args.ausgabe} geschrieben.")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
