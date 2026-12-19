#!/usr/bin/env python3
"""Grundformen, ihre Konjugationen und Noten für die Häufigkeit.

Aufruf (im Projektordner, Dauer etwa 1 Minute):
  bzcat Woerterbuch/wiktionary/dewiktionary-latest-pages-articles-multistream.xml.bz2 | \
      python3 -I Werkzeuge/formen_auslesen.py Woerterbuch/wordfreq/wordfreq_de.tsv \
          Woerterbuch/abgeglichen/woerter.txt Woerterbuch/haeufigkeit

  WORDFREQ.tsv     WORT <TAB> zipf (aus wordfreq_lesen.py)
  SPIELWOERTER.txt Wörterbuch des Spiels (ein Wort je Zeile, Großbuchstaben)
  ZIELORDNER       bekommt spielwoerter.tsv, konjugationen.tsv, grundformen.tsv und pruefung.txt (Tabulator-getrennt,
                   Dezimalkomma – öffnet sich direkt in Numbers)

Verbformen entstehen auf zwei Wegen, die sich gegenseitig prüfen:
  1. aus den Konjugationsvorlagen der Seiten „Flexion:…“ (Stämme + deutsche Konjugationsregeln),
  2. aus den Seiten der gebeugten Formen („Grammatische Merkmale“ + Grundformverweis).
Nur Formen aus einem Wort (Brettwörter); „hielt mit“ usw. fallen weg, „mithielt“ (Nebensatz) bleibt.

Noten (1 = sehr häufig … 5 = sehr selten, 6 = veraltet, 7 = unbekannt):
  Formnote       nach der Tabelle vom 13.12.2026 (Präsens ich = 1, Präteritum du = 4, …); Präteritum ich/er/wir/sie
                 der Verben mit Grundformnote 1 = 2 (gab, kam, ging), sonst 3
  Grundformnote  aus der Summe der wordfreq-Häufigkeiten aller Formen der Grundform (Zipf ≥ 5 → 1, ≥ 4 → 2,
                 ≥ 3 → 3, ≥ 2 → 4, sonst 5; Zipf 5 = 100 je Million Wörter, 4 = 10, 3 = 1, 2 = 0,1).
                 Wörter, die zu mehreren Grundformen gehören (ABENTEUER, EINEN), werden anteilig verteilt.
  Gesamtnote     die schlechtere der beiden – höchstens aber die Note des eigenen Messwerts, wenn die Schreibung
                 nur zu dieser Grundform gehört („Messung zuerst“, siehe LIESMICH.txt)
  Formnote 6     wenn Wiktionary die Form als veraltet kennzeichnet oder sie in veraltet_von_hand.txt steht

Jedes Wort, das das Spiel annimmt, hat eine Note (spielwoerter.tsv): Wörter der Wortliste und alle bekannten
Zusammensetzungen (Wiktionary oder wordfreq) stehen in der Liste. Unbekannte Zusammensetzungen bekommen die Note
ihres seltensten Teils (ein Teil ohne Daten: 7), alles andere ohne Daten 7 = unbekannt (kein Zuschlag, Computer
wie Note 5). Die bekannten Noten gehen als noten/note1…6.txt in die App; 7 ergibt sich dort von selbst.
Nur Python-Standardbibliothek.
"""
import html
import math
import os
import re
import sys
from collections import defaultdict

# ---------------------------------------------------------------- Noten

HILFS_MODAL = {"sein", "haben", "werden", "können", "müssen", "sollen", "wollen", "dürfen", "mögen"}
# Starke Verben, deren eigener Konjunktiv II noch gängig ist (käme, ginge, gäbe, wüsste …)
HAEUFIG_STARK = {"kommen", "gehen", "geben", "wissen", "lassen", "bleiben", "finden", "liegen", "stehen",
                 "sehen", "tun", "bringen", "denken"}
# Grenzen der Grundformnote (Zipf-Wert der Grundform, Summe aller Formen): ≥ Grenze → Note
GRUNDFORM_GRENZEN = [(5.0, 1), (4.0, 2), (3.0, 3), (2.0, 4)]   # darunter 5
# Keine Häufigkeitsdaten (weder Wiktionary noch Messung, keine Zerlegung mit bekannten Teilen). Fehlende Daten
# sind kein Beleg für Seltenheit: In der App kein Zuschlag (×1,0), Computer wie Note 5 (Schwierigkeit.unbekannt).
UNBEKANNT = 7
PERSONEN = ["ich", "du", "er", "wir", "ihr", "sie"]
# Fugenlaute und Stämme bei Teilen von Zusammensetzungen (wie Woerterbuch.teilnote in der App)
FUGEN_WEG = ("ES", "EN", "ER", "S", "N", "E")
FUGEN_DAZU = ("E", "EN", "N")


def formnote(lemma, slot, form, nebensatz, imperativ_kurz, ich_lang, haeufiges_verb):
    art, person = slot
    if art in ("Infinitiv", "Partizip II"):
        n = 1
    elif art == "zu-Infinitiv":
        n = 2
    elif art == "Partizip I":
        n = 3
    elif art == "Präsens":
        n = {"ich": 1, "er": 1, "wir": 1, "sie": 1, "du": 2, "ihr": 3}[person]
        if person == "ich" and not form.endswith("e") and ich_lang:
            n = 3                        # umgangssprachlich verkürzt: ich räum, ich acker
    elif art == "Präteritum":
        if person in ("ich", "er", "wir", "sie"):
            # 13.12.2026 (Nutzer): bei den häufigsten Verben (Grundformnote 1) ist das Präteritum gängig: gab, kam, ging
            n = 1 if lemma in HILFS_MODAL else (2 if haeufiges_verb else 3)
        else:
            n = 4
    elif art == "Konjunktiv I":
        if person in ("du", "ihr"):
            n = 5
        else:
            n = 2 if lemma == "sein" else 4
    elif art == "Konjunktiv II":
        if person in ("du", "ihr"):
            n = 5
        elif lemma in HILFS_MODAL:
            n = 1
        else:
            n = 3 if lemma in HAEUFIG_STARK else 5
    elif art == "Imperativ":
        if person == "ihr":
            n = 3
        else:
            n = 3 if (form.endswith("e") and imperativ_kurz) else 2
    else:
        n = 3
    if nebensatz:
        n = max(n, 3)
    return n


def grundformnote(zipf):
    for grenze, note in GRUNDFORM_GRENZEN:
        if zipf >= grenze:
            return note
    return 5


# ---------------------------------------------------------------- Hilfen

WORT = re.compile(r"^[A-Za-zÄÖÜäöüß]{2,30}$")
SPRACHE = re.compile(r"^==\s*(.+?)\s*\(\{\{Sprache\|([^}|]+)\}\}\)\s*==\s*$")
WORTART_UEBERSCHRIFT = re.compile(r"^===\s*(.*?)\s*===\s*$")
WORTART = re.compile(r"\{\{Wortart\|([^|}]+)\|Deutsch\}\}")
VERWEIS = re.compile(r"\{\{Grundformverweis[^|}]*\|(?:[^|}=]*=[^|}]*\|)*([^|}=#]+)")
MERKMAL = re.compile(r"(1|2|3)\. Person (Singular|Plural) (Indikativ|Konjunktiv I|Konjunktiv II|Imperativ) "
                     r"(Präsens|Präteritum)")
