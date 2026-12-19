# Wörterbuch von ABCBeutel – Bausatz

Mit diesem Bausatz entsteht das Wörterbuch des Familien-Wortspiels ABCBeutel genau so, wie die App es
mitbringt. Er enthält nur die eigenen Programme und Listen. Die beiden Quellen (Wiktionary und wordfreq)
lädt man selbst herunter.

## 1. Quellen holen

| Datei | Woher | SHA-256 |
| --- | --- | --- |
| `Woerterbuch/wiktionary/dewiktionary-latest-pages-articles-multistream.xml.bz2` | Abzug des deutschen Wiktionary vom 01.12.2026: https://dumps.wikimedia.org/dewiktionary/20261201/ (Datei `…-pages-articles-multistream.xml.bz2`, unter obigem Namen speichern) | `07758d0cc643a43a5e407dff586f399a92d2b1922a804ee26049dff5cdef1dff` |
| `Woerterbuch/wordfreq/large_de.msgpack.gz` | wordfreq 3.1.1 von PyPI (https://pypi.org/project/wordfreq/3.1.1/), im Paket unter `wordfreq/data/large_de.msgpack.gz` | `8ef04d3f4a28fb48d800d25fa80a96d90a5f80c8496c9a453f99f887c6ad3c12` |

Der Bau bricht ab, wenn eine Prüfsumme nicht stimmt.

## 2. Bauen

Nötig ist nur Python ab 3.11, keine Zusatzpakete.

```bash
python3 bau/pipeline.py wiktionary ../ausgabe
```

Das Ziel muss außerhalb dieses Ordners liegen und darf noch nicht bestehen.

## 3. Ergebnis

| Datei | Inhalt |
| --- | --- |
| `Wortwerk/Ressourcen/woerterbuch.wwd` | Das Wörterbuch der App: Wortliste, Wortteile für Zusammensetzungen und Noten (1 = häufig … 6 = veraltet) |
| `WortwerkKern/Sources/WortwerkKern/Dreiergruppen.swift` | Alle Dreiergruppen von Buchstaben aus deutschen Wörtern (Prüfung „wie ein deutsches Wort gebaut“) |
| `WortwerkKern/Sources/WortwerkKern/BekannteWoerter.swift` | Häufige Alltagswörter für die verwirrten Computer |
| `Wortwerk/Ressourcen/Woerterbuch-CSV.zip` | Dasselbe als CSV-Tabellen mit Lizenzhinweis |
| `Pruefung/` | Prüfberichte; `abnahme.json` muss `"fehler": []` zeigen |

## Was die eigenen Listen bewirken

| Datei | Wirkung |
| --- | --- |
| `bau/entscheidungen.tsv` | Einzelentscheidungen: `+` gilt immer, `-` gilt nie, mit Begründung |
| `bau/noten_von_hand.tsv` | Noten für Wörter, deren Häufigkeit durch Englisch überhöht ist |
| `Werkzeuge/erlaubliste.txt` | Wörter, die gelten, obwohl das Wiktionary sie nur als Name kennt |
| `Werkzeuge/namensliste.txt` | Namen, die nicht gelten, obwohl das Wiktionary sie auch als Wort führt |
| `Werkzeuge/sperrliste.txt` | Abkürzungen und fremdsprachige Bruchstücke, die nicht gelten |
| `Werkzeuge/veraltet_von_hand.txt` | Veraltete Verbformen (Note 6) |
| `Werkzeuge/spasswoerter.txt` | Erfundene Spaßwörter der App, die nie gelten dürfen |

## Lizenz

- **Erzeugtes Wörterbuch:** CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/deed.de),
  weil es aus den beiden Quellen abgeleitet ist.
- **Deutsches Wiktionary:** Mitwirkende des deutschen Wiktionary, siehe die Versionsgeschichte des
  jeweiligen Artikels unter https://de.wiktionary.org/ . Lizenz CC BY-SA 4.0.
- **wordfreq 3.1.1:** Robyn Speer (2022), rspeer/wordfreq, https://doi.org/10.5281/zenodo.7199437 .
  Die Daten stehen unter CC BY-SA 4.0. Die Häufigkeiten stammen unter anderem aus Wikipedia,
  OPUS OpenSubtitles 2018 (Daten von OpenSubtitles.org), SUBTLEX-DE (Brysbaert, Buchmeier, Conrad,
  Jacobs, Bölte und Böhl 2011; SUBTLEX ist frei verfügbar), NewsCrawl, GlobalVoices,
  Google Books Ngrams (http://books.google.com/ngrams), OSCAR, Twitter, Reddit, dem Leeds Internet Corpus
  und ParaCrawl. Einzelheiten: `Woerterbuch/wordfreq/LIZENZ.txt`.
- **Programme dieses Bausatzes** (`*.py`): MIT-Lizenz, © 2026 Jens Marquardt (Datei `LICENSE`).
- **Eigene Listen dieses Bausatzes** (`bau/*.tsv`, `Werkzeuge/*.txt`): CC BY-SA 4.0, © 2026 Jens Marquardt
  (Datei `LIZENZ_LISTEN.md`).
