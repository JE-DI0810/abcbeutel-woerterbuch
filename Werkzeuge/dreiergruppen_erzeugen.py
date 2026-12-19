#!/usr/bin/env python3
"""Erzeugt WortwerkKern/Sources/WortwerkKern/Dreiergruppen.swift für die Prüfung „Wortbau“.

Gesammelt werden alle Dreiergruppen aufeinanderfolgender Buchstaben aus allen Spielwörtern
(Woerterbuch/haeufigkeit/spielwoerter.tsv: Wortliste und bekannte Zusammensetzungen), dazu Wortanfang
und Wortende als eigenes Zeichen. Ein Wort, dessen Dreiergruppen alle vorkommen, ist „wie ein deutsches
Wort gebaut“; sonst ist es Buchstabensalat und lässt sich nicht erlauben.

Nach jeder Änderung der Spielwörter neu ausführen:
    python3 Werkzeuge/dreiergruppen_erzeugen.py
"""
import base64
import pathlib
import re

WURZEL = pathlib.Path(__file__).resolve().parent.parent
QUELLE = WURZEL / "Woerterbuch/haeufigkeit/spielwoerter.tsv"
ZIEL = WURZEL / "WortwerkKern/Sources/WortwerkKern/Dreiergruppen.swift"

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"  # wie Alphabet.zeichen
RAND = len(ALPHABET)                         # 29 = Wortanfang/Wortende
BREITE = RAND + 1                            # 30
code = {z: i for i, z in enumerate(ALPHABET)}
gueltig = re.compile(f"^[{ALPHABET}]{{2,}}$")

bits = bytearray((BREITE ** 3 + 7) // 8)
woerter = 0
gruppen = set()
with open(QUELLE, encoding="utf-8") as f:
    next(f)  # Kopfzeile
    for zeile in f:
        wort = zeile.split("\t", 1)[0]
        if not gueltig.match(wort):
            continue
        woerter += 1
        s = [RAND] + [code[z] for z in wort] + [RAND]
        for i in range(len(s) - 2):
            gruppen.add((s[i] * BREITE + s[i + 1]) * BREITE + s[i + 2])
for g in gruppen:
    bits[g >> 3] |= 1 << (g & 7)

text = base64.b64encode(bytes(bits)).decode("ascii")
zeilen = [text[i:i + 100] for i in range(0, len(text), 100)]
ZIEL.write_text(
    "// Erzeugt von Werkzeuge/dreiergruppen_erzeugen.py aus Woerterbuch/haeufigkeit/spielwoerter.tsv.\n"
    "// Nicht von Hand ändern – nach einer Änderung der Spielwörter das Skript neu ausführen.\n\n"
    "extension Wortbau {\n"
    f"    /// Aus {woerter} Spielwörtern: {len(gruppen)} verschiedene Dreiergruppen.\n"
    f"    static let anzahlGruppen = {len(gruppen)}\n"
    f"    /// Bitfeld {BREITE}×{BREITE}×{BREITE} (Buchstabencodes 0–{RAND - 1}, {RAND} = Wortanfang/-ende), Base64.\n"
    "    static let tabelle = \"\"\"\n"
    + "\n".join("        " + z for z in zeilen)
    + "\n        \"\"\"\n}\n",
    encoding="utf-8",
)
print(f"{ZIEL.relative_to(WURZEL)}: {woerter} Wörter, {len(gruppen)} Dreiergruppen, {len(bits)} Bytes")