LINK = re.compile(r"\[\[([^\]|#]+)")
FETT_LINK = re.compile(r"'''\[\[([^\]|#]+)")
PARAM = re.compile(r"^\|\s*([^=]+?)\s*=\s*(.*)$")
FORM_PARAM = re.compile(r"^(Nominativ|Genitiv|Dativ|Akkusativ|Positiv|Komparativ|Superlativ|Präsens|"
                        r"Präteritum|Partizip|Konjunktiv|Imperativ)")
NAME = {"Vorname", "Nachname", "Familienname", "Eigenname", "Toponym", "Abkürzung", "Initialwort",
        "Straßenname", "Gentilname", "Patronym", "Zahlzeichen", "Symbol", "Göttername", "Bauwerksname"}
GEBEUGT = {"Deklinierte Form", "Konjugierte Form", "Komparativ", "Superlativ", "Partizip I",
           "Partizip II", "Erweiterter Infinitiv", "Dekliniertes Gerundivum", "Gerundivum"}
SONST = {"Affix", "Präfix", "Suffix", "Infix", "Interfix", "Zirkumfix", "Gebundenes Lexem",
         "Wortverbindung", "Redewendung", "Sprichwort", "Geflügeltes Wort", "Merkspruch",
         "Ortsnamengrundwort", "Buchstabe", "Formel", "Alte Schreibweise"}
PRONOMEN = {"ich", "du", "er", "sie", "es", "man", "wir", "ihr", "dass", "er/sie/es"}
AUFRUF = re.compile(r"\{\{(Deutsch Verb [^|}]+?)\s*\|((?:[^{}]|\{\{[^{}]*\}\})*)\}\}", re.S)


def gross(w):
    return w.upper()  # "ß".upper() == "SS"


def werte(text):
    """Formen aus einem Vorlagenwert: „du mischst,<br />du mischt“ → [("mischst", False), ("mischt", False)].
    Leere Liste bei „0“/„—“ (Form ausgeblendet); Mehrwortformen fallen weg. Zweites Feld: als veraltet markiert."""
    if text.strip() in ("0", "—", "-", "–", ""):
        return []
    text = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", text, flags=re.S)
    ergebnis = []
    for teil in re.split(r"<\s*/?\s*br\s*/?\s*>|,|;|/(?![^{]*\}\})", text):
        veraltet = "veraltet" in teil
        teil = re.sub(r"<small>.*?</small>|\{\{[^{}]*\}\}|<[^>]+>|'''?|\[\[|\]\]|!|…", " ", teil)
        woerter = [w for w in teil.split() if w.lower() not in PRONOMEN]
        if len(woerter) == 1 and WORT.match(woerter[0]):
            ergebnis.append((woerter[0], veraltet))
    return ergebnis


def braucht_e(stamm):
    """e-Einschub vor -st/-t: Stamm auf d/t oder Konsonant + m/n (nicht lm, ln, rm, rn, hm, hn, mm, nn)."""
    if not stamm:
        return False
    if stamm[-1] in "dt":
        return True
    if stamm[-1] in "mn" and len(stamm) >= 2:
        vor = stamm[-2]
        if vor == "h":
            return stamm[-3:-2] == "c"          # rechnen → rechnest, aber wohnen → wohnst
        return vor not in "aeiouäöüylrmn"
    return False


def zischend(stamm):
    return stamm.endswith(("s", "ß", "x", "z"))


# ---------------------------------------------------------------- Konjugation aus den Vorlagen

class Paradigma:
    """Slot → Formen, getrennt nach Hauptsatz (finite Formen direkt) und Nebensatz (mit Vorsilbe)."""

    def __init__(self):
        self.formen = defaultdict(set)      # (slot, nebensatz) -> {form}
        self.veraltet = set()               # form
        self.aus = set()                    # ausgeblendete slots

    def setze(self, slot, formen, nebensatz=False):
        self.formen[(slot, nebensatz)] = set(formen)


def ueberschreibungen(benannt):
    """Benannte Parameter, die einzelne Formen ersetzen, als {(slot, nebensatz, alternativ): [(form, veraltet)]}."""
    ergebnis = {}
    for k, v in benannt.items():
        m = re.match(r"^(\d)\. (Singular|Plural) (Indikativ|Konjunktiv|Imperativ) (Präsens|Präteritum) Aktiv"
                     r"( Nebensatzkonjugation| Hauptsatzkonjugation)?$", k)
        if m:
            if m.group(5) == " Hauptsatzkonjugation":
                continue
            person = PERSONEN[(int(m.group(1)) - 1) + (3 if m.group(2) == "Plural" else 0)]
            art = {"Indikativ": m.group(4), "Konjunktiv": "Konjunktiv I" if m.group(4) == "Präsens" else
                   "Konjunktiv II", "Imperativ": "Imperativ"}[m.group(3)]
            ergebnis[((art, person), bool(m.group(5)), False)] = werte(v)
            continue
        m = re.match(r"^(Indikativ|Konjunktiv) (Präsens|Präteritum)( Aktiv)?( Alternativform)? \((ich|du|man|es|er|wir|ihr|sie)\)$", k)
        if m:
            person = {"man": "er", "es": "er"}.get(m.group(5), m.group(5))
            if m.group(1) == "Indikativ":
                art = m.group(2)
            else:
                art = "Konjunktiv I" if m.group(2) == "Präsens" else "Konjunktiv II"
            ergebnis[((art, person), False, bool(m.group(4)))] = werte(v)
            continue
        m = re.match(r"^Imperativ \((du|ihr)\)$", k)
        if m:
            ergebnis[(("Imperativ", m.group(1)), False, False)] = werte(v)
            continue
        if k in ("Infinitiv Präsens Aktiv erweitert", "Infinitiv Präsens Aktiv erweitert*"):
            ergebnis[(("zu-Infinitiv", None), False, False)] = werte(v)
        elif k in ("Partizip I", "Partizip Präsens") and v.strip() == "0":
            ergebnis[(("Partizip I", None), False, False)] = []
    return ergebnis


def endungen_schwach(stamm, elern):
    """Präsens, Präteritum, Konjunktiv I eines schwachen Verbs (ohne Vorsilbe)."""
    e = "e" if braucht_e(stamm) else ""
    praes, konj1 = {}, {}
    if elern:  # wander-, lächel-
        kurz = stamm[:-2] + stamm[-1]          # wandr-, lächl-
        ich = {stamm + "e", kurz + "e"}
        praes = {"ich": ich | {stamm}, "du": {stamm + "st"}, "er": {stamm + "t"}, "wir": {stamm + "n"},
                 "ihr": {stamm + "t"}, "sie": {stamm + "n"}}
        konj1 = {"ich": set(ich), "du": {stamm + "est", kurz + "est"}, "er": set(ich), "wir": {stamm + "n"},
                 "ihr": {stamm + "et", kurz + "et"}, "sie": {stamm + "n"}}
    else:
        du = stamm + "t" if zischend(stamm) and not e else stamm + e + "st"
        ich = {stamm + "e"} if e else {stamm + "e", stamm}
        praes = {"ich": ich, "du": {du}, "er": {stamm + e + "t"}, "wir": {stamm + "en"},
                 "ihr": {stamm + e + "t"}, "sie": {stamm + "en"}}
        konj1 = {"ich": {stamm + "e"}, "du": {stamm + "est"}, "er": {stamm + "e"}, "wir": {stamm + "en"},
                 "ihr": {stamm + "et"}, "sie": {stamm + "en"}}
    pt = stamm + e + "te"
    praet = {"ich": {pt}, "du": {pt + "st"}, "er": {pt}, "wir": {pt + "n"}, "ihr": {pt + "t"}, "sie": {pt + "n"}}
    return praes, praet, konj1


