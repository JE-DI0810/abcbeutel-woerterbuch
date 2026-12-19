#!/usr/bin/env python3
"""Liest aus dem Abzug des deutschen Wiktionary, als was jedes deutsche Wort bekannt ist.

Aufruf:  bzcat dewiktionary-…-pages-articles-multistream.xml.bz2 | wiktionary_auslesen.py ZIEL.tsv

Ausgabe je Zeile:  WORT <TAB> klasse <TAB> wortarten
  WORT       Großbuchstaben, ß -> SS, nur A-Z/Ä/Ö/Ü
  klasse     normal  – mindestens einmal als gewöhnliches Wort bekannt (Substantiv, Verb, …)
             name    – nur als Vorname, Nachname, Ort, Eigenname oder Abkürzung bekannt
             sonst   – nur als Wortteil, Wendung o. Ä. bekannt (Affix, Redewendung, …)
             alt     – nur in alter Rechtschreibung bekannt
  wortarten  alle gefundenen Wortarten, kommagetrennt

Gebeugte Formen werden über die Übersichtstabellen der Grundform und über
Grundformverweise ihrer eigenen Seiten zugeordnet. Nur Python-Standardbibliothek.
"""
import html
import unicodedata
import re
import sys
from collections import defaultdict

# Wortarten, die gegen die Spielregeln verstoßen
NAME = {"Vorname", "Nachname", "Familienname", "Eigenname", "Toponym", "Abkürzung", "Initialwort",
        "Straßenname", "Gentilname", "Patronym", "Zahlzeichen", "Symbol", "Göttername",
        "Bauwerksname"}
# Wortarten ohne eigenes Urteil: entscheidend ist die Grundform
GEBEUGT = {"Deklinierte Form", "Konjugierte Form", "Komparativ", "Superlativ", "Partizip I",
           "Partizip II", "Erweiterter Infinitiv", "Dekliniertes Gerundivum", "Gerundivum"}
# Keine eigenständigen Wörter
SONST = {"Affix", "Präfix", "Suffix", "Infix", "Interfix", "Zirkumfix", "Gebundenes Lexem",
         "Wortverbindung", "Redewendung", "Sprichwort", "Geflügeltes Wort", "Merkspruch",
         "Ortsnamengrundwort", "Buchstabe", "Formel", "Alte Schreibweise"}

WORT = re.compile(r"^[A-Za-zÄÖÜäöüßẞ]{1,15}$")
SPRACHE = re.compile(r"^==\s*(.+?)\s*\(\{\{Sprache\|([^}|]+)\}\}\)\s*==\s*$")
WORTART_UEBERSCHRIFT = re.compile(r"^===\s*(.*?)\s*===\s*$")
WORTART = re.compile(r"\{\{Wortart\|([^|}]+)\|Deutsch\}\}")
# erster unbenannter Wert, ohne Sprungziel: {{Grundformverweis Dekl|sein#Possessivpronomen|sein}} -> sein
VERWEIS = re.compile(r"\{\{Grundformverweis[^|}]*\|(?:[^|}=]*=[^|}]*\|)*([^|}=#]+)")
ALT = re.compile(r"\{\{(Alte Schreibweise|Veraltete Schreibweise)", re.I)
PARAM = re.compile(r"^\|\s*([^=]+?)\s*=\s*(.*)$")
FORM_PARAM = re.compile(r"^(Nominativ|Genitiv|Dativ|Akkusativ|Positiv|Komparativ|Superlativ|Präsens|"
                        r"Präteritum|Partizip|Konjunktiv|Imperativ)")


def gross(w):
    return w.replace("ẞ","SS").upper()  # "ß".upper() == "SS"


def saeubern(wert):
    wert = re.sub(r"<[^>]+>", " ", wert)
    wert = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", wert)
    wert = wert.replace("''", "").strip()
    return wert


