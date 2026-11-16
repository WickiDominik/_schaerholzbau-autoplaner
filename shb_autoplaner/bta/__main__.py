"""Kommandozeile: BTA-Excel oder Bauteilkatalog-PDF in bta.json umwandeln.

    python -m shb_autoplaner.bta BTA_Projekt.xlsm -o bta.json
    python -m shb_autoplaner.bta katalog.pdf -o bta.json
"""

from __future__ import annotations

import argparse
import sys

from shb_autoplaner.bta.model import pruefe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="BTA-Excel oder Bauteilkatalog (PDF) in bta.json umwandeln")
    parser.add_argument("quelle", help="BTA-Excel (.xlsm/.xlsx) oder Bauteilkatalog (.pdf)")
    parser.add_argument("-o", "--ausgabe", default="bta.json", help="Zieldatei (Vorgabe: bta.json)")
    args = parser.parse_args(argv)

    if args.quelle.lower().endswith(".pdf"):
        from shb_autoplaner.bta.pdf_parser import lese_pdf

        katalog = lese_pdf(args.quelle)
    else:
        from shb_autoplaner.bta.excel_reader import lese_excel

        katalog = lese_excel(args.quelle)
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