def schwach(inf, vorsilbe, partizip2, benannt):
    basis = inf[len(vorsilbe):]
    if basis.endswith(("eln", "ern")) and len(basis) > 3:
        stamm, elern = basis[:-1], True
    elif basis.endswith("en"):
        stamm, elern = basis[:-2], False
    else:
        stamm, elern = basis[:-1], False
    praes, praet, konj1 = endungen_schwach(stamm, elern)
    if elern:
        imp = {stamm[:-2] + stamm[-1] + "e", stamm + "e", stamm}     # lächle/lächele/lächel
    else:
        imp = {stamm, stamm + "e"}
    return grundgeruest(inf, vorsilbe, basis, praes, praet, konj1, dict(praet), imp, praes["ihr"],
                        partizip2, stamm, benannt, modal=False)


def stark(inf, p, benannt):
    vorsilbe = (p.get("1", "") + p.get("T2", "")).strip()
    basis = inf[len(vorsilbe):] if inf.startswith(vorsilbe) else inf
    s2 = p.get("2", "").strip()
    praet = p.get("3", "").strip()
    k2 = p.get("4", "").strip()
    part2 = p.get("5", "").strip()
    s6 = p.get("6", "").strip() or s2
    f7 = p.get("7", "").strip()
    f8 = p.get("8", "").strip()
    k2alt = p.get("9", "").strip()
    zehn = p.get("10", "").strip()
    praet_alt = p.get("11", "").strip()
    if not (s2 and praet and k2 and part2):
        return None
    modal = any(zehn.endswith(m) for m in ("dürfen", "können", "mögen", "müssen", "sollen", "wollen", "wissen"))
    tun_art = zehn.endswith("tun")
    e_flag = f7 in ("e", "e-", "e2")
    # Präsens
    if modal:
        du = s6 + "t" if zischend(s6) else s6 + "st"
        praes = {"ich": {s6}, "du": {du}, "er": {s6}, "wir": {basis}, "ihr": {s2 + "t"}, "sie": {basis}}
    else:
        if f7 == "-s":
            du, er = s6 + "t", s6 + "t"
        elif f7 == "e2":
            du, er = s6, s6
        elif s6 != s2:
            if s6.endswith("t"):
                du, er = s6 + "st", s6
            else:
                du, er = s6 + "st", s6 + "t"
            if basis.endswith("werden"):
                er = s6 + "d"
        elif e_flag and braucht_e(s2):
            du, er = s2 + "est", s2 + "et"
        elif tun_art:
            du, er = s2 + "st", s2 + "t"
        else:
            du = s2 + "t" if zischend(s2) else s2 + "st"
            er = s2 + "t"
        ihr = s2 + ("et" if (e_flag and braucht_e(s2)) else "t")
        wir = basis if basis.endswith("en") or tun_art else s2 + "en"
        praes = {"ich": {s2 + "e"}, "du": {du}, "er": {er}, "wir": {wir}, "ihr": {ihr}, "sie": {wir}}
    # Präteritum
    def praeteritum(pt):
        if pt.endswith("e"):
            return {"ich": {pt}, "du": {pt + "st"}, "er": {pt}, "wir": {pt + "n"}, "ihr": {pt + "t"}, "sie": {pt + "n"}}
        if f7 == "-s" or zischend(pt):
            du_, ihr_ = pt + "est", pt + "t"
        elif pt.endswith(("d", "t")):
            du_ = {pt + "est", pt + "st"}
            ihr_ = pt + "et"
        else:
            du_, ihr_ = pt + "st", pt + "t"
        du_ = du_ if isinstance(du_, set) else {du_}
        return {"ich": {pt}, "du": du_, "er": {pt}, "wir": {pt + "en"}, "ihr": {ihr_}, "sie": {pt + "en"}}
    pr = praeteritum(praet)
    if praet_alt:
        for k, v in praeteritum(praet_alt).items():
            pr[k] |= v
    # Konjunktiv II
    def konj2(st):
        k = {"ich": {st + "e"}, "du": {st + "est"}, "er": {st + "e"}, "wir": {st + "en"}, "ihr": {st + "et"},
             "sie": {st + "en"}}
        if "n" not in f8 and not st.endswith(("d", "t")) and not zischend(st):
            k["du"].add(st + "st")       # gäbst neben gäbest
            k["ihr"].add(st + "t")       # gäbt neben gäbet
        return k
    k = konj2(k2)
    if k2alt:
        for kk, v in konj2(k2alt).items():
            k[kk] |= v
    konj1 = {"ich": {s2 + "e"}, "du": {s2 + "est"}, "er": {s2 + "e"}, "wir": {s2 + "en"}, "ihr": {s2 + "et"},
             "sie": {s2 + "en"}}
    if modal:
        imp = set()
    elif "i" in f8:
        imp = {s6}
    else:
        imp = {s2, s2 + "e"}
    return grundgeruest(inf, vorsilbe, basis, praes, pr, konj1, k, imp, praes["ihr"] if not modal else set(),
                        vorsilbe + part2, s2, benannt, modal=modal)


