#!/usr/bin/env python3
"""Liest eine wordfreq-Datei (large_de.msgpack.gz, Format „cBpack“) ohne Zusatzpakete.

Aufbau: msgpack-Liste; Element 0 ist der Kopf {"format": "cB", "version": 1}, Element i (ab 1) die Wörter
mit Häufigkeit 10^(-(i-1)/100). Zipf-Wert = log10(Häufigkeit pro Milliarde Wörter) = 9 - (i-1)/100.
Ausgabe: WORT <TAB> zipf  (Großbuchstaben, nur Wörter aus Buchstaben)

Aufruf:  python3 -I wordfreq_lesen.py ../Woerterbuch/wordfreq/large_de.msgpack.gz ../Woerterbuch/wordfreq/wordfreq_de.tsv
Quelle und Lizenz: ../Woerterbuch/wordfreq/LIZENZ.txt
"""
import gzip, struct, sys

def lies(daten):
    pos = 0
    def wert():
        nonlocal pos
        b = daten[pos]; pos += 1
        def n(fmt, laenge):
            nonlocal pos
            v = struct.unpack_from(fmt, daten, pos)[0]; pos += laenge; return v
        def text(laenge):
            nonlocal pos
            s = daten[pos:pos + laenge].decode("utf-8"); pos += laenge; return s
        if b <= 0x7f: return b
        if 0x80 <= b <= 0x8f: return {wert(): wert() for _ in range(b & 0x0f)}
        if 0x90 <= b <= 0x9f: return [wert() for _ in range(b & 0x0f)]
        if 0xa0 <= b <= 0xbf: return text(b & 0x1f)
        if b == 0xc0: return None
        if b == 0xc2: return False
        if b == 0xc3: return True
        if b == 0xcc: return n(">B", 1)
        if b == 0xcd: return n(">H", 2)
        if b == 0xce: return n(">I", 4)
        if b == 0xd9: return text(n(">B", 1))
        if b == 0xda: return text(n(">H", 2))
        if b == 0xdb: return text(n(">I", 4))
        if b == 0xdc: return [wert() for _ in range(n(">H", 2))]
        if b == 0xdd: return [wert() for _ in range(n(">I", 4))]
        if b == 0xde: return {wert(): wert() for _ in range(n(">H", 2))}
        if b >= 0xe0: return b - 0x100
        raise ValueError(f"unbekannter msgpack-Typ {b:#x} an Stelle {pos - 1}")
    return wert()

daten = lies(gzip.open(sys.argv[1], "rb").read())
kopf = daten[0]
assert isinstance(kopf, dict) and kopf.get("format") == "cB" and kopf.get("version") == 1, kopf
anzahl = 0
with open(sys.argv[2], "w", encoding="utf-8") as aus:
    for i, woerter in enumerate(daten[1:]):
        zipf = 9 - i / 100
        for w in woerter:
            if w.isalpha():
                aus.write(f"{w.upper()}\t{zipf:.2f}\n"); anzahl += 1
print(anzahl, "Wörter; kleinster Zipf-Wert", round(9 - (len(daten) - 2) / 100, 2))
