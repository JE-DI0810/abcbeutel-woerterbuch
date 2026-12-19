#!/usr/bin/env python3
"""Wörterbuch zum Speichern: ZIP mit CSV-Dateien und Lizenzhinweis (CC BY-SA 4.0).

Gelesen werden genau die drei Dateien, die die App mitbringt (woerterbuch.wwd, Dreiergruppen.swift,
BekannteWoerter.swift). Das Paket enthält damit dieselben Daten wie die App, nicht eine Zwischenstufe.
Die ZIP-Datei ist bei gleichen Eingaben byteweise gleich (feste Zeitstempel, feste Reihenfolge).

Aufruf allein:  csvpaket.py WURZEL   (WURZEL enthält Wortwerk/Ressourcen und WortwerkKern/Sources/WortwerkKern)
Ergebnis:       WURZEL/Wortwerk/Ressourcen/Woerterbuch-CSV.zip
"""
import base64
import hashlib
import re
import sys
import zipfile
from pathlib import Path

from quellen import ALPHABET
import wwd

NAME = 'Woerterbuch-CSV.zip'
ZEIT = (2026, 12, 1, 0, 0, 0)   # Stand des Wiktionary-Abzugs, fest für gleiche Bytes
GRAPHEN = ('woerter', 'anfang', 'mitte', 'ende') + tuple(f'note{i}' for i in range(1, 7))
NOTEN = {1: 'sehr häufig', 2: 'häufig', 3: 'gebräuchlich', 4: 'selten', 5: 'sehr selten', 6: 'veraltet'}

LIESMICH = """ABCBeutel – Spielwörterbuch als CSV
====================================

Dieses Paket enthält das vollständige Spielwörterbuch der App ABCBeutel in der Fassung, die die App
mitbringt (Prüfsumme unten). Es steht wie seine Quellen unter der Lizenz
Creative Commons Namensnennung – Weitergabe unter gleichen Bedingungen 4.0 International (CC BY-SA 4.0):
https://creativecommons.org/licenses/by-sa/4.0/deed.de
Vollständiger Lizenztext: https://creativecommons.org/licenses/by-sa/4.0/legalcode.de

Ihr dürft die Daten frei verwenden, verändern und weitergeben, auch kommerziell, wenn ihr die Quellen
nennt und Veränderungen unter derselben Lizenz weitergebt.

Quellen
-------
- Deutsches Wiktionary (https://de.wiktionary.org), Datenabzug vom 1. Dezember 2026
  (dewiktionary-latest-pages-articles-multistream.xml.bz2). Urheber sind die Mitwirkenden der Artikel
  (siehe jeweilige Versionsgeschichte). Lizenz CC BY-SA 4.0.
  Daraus: Wörter, Wortarten, Grundformen, Beugungsformen und die Kennzeichnung „veraltet“.
- wordfreq 3.1.1, © 2022 Robyn Speer (doi:10.5281/zenodo.7199437), Daten unter CC BY-SA 4.0.
  Enthält Daten aus Google Books Ngrams, dem Leeds Internet Corpus (University of Leeds), Wikipedia,
  ParaCrawl, OPUS OpenSubtitles 2018 (Daten von OpenSubtitles.org), SUBTLEX-DE (Marc Brysbaert,
  Matthias Buchmeier, Markus Conrad, Arthur M. Jacobs, Jens Bölte, Andrea Böhl, 2011,
  doi:10.1027/1618-3169/a000123) und Twitter-Statistiken.
  Daraus: Häufigkeiten, umgerechnet in die Noten 1–5.

Veränderungen für ABCBeutel
---------------------------
Die Angaben wurden automatisch ausgewertet und gefiltert: Großschreibung, ß als SS, nur Buchstaben A–Z und
Ä Ö Ü, 2 bis 15 Buchstaben, ohne reine Namen, Abkürzungen und seltene Fremdschreibungen. Einzelne Wörter
wurden von Hand zugelassen oder gesperrt. Zusammengesetzte Wörter stehen meist nicht in der Wortliste,
sondern gelten über ihre Teile (Anfang + Mitte* + Ende). Die Häufigkeiten wurden über alle Formen einer
Grundform zusammengefasst und in Noten umgerechnet.

Dateien (UTF-8, Trennzeichen Semikolon, erste Zeile Spaltennamen)
------------------------------------------------------------------
woerter.csv          Wort – alle Wörter, die als ganzes Wort gelten
anfangsteile.csv     Wort – Teile, mit denen ein zusammengesetztes Wort beginnen darf
mittelteile.csv      Wort – Teile, die in der Mitte stehen dürfen
endteile.csv         Wort – Teile, mit denen ein zusammengesetztes Wort enden darf
noten.csv            Wort;Note;Bedeutung – Häufigkeitsnote (1 sehr häufig … 5 sehr selten, 6 veraltet);
                     Wörter ohne Eintrag haben keine Häufigkeitsdaten
dreiergruppen.csv    Gruppe – alle Folgen von drei Zeichen, die in Spielwörtern vorkommen („_“ steht für
                     Wortanfang oder Wortende); ein Wort mit anderer Folge gilt als Buchstabensalat
bekannte_woerter.csv Wort – Alltagswörter, die verwirrte Computer verfälschen

Prüfsumme (SHA-256) der App-Datei woerterbuch.wwd:
{pruefsumme}

Anzahl Einträge:
{anzahlen}
"""