def grundgeruest(inf, vorsilbe, basis, praes, praet, konj1, konj2, imp_du, imp_ihr, partizip2, stamm, benannt,
                 modal):
    pa = Paradigma()
    unpers = benannt.get("unpersönlich", "").strip()
    k12 = benannt.get("k12ps", "").strip() not in ("", "0", "nein")
    personen = {"es": ["er"], "sie": ["er", "sie"]}.get(unpers, PERSONEN)
    if k12:
        personen = [x for x in personen if x not in ("ich", "du")]
    aus = lambda *namen: any(benannt.get(n, "").strip() == "0" for n in namen)
    finite = {}
    if not aus("Präsens", "Präsens Aktiv"):
        finite["Präsens"] = praes
        finite["Konjunktiv I"] = konj1
    if not aus("Präteritum", "Präteritum Aktiv"):
        finite["Präteritum"] = praet
        finite["Konjunktiv II"] = konj2
    for art, tabelle in finite.items():
        for person in personen:
            pa.formen[((art, person), False)] = set(tabelle.get(person, set()))
    if not unpers and not aus("Imperativ", "Imperativ Präsens Aktiv") and not modal:
        pa.formen[(("Imperativ", "du"), False)] = set(imp_du)
        pa.formen[(("Imperativ", "ihr"), False)] = set(imp_ihr)
    pa.formen[(("Infinitiv", None), False)] = {inf}
    if basis.endswith("en") or basis.endswith(("ln", "rn")):
        pa.formen[(("Partizip I", None), False)] = {inf + "d"}
    else:
        pa.formen[(("Partizip I", None), False)] = {vorsilbe + stamm + "end"}
    pa.formen[(("Partizip II", None), False)] = {partizip2}
    for extra in ("Partizip+",):
        if benannt.get(extra, "").strip():
            pa.formen[(("Partizip II", None), False)].add(vorsilbe + benannt[extra].strip())
    if benannt.get("Partizip veraltet", "").strip():
        f = benannt["Partizip veraltet"].strip()
        pa.formen[(("Partizip II", None), False)].add(f)
        pa.veraltet.add(f)
    if vorsilbe:
        pa.formen[(("zu-Infinitiv", None), False)] = {vorsilbe + "zu" + basis}
    # Überschreibungen anwenden (vor dem Bilden der Nebensatzformen)
    neben_ueber = {}
    for (slot, neben, alternativ), formen in ueberschreibungen(benannt).items():
        if neben:
            neben_ueber[slot] = formen
            continue
        ziel = pa.formen[(slot, False)]
        if not alternativ:
            ziel.clear()
        for f, veraltet in formen:
            ziel.add(f)
            if veraltet:
                pa.veraltet.add(f)
    # Trennbare Verben: finite Formen stehen im Hauptsatz in zwei Wörtern („hielt mit“), als ein Wort nur im
    # Nebensatz („mithielt“); Imperativ nur in zwei Wörtern.
    if vorsilbe and benannt.get("Nebensatzkonjugation", "einteilig").strip() in ("einteilig", ""):
        for (slot, neben), formen in list(pa.formen.items()):
            if slot[0] in ("Präsens", "Präteritum", "Konjunktiv I", "Konjunktiv II"):
                pa.formen[(slot, True)] = {vorsilbe + f for f in formen}
                pa.formen[(slot, False)] = set()
            elif slot[0] == "Imperativ":
                pa.formen[(slot, False)] = set()
        for slot, formen in neben_ueber.items():
            pa.formen[(slot, True)] = {f for f, _ in formen}
    elif vorsilbe:
        for (slot, neben), formen in list(pa.formen.items()):
            if slot[0] in ("Präsens", "Präteritum", "Konjunktiv I", "Konjunktiv II", "Imperativ"):
                pa.formen[(slot, False)] = set()
    return pa


def vorlage_lesen(titel, text):
    """Alle Konjugationsvorlagen einer Flexion-Seite → Liste von Paradigmen."""
    inf = titel.split(":", 1)[1]
    if not WORT.match(inf):
        return []
    ergebnis = []
    for m in AUFRUF.finditer(text):
        name = m.group(1).strip()
        teile = [t for t in re.split(r"\|(?![^{]*\}\})", m.group(2))]
        pos, benannt = [], {}
        for t in teile:
            if "=" in t and not t.strip().startswith("{{"):
                k, v = t.split("=", 1)
                k = k.strip()
                if re.fullmatch(r"\d+", k):
                    while len(pos) < int(k) - 1:
                        pos.append("")
                    if len(pos) == int(k) - 1:
                        pos.append(v.strip())
                    else:
                        pos[int(k) - 1] = v.strip()
                else:
                    benannt[k] = v
            else:
                pos.append(t.strip())
        if benannt.get("Wv", "").strip() or benannt.get("Infinitiv", "einteilig").strip() not in ("einteilig", ""):
            continue
        if name == "Deutsch Verb unregelmäßig":
            p = {str(i + 1): v for i, v in enumerate(pos)}
            p.update({k: v for k, v in benannt.items() if k == "T2"})
            pa = stark(inf, p, benannt)
        elif name.startswith("Deutsch Verb"):
            if name == "Deutsch Verb schwach trennbar reflexiv" or name == "Deutsch Verb schwach trennbar":
                vorsilbe, rest = (pos[0] if pos else ""), pos[1:]
            else:
                vorsilbe, rest = benannt.get("Teil 1", "").strip() + benannt.get("Teil 2", "").strip(), pos
            partizip = [x for x in rest if len(x) > 2]
            if not partizip:
                continue
            if not inf.startswith(vorsilbe):
                vorsilbe = ""
            pa = schwach(inf, vorsilbe, partizip[-1], benannt)
        else:
            continue
        if pa:
            ergebnis.append(pa)
    return ergebnis


# ---------------------------------------------------------------- Wiktionary lesen

