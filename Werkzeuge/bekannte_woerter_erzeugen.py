#!/usr/bin/env python3
"""Erzeugt WortwerkKern/Sources/WortwerkKern/BekannteWoerter.swift für „Betrunkene Computer“.

Mit „Nur bekannte Wörter verfälschen“ nehmen die Computer nur Wörter als Grundlage eines Fehlers, die
im Alltag oft vorkommen – die Wortform selbst, nicht nur ihre Grundform (sonst kämen HAGERERE oder ANKERE
durch). Aufgenommen wird ein Spielwort aus der Wortliste (keine Zusammensetzung), wenn
  - seine Note höchstens 3 ist,
  - die Wortform selbst gemessen häufig ist (Zipf mindestens 3,0, also etwa einmal je Million Wörter),
  - es mindestens 4 Buchstaben hat.

Nach jeder Änderung der Spielwörter neu ausführen:
    python3 Werkzeuge/bekannte_woerter_erzeugen.py
"""
import csv
import pathlib
import re

WURZEL = pathlib.Path(__file__).resolve().parent.parent
QUELLE = WURZEL / "Woerterbuch/haeufigkeit/spielwoerter.tsv"
ZIEL = WURZEL / "WortwerkKern/Sources/WortwerkKern/BekannteWoerter.swift"

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"  # wie Alphabet.zeichen
gueltig = re.compile(f"^[{ALPHABET}]{{4,}}$")
MIN_ZIPF = 3.0
MAX_NOTE = 3

woerter = []
with open(QUELLE, encoding="utf-8") as f:
    r = csv.reader(f, delimiter="\t")
    kopf = next(r)
    assert kopf[:3] == ["Spielwort", "Note", "Im Spiel als"] and kopf[5] == "Zipf Wort", kopf
    for z in r:
        wort, note, art, zipf = z[0], int(z[1]), z[2], float(z[5].replace(",", ".") or 0)
        if art == "Wortliste" and note <= MAX_NOTE and zipf >= MIN_ZIPF and gueltig.match(wort):
            woerter.append(wort)
woerter.sort()

zeilen, zeile = [], ""
for w in woerter:
    if zeile and len(zeile) + 1 + len(w) > 110:
        zeilen.append(zeile)
        zeile = w
    else:
        zeile = f"{zeile} {w}" if zeile else w
if zeile:
    zeilen.append(zeile)

text = "\n".join("        " + z for z in zeilen)
ZIEL.write_text(f'''// Erzeugt von Werkzeuge/bekannte_woerter_erzeugen.py aus Woerterbuch/haeufigkeit/spielwoerter.tsv.
// Nicht von Hand ändern – nach einer Änderung der Spielwörter das Skript neu ausführen.

/// Wörter, die im Alltag oft vorkommen (Note höchstens {MAX_NOTE}, die Wortform selbst mit Zipf ab {str(MIN_ZIPF).replace(".", ",")},
/// mindestens 4 Buchstaben): Grundlage für Fehler betrunkener Computer mit „Nur bekannte Wörter verfälschen“.
enum BekannteWoerter {{
    static let anzahl = {len(woerter)}
    static let menge: Set<String> = Set(liste.split(whereSeparator: {{ $0 == " " || $0 == "\\n" }}).map(String.init))
    private static let liste = """
{text}
        """
}}
''', encoding="utf-8")
print(f"{len(woerter)} Wörter nach {ZIEL.relative_to(WURZEL)}")