def swift_text(pfad, start, ende):
    t = pfad.read_text(encoding='utf-8')
    a = t.index(start) + len(start)
    return t[a:t.index(ende, a)]


def dreiergruppen(pfad):
    bits = base64.b64decode(''.join(swift_text(pfad, 'static let tabelle = """', '"""').split()))
    zeichen = ALPHABET + '_'
    b = len(zeichen)
    return [zeichen[g // (b * b)] + zeichen[g // b % b] + zeichen[g % b]
            for g in range(b ** 3) if g >> 3 < len(bits) and bits[g >> 3] >> (g & 7) & 1]


def bekannte(pfad):
    return sorted(swift_text(pfad, 'private static let liste = """', '"""').split())


def csv(kopf, zeilen):
    return (kopf + '\n' + ''.join(z + '\n' for z in zeilen)).encode('utf-8')


def build(root):
    root = Path(root)
    quelle = root / 'Wortwerk/Ressourcen/woerterbuch.wwd'
    kern = root / 'WortwerkKern/Sources/WortwerkKern'
    daten = quelle.read_bytes()
    graphen = {name: list(w) for name, w in zip(GRAPHEN, wwd.decode(daten), strict=True)}
    noten = []
    for i in range(1, 7):
        noten += [(w, i) for w in graphen[f'note{i}']]
    noten.sort()
    if len({w for w, _ in noten}) != len(noten):
        raise ValueError('Ein Wort steht in mehreren Notenlisten')
    gruppen = dreiergruppen(kern / 'Dreiergruppen.swift')
    erwartet = int(re.search(r'static let anzahlGruppen = (\d+)', (kern / 'Dreiergruppen.swift').read_text(encoding='utf-8')).group(1))
    if len(gruppen) != erwartet:
        raise ValueError(f'Dreiergruppen: {len(gruppen)} statt {erwartet}')
    alltag = bekannte(kern / 'BekannteWoerter.swift')
    dateien = {
        'woerter.csv': csv('Wort', graphen['woerter']),
        'anfangsteile.csv': csv('Wort', graphen['anfang']),
        'mittelteile.csv': csv('Wort', graphen['mitte']),
        'endteile.csv': csv('Wort', graphen['ende']),
        'noten.csv': csv('Wort;Note;Bedeutung', (f'{w};{n};{NOTEN[n]}' for w, n in noten)),
        'dreiergruppen.csv': csv('Gruppe', gruppen),
        'bekannte_woerter.csv': csv('Wort', alltag),
    }
    anzahlen = ''.join(f'  {name:<22}{len(inhalt.splitlines()) - 1:>9}\n' for name, inhalt in dateien.items())
    text = LIESMICH.format(pruefsumme=hashlib.sha256(daten).hexdigest(), anzahlen=anzahlen.rstrip('\n'))
    ziel = root / 'Wortwerk/Ressourcen' / NAME
    with zipfile.ZipFile(ziel, 'w') as z:
        for name, inhalt in [('LIESMICH.txt', text.encode('utf-8'))] + list(dateien.items()):
            info = zipfile.ZipInfo('ABCBeutel-Woerterbuch/' + name, ZEIT)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, inhalt, compresslevel=9)
    return {name: len(inhalt.splitlines()) - 1 for name, inhalt in dateien.items()}


if __name__ == '__main__':
    print(build(sys.argv[1]))