class Sammler:
    def __init__(self):
        self.paradigmen = defaultdict(list)            # Verb -> [Paradigma]
        self.formseiten = defaultdict(set)              # (Grundform, Form) -> {(slot, nebensatz)}
        self.formseite_veraltet = set()                 # (Grundform, Form)
        self.andere_formen = defaultdict(set)           # (Grundform, "V"/"A") -> Formen (Tabellen, Deklinationen …)
        self.wortarten = defaultdict(set)               # Grundform -> Wortarten

    def flexion(self, titel, text):
        inf = titel.split(":", 1)[1]
        for pa in vorlage_lesen(titel, text):
            self.paradigmen[inf].append(pa)

    def abschnitt(self, titel, arten, zeilen):
        if not arten or not WORT.match(titel):
            return
        text = "\n".join(zeilen)
        verweise = [v.strip() for v in VERWEIS.findall(text)]
        if arten & GEBEUGT:
            gruppe = "V" if arten & {"Konjugierte Form", "Partizip I", "Partizip II", "Erweiterter Infinitiv"} else "A"
            # „veraltet“ zählt nur, wo es diese Form meint: Anmerkung („Dies ist eine veraltete Form …“),
            # „heutige Form: …“ bei den Nebenformen oder die Merkmalzeile selbst. In den Nebenformen
            # („veraltet: ward“) meint es dagegen die andere Form.
            bl = bloecke(zeilen)
            seite_veraltet = (any(sagt_veraltet(z) for k, zs in bl.items() if k.startswith("Anmerkung") for z in zs)
                              or any("heutige form" in z.lower() for z in bl.get("Nebenformen", [])))
            zeilen_je_form = defaultdict(lambda: [0, 0])     # lemma -> [Merkmalzeilen, davon veraltet]
            for z in zeilen:
                if not z.startswith("*"):
                    continue
                # Die Grundform ist fett verlinkt („des Verbs '''[[essen]]''' (auch [[aßest]])“). Ohne fetten Link
                # gilt der Link, auf den auch der Grundformverweis zeigt („[[scheren]] (häufiger [[geschoren]])“),
                # sonst der letzte Link der Zeile (davor stehen oft [[Verb]], [[Partizip]] …).
                fett = [l.strip() for l in FETT_LINK.findall(z)]
                alle_links = [l.strip() for l in LINK.findall(z)]
                passend = [v for v in verweise if v in alle_links]
                lemma = (fett[0] if fett else passend[0] if passend else alle_links[-1] if alle_links
                         else verweise[0] if verweise else None)
                if not lemma or not WORT.match(lemma):
                    continue
                m = MERKMAL.search(z)
                slot = None
                if m:
                    person = PERSONEN[(int(m.group(1)) - 1) + (3 if m.group(2) == "Plural" else 0)]
                    art = m.group(3)
                    if art == "Indikativ":
                        art = m.group(4)
                    slot = (art, person)
                elif "Partizip I " in z or z.rstrip().endswith("Partizip I"):
                    slot = ("Partizip I", None)
                elif "Partizip II" in z or "Partizip Perfekt" in z:
                    slot = ("Partizip II", None)
                elif "erweiterte" in z.lower() and "Infinitiv" in z:
                    slot = ("zu-Infinitiv", None)
                if slot and ("Konjugierte Form" in arten or slot[0] in ("Partizip I", "Partizip II", "zu-Infinitiv")):
                    self.formseiten[(lemma, titel)].add((slot, "Nebensatz" in z))
                    zeilen_je_form[lemma][0] += 1
                    zeilen_je_form[lemma][1] += sagt_veraltet(z)
                    if seite_veraltet:
                        self.formseite_veraltet.add((lemma, titel))
                else:
                    self.andere_formen[(lemma, gruppe)].add(titel)
            for lemma, (alle, alt) in zeilen_je_form.items():
                if alle and alle == alt:                       # jede Merkmalzeile sagt „veraltet“ (kiff, gebeut)
                    self.formseite_veraltet.add((lemma, titel))
            for v in verweise:
                if WORT.match(v):
                    self.andere_formen[(v, gruppe)].add(titel)
        eigen = arten - GEBEUGT
        if eigen and WORT.match(titel):
            self.wortarten[titel] |= eigen
            # Formen aus Übersichtstabellen („Deutsch Substantiv Übersicht“ usw.)
            in_tabelle = False
            for z in zeilen:
                if z.startswith("{{Deutsch ") and "Übersicht" in z:
                    in_tabelle = "V" if z.startswith("{{Deutsch Verb") else "A"
                    continue
                if in_tabelle:
                    if z.startswith("}}"):
                        in_tabelle = False
                        continue
                    m = PARAM.match(z)
                    if not m or not FORM_PARAM.match(m.group(1)):
                        continue
                    for f, _ in werte(m.group(2).replace("am ", "")):
                        self.andere_formen[(titel, in_tabelle)].add(f)

    def seite(self, titel, text):
        sprache, arten, zeilen = None, set(), []
        for z in text.split("\n"):
            k = z.strip()                      # vereinzelt eingerückte Überschriften (Gemeinschaft)
            m = SPRACHE.match(k)
            if m:
                if sprache == "Deutsch":
                    self.abschnitt(titel, arten, zeilen)
                sprache = m.group(2).strip()
                arten, zeilen = set(), []
                continue
            if sprache != "Deutsch":
                continue
            m = WORTART_UEBERSCHRIFT.match(k)
            if m and not k.startswith("===="):
                self.abschnitt(titel, arten, zeilen)
                arten, zeilen = set(WORTART.findall(m.group(1))), []
                continue
            zeilen.append(z)
        if sprache == "Deutsch":
            self.abschnitt(titel, arten, zeilen)


def sagt_veraltet(zeile):
    """„veraltet“, aber nicht „veraltend (oder veraltet)“ – z. B. „in Österreich veraltend oder veraltet“ (gemusst)."""
    z = zeile.lower()
    return "veraltet" in z and "veraltend" not in z


def bloecke(zeilen):
    """Abschnitt in Textbausteine zerlegen: {"Anmerkung": [...], "Nebenformen": [...], …}."""
    b, name = defaultdict(list), None
    for z in zeilen:
        m = re.match(r"\{\{([^{}|]+)\}\}\s*$", z.strip())
        if m:
            name = m.group(1).strip()
            continue
        if name:
            b[name].append(z)
    return b


def handliste(pfad):
    """veraltet_von_hand.txt: „Grundform: Form Form …“ je Zeile, # für Kommentare."""
    ergebnis = set()
    if os.path.exists(pfad):
        with open(pfad, encoding="utf-8") as f:
            for z in f:
                z = z.split("#", 1)[0].strip()
                if ":" in z:
                    verb, formen = z.split(":", 1)
                    ergebnis |= {(verb.strip(), x) for x in formen.split()}
    return ergebnis


def abzug_lesen(s, eingabe):
    titel, ns, text, im_text = None, None, [], False

    def fertig(t, n, inhalt):
        inhalt = html.unescape(inhalt)
        if n == "0":
            s.seite(t, inhalt)
        elif t.startswith("Flexion:") and "{{Deutsch Verb" in inhalt:
            s.flexion(t, inhalt)

    for zeile in eingabe:
        if im_text:
            ende = zeile.find("</text>")
            if ende >= 0:
                text.append(zeile[:ende])
                im_text = False
                fertig(titel, ns, "".join(text))
            else:
                text.append(zeile)
            continue
        z = zeile.strip()
        if z.startswith("<title>"):
            titel = html.unescape(z[7:-8])
        elif z.startswith("<ns>"):
            ns = z[4:-5]
        elif z.startswith("<text"):
            if z.endswith("/>"):
                continue
            rest = zeile[zeile.find(">") + 1:]
            ende = rest.find("</text>")
            if ende >= 0:
                fertig(titel, ns, rest[:ende])
            else:
                text, im_text = [rest], True


# ---------------------------------------------------------------- Ausgabe

def komma(x, stellen=2):
    """Zahl mit Dezimalkomma (Numbers mit deutscher Region liest „5.54“ sonst nicht als Zahl)."""
    return f"{x:.{stellen}f}".replace(".", ",")