class Sammler:
    def __init__(self):
        self.arten = defaultdict(set)        # WORT -> Wortarten (direkt oder über Tabellen)
        self.verweise = defaultdict(set)     # WORT -> Grundformen (Großschreibung)
        self.alt = set()                     # WORT, das nur alte Schreibung ist (vorläufig)
        self.nicht_alt = set()

    def abschnitt(self, titel, arten, zeilen):
        if not arten:
            return
        # „Substantiv, n, Toponym“ in einer Überschrift ist ein Ortsname, kein gewöhnliches Substantiv.
        if arten & NAME:
            arten = {a for a in arten if a in NAME or a in GEBEUGT}
        text = "\n".join(zeilen)
        ist_alt = bool(ALT.search(text))
        t = gross(titel)
        if WORT.match(titel):
            self.arten[t] |= arten
            (self.alt if ist_alt else self.nicht_alt).add(t)
        if arten & GEBEUGT:
            for b in VERWEIS.findall(text):
                b = b.strip()
                if WORT.match(b):
                    self.verweise[t].add(gross(b))
        # Formen aus Übersichtstabellen („Deutsch Substantiv Übersicht“ usw.)
        in_tabelle = False
        for z in zeilen:
            if z.startswith("{{Deutsch ") and "Übersicht" in z:
                in_tabelle = True
                continue
            if in_tabelle:
                if z.startswith("}}"):
                    in_tabelle = False
                    continue
                m = PARAM.match(z)
                if not m or not FORM_PARAM.match(m.group(1)):
                    continue
                for teil in re.split(r"[,/;]|<br\s*/?>", m.group(2)):
                    f = saeubern(teil)
                    if f.startswith("am "):
                        f = f[3:]
                    if WORT.match(f):
                        g = gross(f)
                        self.arten[g] |= {a for a in arten if a not in GEBEUGT}
                        if not ist_alt:
                            self.nicht_alt.add(g)
                        else:
                            self.alt.add(g)

    def seite(self, titel, text):
        titel = unicodedata.normalize("NFC", titel)
        text = unicodedata.normalize("NFC", text)
        sprache = None
        arten, zeilen = set(), []
        for z in text.split("\n"):
            z = z.strip()
            m = SPRACHE.match(z)
            if m:
                if sprache == "Deutsch":
                    self.abschnitt(titel, arten, zeilen)
                sprache = m.group(2).strip()
                arten, zeilen = set(), []
                continue
            if sprache != "Deutsch":
                continue
            m = WORTART_UEBERSCHRIFT.match(z)
            if m and not z.startswith("===="):
                self.abschnitt(titel, arten, zeilen)
                arten, zeilen = set(WORTART.findall(m.group(1))), []
                continue
            zeilen.append(z)
        if sprache == "Deutsch":
            self.abschnitt(titel, arten, zeilen)

    def klasse(self, wort, tiefe=0):
        arten = self.arten.get(wort, set())
        eigen = arten - GEBEUGT
        if tiefe < 3:
            for b in self.verweise.get(wort, ()):
                if b != wort:
                    eigen = eigen | self.arten.get(b, set()) - GEBEUGT
        if wort in self.alt and wort not in self.nicht_alt:
            return "alt"
        if not eigen:
            return "gebeugt" if arten else "unbekannt"
        if eigen - NAME - SONST:
            if wort in self.alt and wort not in self.nicht_alt:
                return "alt"
            return "normal"
        if eigen & NAME:
            return "name"
        return "sonst"


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    s = Sammler()
    titel, ns, text, im_text = None, None, [], False
    seiten = 0
    for zeile in sys.stdin:
        if im_text:
            ende = zeile.find("</text>")
            if ende >= 0:
                text.append(zeile[:ende])
                im_text = False
                if ns == "0" and titel:
                    s.seite(titel, html.unescape("".join(text)))
                    seiten += 1
                    if seiten % 200000 == 0:
                        print("%d Seiten" % seiten, file=sys.stderr)
            else:
                text.append(zeile)
            continue
        z = zeile.strip()
        if z.startswith("<title>"):
            titel = html.unescape(z[7:-8])
        elif z.startswith("<ns>"):
            ns = z[4:-5]
        elif z.startswith("<text"):
            start = zeile.find(">") + 1
            if z.endswith("/>"):
                continue
            rest = zeile[start:]
            ende = rest.find("</text>")
            if ende >= 0:
                if ns == "0" and titel:
                    s.seite(titel, html.unescape(rest[:ende]))
                    seiten += 1
            else:
                text, im_text = [rest], True
    zaehler = defaultdict(int)
    with open(sys.argv[1], "w", encoding="utf-8") as aus:
        for w in sorted(s.arten):
            k = s.klasse(w)
            zaehler[k] += 1
            basis = sorted(s.verweise.get(w, ()))
            arten = set(s.arten[w])
            for b in basis:
                arten.update(s.arten.get(b, set()) & NAME)
            aus.write("\t".join([w, k, ",".join(sorted(arten)), ",".join(basis)])+"\n")
    print("Seiten: %d" % seiten, file=sys.stderr)
    for k, n in sorted(zaehler.items()):
        print("%-10s %8d" % (k, n), file=sys.stderr)
    alle_arten = defaultdict(int)
    for a in s.arten.values():
        for x in a:
            alle_arten[x] += 1
    print("Wortarten:", ", ".join("%s=%d" % kv for kv in sorted(alle_arten.items(), key=lambda kv: -kv[1])),
          file=sys.stderr)


if __name__ == "__main__":
    main()