def merkmal_text(slot, nebensatz):
    art, person = slot
    t = art if person is None else f"{art} {person}"
    return t + (" (Nebensatz)" if nebensatz else "")


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    wf_pfad, spiel_pfad, ziel = sys.argv[1:]
    os.makedirs(ziel, exist_ok=True)
    zipf = {}
    with open(wf_pfad, encoding="utf-8") as f:
        for z in f:
            w, v = z.rstrip("\n").split("\t")
            zipf.setdefault(w, float(v))
    with open(spiel_pfad, encoding="utf-8") as f:
        spiel = {z.strip() for z in f if z.strip()}

    s = Sammler()
    abzug_lesen(s, sys.stdin)

    # Verben: Formen aus Vorlagen und Formseiten zusammenführen
    verben = set(s.paradigmen) | {l for (l, _) in s.formseiten}
    eintraege = defaultdict(lambda: {"slots": set(), "quelle": set(), "veraltet": False})
    for verb in verben:
        for pa in s.paradigmen.get(verb, []):
            for (slot, neben), formen in pa.formen.items():
                for f in formen:
                    if WORT.match(f):
                        e = eintraege[(verb, f)]
                        e["slots"].add((slot, neben))
                        e["quelle"].add("Tabelle")
                        if f in pa.veraltet:
                            e["veraltet"] = True
    for (verb, f), slots in s.formseiten.items():
        e = eintraege[(verb, f)]
        e["slots"] |= slots
        e["quelle"].add("Formseite")
        if (verb, f) in s.formseite_veraltet:
            e["veraltet"] = True
    von_hand = handliste(os.path.join(os.path.dirname(os.path.abspath(__file__)), "veraltet_von_hand.txt"))
    for (verb, f) in von_hand:
        if (verb, f) in eintraege:
            eintraege[(verb, f)]["veraltet"] = True
            eintraege[(verb, f)]["quelle"].add("Handliste")

    # Prüfung: decken die Vorlagen die Formseiten ab?
    mit_tabelle = set(s.paradigmen)
    fs = [(v, f) for (v, f) in s.formseiten if v in mit_tabelle]
    gedeckt = [(v, f) for (v, f) in fs if "Tabelle" in eintraege[(v, f)]["quelle"]]
    fehlend = [(v, f) for (v, f) in fs if "Tabelle" not in eintraege[(v, f)]["quelle"]]

    # Grundformen: alle Formen sammeln, Häufigkeit summieren. Schlüssel (Titel, "V") für das Verb und (Titel, "A")
    # für andere Wortarten derselben Seite (SONDERN: Verb und Konjunktion; SEIN: Verb und Pronomen).
    formen_von = defaultdict(set)
    for (verb, f) in eintraege:
        formen_von[(verb, "V")].add(gross(f))
    for schl, formen in s.andere_formen.items():
        formen_von[schl] |= {gross(f) for f in formen if WORT.match(f)}
    for titel, arten in s.wortarten.items():
        if "Verb" in arten:
            formen_von[(titel, "V")].add(gross(titel))
        if arten - {"Verb"}:
            formen_von[(titel, "A")].add(gross(titel))

    # Gleich geschriebene Wörter (ABENTEUER: Substantiv und Imperativ von „abenteuern“; EINEN: Artikel und Verb)
    # werden nach geschätzter Häufigkeit der Grundformen aufgeteilt:
    #   - Nicht-Verben (Substantiv, Adjektiv, Artikel, Name …): Summe aller ihrer Formen,
    #   - Verben: Summe ihrer eindeutigen Formen, hochgerechnet mit dem Anteil, den diese Stellen bei Verben
    #     ohne Doppeldeutigkeit im Mittel haben (getrennt für trennbare und nicht trennbare Verben).
    anspruch = defaultdict(set)
    for lemma, formen in formen_von.items():
        for f in formen:
            if f in zipf:
                anspruch[f].add(lemma)
    haeuf = {f: 10 ** (zipf[f] - 9) for f in anspruch}
    stellen_von = defaultdict(set)                     # (Verb, Spielwort) -> {(slot, nebensatz)}
    for (verb, f), e in eintraege.items():
        stellen_von[(verb, gross(f))] |= e["slots"]

    def trennbar(verb):
        return any(n for w in formen_von[(verb, "V")] for _, n in stellen_von[(verb, w)])

    anteile = {True: defaultdict(float), False: defaultdict(float)}
    anzahl = {True: 0, False: 0}
    for verb in s.paradigmen:
        formen = [w for w in formen_von[(verb, "V")] if w in haeuf and stellen_von[(verb, w)]]
        gesamt = sum(haeuf[w] for w in formen)
        if gesamt < 1e-6 or any(len(anspruch[w]) > 1 for w in formen):   # selten (Zipf < 3) oder doppeldeutig
            continue
        t = trennbar(verb)
        anzahl[t] += 1
        for w in formen:
            for x in stellen_von[(verb, w)]:
                anteile[t][x] += haeuf[w] / len(stellen_von[(verb, w)]) / gesamt
    for t in anteile:
        for x in anteile[t]:
            anteile[t][x] /= max(1, anzahl[t])

    schaetzung = {}
    for lemma in formen_von:
        formen = [w for w in formen_von[lemma] if w in haeuf]
        alle = sum(haeuf[w] for w in formen)
        if lemma[1] == "A" or lemma[0] not in s.paradigmen:
            schaetzung[lemma] = alle
            continue
        eigen = [w for w in formen if len(anspruch[w]) == 1]
        abgedeckt = set()
        for w in eigen:
            abgedeckt |= stellen_von[(lemma[0], w)]
        anteil = sum(anteile[trennbar(lemma[0])].get(x, 0) for x in abgedeckt)
        schaetzung[lemma] = min(alle, sum(haeuf[w] for w in eigen) / max(anteil, 0.05))
    gewicht = defaultdict(float)
    for f, lemmata in anspruch.items():
        summe = sum(schaetzung[l] for l in lemmata)
        for l in lemmata:
            gewicht[l] += haeuf[f] * (schaetzung[l] / summe if summe > 0 else 1 / len(lemmata))
    gz = {l: (math.log10(gewicht[l]) + 9 if gewicht[l] > 0 else 0.0) for l in formen_von}
    besitzer = defaultdict(set)                      # Spielwort -> {(Grundform, Gruppe)}
    for lemma, formen in formen_von.items():
        for f in formen:
            besitzer[f].add(lemma)
    gnote = {l: grundformnote(z) for l, z in gz.items()}

    # Konjugationen schreiben
    zeilen = []
    for (verb, f), e in eintraege.items():
        zeilen.append((verb, f, e))
    imp_kurz = defaultdict(bool)   # Verb hat einen Imperativ Singular ohne -e
    ich_lang = defaultdict(bool)   # Verb hat ein „ich“-Präsens auf -e
    for verb, f, e in zeilen:
        if any(slot == ("Imperativ", "du") and not f.endswith("e") for slot, _ in e["slots"]):
            imp_kurz[verb] = True
        if any(slot == ("Präsens", "ich") and f.endswith("e") for slot, _ in e["slots"]):
            ich_lang[verb] = True
    zaehl_noten = defaultdict(int)
    verbnoten = defaultdict(list)                    # Spielwort -> [(Verb, Gesamtnote)]
    verben_je_wort = defaultdict(set)                # Spielwort -> Verben, zu denen es als Form gehört
    for verb, f, e in zeilen:
        verben_je_wort[gross(f)].add(verb)

    def eindeutig(w):
        """Gehört die Schreibung zu genau einer Grundform (gleich welcher Wortart)?"""
        return len(set(besitzer.get(w, ())) | {(v, "V") for v in verben_je_wort.get(w, ())}) == 1
    with open(os.path.join(ziel, "konjugationen.tsv"), "w", encoding="utf-8") as aus:
        aus.write("Grundform\tForm\tSpielwort\tMerkmale\tFormnote\tGrundformnote\tGesamtnote\t"
                  "Zipf Grundform (geschätzt)\tZipf Form\tIm Spiel\tQuelle\tAuch Form von\n")
        reihenfolge = ["Infinitiv", "zu-Infinitiv", "Partizip I", "Partizip II", "Präsens", "Präteritum",
                       "Konjunktiv I", "Konjunktiv II", "Imperativ"]
        def schluessel(z):
            verb, f, e = z
            best = min((reihenfolge.index(s[0]), PERSONEN.index(s[1]) if s[1] else 0, n) for s, n in e["slots"])
            return (verb.lower(), verb, best, f)
        for verb, f, e in sorted(zeilen, key=schluessel):
            slots = sorted(e["slots"], key=lambda sn: (reihenfolge.index(sn[0][0]),
                                                      PERSONEN.index(sn[0][1]) if sn[0][1] else 0, sn[1]))
            haeufig = gnote.get((verb, "V"), 5) == 1
            fnote = min(formnote(verb, slot, f, neben, imp_kurz[verb], ich_lang[verb], haeufig) for slot, neben in slots)
            if e["veraltet"]:
                fnote = 6
            g = gnote.get((verb, "V"), 5)
            ges = max(fnote, g)
            # Messung zuerst (13.12.2026): Gehört die Schreibung nur zu diesem Verb und ist sie selbst gemessen,
            # darf die Note nicht schlechter sein als die des Messwerts (MÖCHTEST, HÄTTEST: 5 → 2).
            # Ausnahme: Das Präteritum der häufigsten Verben bleibt bei deinem Beschluss vom 13.12. (Note 2: GING, GAB).
            if ges < 6 and eindeutig(gross(f)) and zipf.get(gross(f), 0) > 0:
                praeteritum_beschluss = haeufig and verb not in HILFS_MODAL and fnote == 2 and any(
                    sl == ("Präteritum", p) for sl, _ in slots for p in ("ich", "er", "wir", "sie"))
                ges = max(min(ges, grundformnote(zipf[gross(f)])), 2 if praeteritum_beschluss else 1)
            zaehl_noten[ges] += 1
            w = gross(f)
            verbnoten[w].append((verb, ges))
            aus.write(f"{verb}\t{f}\t{w}\t{'; '.join(merkmal_text(sl, n) for sl, n in slots)}\t{fnote}\t{g}\t{ges}\t"
                      f"{komma(gz.get((verb, 'V'), 0), 1)}\t{komma(zipf.get(w, 0))}\t{'ja' if w in spiel else 'nein'}\t"
                      f"{'+'.join(sorted(e['quelle']))}\t"
                      f"{', '.join(sorted({l for l, _ in besitzer.get(w, ())} - {verb}, key=str.lower))}\n")

    # Grundformen schreiben
    with open(os.path.join(ziel, "grundformen.tsv"), "w", encoding="utf-8") as aus:
        aus.write("Grundform\tWortart\tZipf Grundform (geschätzt)\tGrundformnote\tAnzahl Formen\tIm Spiel\n")
        schluessel_liste = {(v, "V") for v in verben}
        for titel, arten in s.wortarten.items():
            if "Verb" in arten:
                schluessel_liste.add((titel, "V"))
            if (arten - {"Verb"}) - NAME - SONST:
                schluessel_liste.add((titel, "A"))
        for lemma, gruppe in sorted(schluessel_liste, key=lambda k: (k[0].lower(), k[0], k[1])):
            arten = ["Verb"] if gruppe == "V" else sorted(s.wortarten.get(lemma, set()) - {"Verb"} - NAME - SONST)
            w = gross(lemma)
            k = (lemma, gruppe)
            aus.write(f"{lemma}\t{', '.join(arten)}\t{komma(gz.get(k, 0), 1)}\t{gnote.get(k, 5)}\t"
                      f"{len(formen_von.get(k, ()))}\t{'ja' if w in spiel else 'nein'}\n")

    # Spielwörter: jedes Wort des Spielwörterbuchs mit einer Note – der besten aller Lesarten
    #   Verbform        → Gesamtnote der Form
    #   Grundform       → Grundformnote
    #   gebeugte Form   → Grundformnote der Grundform (bei gebeugten Partizipien: Note des Partizips)
    #   sonst           → Note aus der gemessenen Häufigkeit des Wortes selbst, nicht gemessen → 7 (unbekannt)
    def grundnote(lemma, gruppe):
        if gruppe == "A" and lemma not in s.wortarten:        # z. B. „gehaltene“ → „gehalten“ (Partizip)
            noten = [n for _, n in verbnoten.get(gross(lemma), ())]
            noten += [gnote.get(k, 5) for k in besitzer.get(gross(lemma), ()) if k[1] == "A" and k[0] in s.wortarten]
            if noten:
                return min(noten), ("Partizip" if verbnoten.get(gross(lemma)) else "gebeugte Form")
        if gruppe == "V":
            return gnote.get((lemma, gruppe), 5), "Verb"
        return gnote.get((lemma, gruppe), 5), ", ".join(sorted(s.wortarten.get(lemma, set()) - {"Verb"})) or "?"

    def bewerte(w):
        noten, arten_w, lemmata = [], [], []
        for verb, ges in verbnoten.get(w, ()):
            noten.append(ges)
            arten_w.append("Verbform")
            lemmata.append(f"{verb} (Verb)")
        for lemma, gruppe in sorted(besitzer.get(w, ()), key=lambda k: (k[0].lower(), k)):
            if gruppe == "V" and any(v == lemma for v, _ in verbnoten.get(w, ())):
                continue
            n, wortart = grundnote(lemma, gruppe)
            noten.append(n)
            arten_w.append("Verbform" if gruppe == "V" else
                           "Grundform" if gross(lemma) == w else "gebeugte Form")
            lemmata.append(f"{lemma} ({wortart})")
        if noten:
            note = min(noten)
            # Messung zuerst, für alle Wortarten: Gehört die Schreibung nur zu einer Grundform und ist sie selbst
            # gemessen, darf die Note nicht schlechter sein als die des Messwerts.
            # Verbformen sind schon bei den Konjugationen so behandelt.
            if note < 6 and eindeutig(w) and zipf.get(w, 0) > 0 and not verbnoten.get(w):
                note = min(note, grundformnote(zipf[w]))
        else:
            z = zipf.get(w, 0)
            note = grundformnote(z) if z > 0 else UNBEKANNT
            arten_w.append("nur gemessen" if z > 0 else "unbekannt")
        return note, list(dict.fromkeys(arten_w)), list(dict.fromkeys(lemmata))

    # Zusammensetzungen: Das Spiel nimmt (Regel „Zusammensetzungen“, Standard an) auch Wörter aus
    # Anfang + Mitte* + Ende an (anfang.txt, mitte.txt, ende.txt neben dem Spielwörterbuch). Alle bekannten
    # davon (Wiktionary oder wordfreq) bekommen ihre Note wie oben; jede weitere siehe zusammensetzungsnote.
    ordner = os.path.dirname(os.path.abspath(spiel_pfad))

    def teile(name):
        pfad = os.path.join(ordner, name + ".txt")
        if not os.path.exists(pfad):
            return set()
        with open(pfad, encoding="utf-8") as f:
            return {z.strip() for z in f if z.strip()}

    anfang, mitte, ende = teile("anfang"), teile("mitte"), teile("ende")

    def zusammensetzung(w):
        """Wie Lexikon.istZusammensetzung in der App: jeder Teil mindestens 2 Buchstaben."""
        n = len(w)
        if n < 4 or not anfang or not ende:
            return False
        gemerkt = {}

        def rest(i):
            if i not in gemerkt:
                gemerkt[i] = w[i:] in ende or any(w[i:j] in mitte and rest(j) for j in range(i + 2, n - 1))
            return gemerkt[i]
        return any(w[:j] in anfang and rest(j) for j in range(2, n - 1))

    laengste = max(len(w) for w in spiel)
    brett = re.compile(r"^[A-ZÄÖÜ]{4,%d}$" % laengste)
    zusammen = sorted(w for w in set(besitzer) | set(verbnoten) | set(zipf)
                      if w not in spiel and brett.match(w) and zusammensetzung(w))

    # Erst alle bekannten Noten (Wiktionary oder gemessen) – sie gehen als Notenlisten in die App.
    zeilen_spiel = []
    bekannt = {}
    for liste, als in ((sorted(spiel), "Wortliste"), (zusammen, "Zusammensetzung")):
        for w in liste:
            note, arten_w, lemmata = bewerte(w)
            if arten_w != ["unbekannt"]:
                bekannt[w] = note
            zeilen_spiel.append((w, als, note, arten_w, lemmata))

    # Unbekannte Zusammensetzungen bekommen die Note ihres seltensten Teils (Nutzer, 13.12.2026), damit selbst
    # gebaute Wörter wie HAUSKATZENTÜR nicht automatisch als selten gelten. Ein Teil zählt mit seiner bekannten
    # Note, auch ohne Fugenlaut (ARBEITS → ARBEIT) oder als Stamm (SCHREIB → SCHREIBEN); sonst unbekannt (7).
    # Bei mehreren Zerlegungen gilt die beste. Dieselbe Regel steht in der App (Woerterbuch.note).
    def teilnote(t):
        kandidaten = [t] + [t[:-len(f)] for f in FUGEN_WEG if t.endswith(f) and len(t) - len(f) >= 2]
        kandidaten += [t + f for f in FUGEN_DAZU]
        noten = [bekannt[k] for k in kandidaten if k in bekannt]
        return min(noten) if noten else UNBEKANNT

    def zusammensetzungsnote(w):
        n = len(w)
        if n < 4:
            return None
        gemerkt = {}

        def rest(i):                      # beste (Note, Teile) für w[i:]
            if i not in gemerkt:
                best = (teilnote(w[i:]), [w[i:]]) if w[i:] in ende else None
                for j in range(i + 2, n - 1):
                    if w[i:j] in mitte:
                        r = rest(j)
                        if r is not None:
                            v = (max(teilnote(w[i:j]), r[0]), [w[i:j]] + r[1])
                            if best is None or v[0] < best[0]:
                                best = v
                gemerkt[i] = best
            return gemerkt[i]
        best = None
        for j in range(2, n - 1):
            if w[:j] in anfang:
                r = rest(j)
                if r is not None:
                    v = (max(teilnote(w[:j]), r[0]), [w[:j]] + r[1])
                    if best is None or v[0] < best[0]:
                        best = v
        return best

    zaehl_spiel = defaultdict(int)
    zaehl_zus = defaultdict(int)
    zaehl_art = defaultdict(int)
    with open(os.path.join(ziel, "spielwoerter.tsv"), "w", encoding="utf-8") as aus:
        aus.write("Spielwort\tNote\tIm Spiel als\tArt\tGrundformen\tZipf Wort\n")
        for w, als, note, arten_w, lemmata in zeilen_spiel:
            if arten_w == ["unbekannt"]:
                z = zusammensetzungsnote(w)
                if z is not None:
                    note, arten_w, lemmata = z[0], ["aus Teilen"], ["Teile: " + "·".join(z[1])]
            (zaehl_spiel if als == "Wortliste" else zaehl_zus)[note] += 1
            if als == "Wortliste":
                zaehl_art[arten_w[0] if len(arten_w) == 1 else "mehrere"] += 1
            aus.write(f"{w}\t{note}\t{als}\t{', '.join(arten_w)}\t{'; '.join(lemmata)}\t"
                      f"{komma(zipf.get(w, 0))}\n")

    # Notenlisten für die App (woerterbuch-bauen): je Note die Wörter mit bekannter Note.
    os.makedirs(os.path.join(ziel, "noten"), exist_ok=True)
    for n in range(1, 7):
        with open(os.path.join(ziel, "noten", f"note{n}.txt"), "w", encoding="utf-8") as aus:
            for w in sorted(w for w, x in bekannt.items() if x == n):
                aus.write(w + "\n")

    # Prüfbericht
    with open(os.path.join(ziel, "pruefung.txt"), "w", encoding="utf-8") as aus:
        aus.write(f"Verben mit Konjugationstabelle: {len(mit_tabelle)}\n")
        aus.write(f"Verben nur mit Formseiten: {len(verben - mit_tabelle)}\n")
        aus.write(f"Formseiten zu Verben mit Tabelle: {len(fs)}, davon aus der Tabelle gebildet: {len(gedeckt)} "
                  f"({100 * len(gedeckt) / max(1, len(fs)):.1f} %)\n")
        for t, name in ((False, "nicht trennbar"), (True, "trennbar")):
            aus.write(f"\nAnteil der Formstellen an allen Verbformen ({name}, Mittel aus {anzahl[t]} eindeutigen Verben):\n")
            for x, v in sorted(anteile[t].items(), key=lambda kv: -kv[1])[:20]:
                aus.write(f"  {merkmal_text(*x):32s} {100 * v:5.1f} %\n")
        aus.write("\nVerben mit mehreren Konjugationstabellen, die verschiedene Formen ergeben (zur Durchsicht:\n"
                  "veraltete Formen in Werkzeuge/veraltet_von_hand.txt eintragen). Form[Tabelle] Zipf:\n")
        for verb, pas in sorted(s.paradigmen.items()):
            if len(pas) < 2:
                continue
            teile = []
            for slot in [("Präteritum", "er"), ("Partizip II", None), ("Präsens", "er"), ("Konjunktiv II", "er")]:
                nr = defaultdict(set)
                for i, pa in enumerate(pas):
                    for f in pa.formen.get((slot, False), ()):
                        nr[f].add(i + 1)
                if len(nr) > 1 and any(len(v) < len(pas) for v in nr.values()):
                    teile.append(merkmal_text(slot, False) + ": " + " / ".join(
                        f"{f}{sorted(v)} {zipf.get(gross(f), 0):.1f}" for f, v in nr.items()))
            if teile:
                aus.write(f"  {verb}\t{' ; '.join(teile)}\n")
        aus.write("\nFormseiten, die die Tabelle nicht bildet (Grundform, Form, Merkmale):\n")
        for v, f in sorted(fehlend):
            aus.write(f"  {v}\t{f}\t{'; '.join(merkmal_text(sl, n) for sl, n in sorted(s.formseiten[(v, f)], key=str))}\n")
    print(f"Verben: {len(verben)} (mit Tabelle {len(mit_tabelle)}), Formen: {len(eintraege)}", file=sys.stderr)
    print(f"Formseiten gedeckt: {len(gedeckt)}/{len(fs)}", file=sys.stderr)
    print("Gesamtnoten:", dict(sorted(zaehl_noten.items())), file=sys.stderr)
    print(f"Spielwörter: {sum(zaehl_spiel.values())}, Noten {dict(sorted(zaehl_spiel.items()))}", file=sys.stderr)
    print("  nach Art:", dict(sorted(zaehl_art.items(), key=lambda kv: -kv[1])), file=sys.stderr)
    print(f"Bekannte Zusammensetzungen: {sum(zaehl_zus.values())}, Noten {dict(sorted(zaehl_zus.items()))}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
