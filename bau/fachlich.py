"""Entscheidungen für den Prüfbestand. Keine Altbestände als Eingabe."""
from pathlib import Path
from collections import defaultdict
from functools import lru_cache
import csv
from quellen import normal, lines, custom, parts, NAMES
from auslesen import NAME, GEBEUGT

ORDENTLICH = {'Substantiv','Verb','Adjektiv','Adverb','Interjektion','Präposition','Konjunktion','Pronomen',
              'Personalpronomen','Indefinitpronomen','Artikel','Numerale','Partikel'}
# Namensregel (Entscheidung des Nutzers vom 19.12.2026): Namen zählen nicht. Ein Wort gilt, wenn es eine dieser
# Lesarten hat oder Form eines Worts mit einer solchen Lesart ist.
LESART = ORDENTLICH|{'Grußformel','Possessivpronomen','Demonstrativpronomen','Relativpronomen','Reflexivpronomen',
    'Interrogativpronomen','Reziprokpronomen','Hilfsverb','Lokaladverb','Temporaladverb','Modaladverb',
    'Konjunktionaladverb','Pronominaladverb','Interrogativadverb','Subjunktion','Postposition','Onomatopoetikum',
    'Gradpartikel','Antwortpartikel','Modalpartikel','Fokuspartikel','Negationspartikel','Vergleichspartikel',
    'Abtönungspartikel','Wiederholungszahlwort'}
PRONOMENARTIG = {'Pronomen','Personalpronomen','Possessivpronomen','Indefinitpronomen','Demonstrativpronomen',
    'Relativpronomen','Interrogativpronomen','Reflexivpronomen','Reziprokpronomen','Artikel','Numerale'}
FORMWORTART = {'Adjektiv','Partizip I','Partizip II','Komparativ','Superlativ'}|PRONOMENARTIG
# Die 39 Zweierwörter des bisherigen Spiels (19.12.2026 berichtigt: vorher fehlten die sechs mit Umlaut).
ZWEI = set('AB AH AM AN AR AU BÖ DA DU EH EI ER ES EX GO HA HI HÜ IM IN JA JE NA NU NÖ OB OH PI PO SO TU UM UR WO XI ZU ÄH ÖD ÖL'.split())
def zerlegung(w, first, middle, last):
    @lru_cache(None)
    def rest(i):
        if i and w[i:] in last:
            return [w[i:]]
        for j in range(i+2,len(w)-1):
            if w[i:j] in (middle if i else first):
                tail = rest(j)
                if tail:
                    return [w[i:j]]+tail
    return rest(0)

class Lesarten(dict):
    def __init__(self):
        super().__init__()
        self.kurz=set()
        self.name_links={}
        self.flex=set()
        self.fraglich=set()
        self.normal=set()
        self.pronomen=set()
        self.info={}
        self.verbformen=set()
        # Claude-v4 (19.12.2026): alle Wortarten und Verweise je Wort, für die Namensregel.
        self.lesart={}
        self.verweise={}

    def andere_lesart(self,w):
        """Hat das Wort im Wiktionary eine Bedeutung, die kein Name ist? Entweder eine eigene Wortart
        (Substantiv, Verb, Adjektiv …) oder es ist eine Form eines Worts, das selbst kein bloßer Name ist."""
        def arten(x):
            return self.lesart.get(x) or set(self.get(x,'').split(','))
        t=arten(w)
        # Eigene Wortart (auch die Überschrift „Deklinierte Form, Substantiv“ trägt Substantiv) oder eine Form,
        # die nur gewöhnliche Wörter haben (Konjugierte Form, Partizip, Komparativ …).
        if t & LESART or t & (GEBEUGT-{'Deklinierte Form'}):
            return True
        # Bloße „Deklinierte Form“: Adjektiv- und Pronomenformen (KLEINEN, ALTES, LEISES, DEINS). Ist die Grundform nur
        # Substantiv oder Verb, ist es der Genitiv des Namens (KLAUSES, MERKELS, ZEITS); ein bloßes -S an einem
        # Adjektiv ebenso (URBANS, GETREUS).
        if 'Deklinierte Form' in t:
            for b in self.verweise.get(w,()):
                tb=arten(b)
                if tb & PRONOMENARTIG:
                    return True
                if tb & FORMWORTART and (w!=b+'S' or b.endswith('E')):
                    return True
        return False

def wiki_data(path, verbs, extra=None, freq=None):
    words, nouns, names, old, participles, bases = (set() for _ in range(6))
    refs, mixed = {}, Lesarten()
    freq=freq or {}
    if extra:
        for row in lines(extra):
            w,tag=row.strip().split('\t')
            if tag.startswith('Form:'):
                mixed.pronomen.add((w,tag[5:]))
            else:
                mixed.info[w]=tag
    for row in lines(path):
        w, cls, kinds, links = row.rstrip('\n').split('\t')
        if not normal(w):
            continue
        tags = set(kinds.split(','))
        if cls=='name' and links:
            mixed.name_links[w]=set(links.split(','))
        if cls=='gebeugt' and not links and 'Deklinierte Form' in tags:
            # Nur tatsächlich belegte Deklinationen mit fehlender Verknüpfung.
            refs[w]=[w[:-len(end)] for end in ('EN','ES','EM','ER','E') if w.endswith(end) and len(w)-len(end)>=3]
        if links and cls=='normal':
            if any((freq.get(b,0)>=3.5 or ('Deklinierte Form' in tags and set(mixed.info.get(b,'').split(',')) & {'Adjektiv','Substantiv'} and freq.get(b,0)>=2.5)) and len(b)>=3 for b in links.split(',')):
                mixed.flex.add(w)
            elif tags=={'Konjugierte Form','Verb'} and freq.get(w,0)>=4 and not mixed.info.get(w):
                mixed.fraglich.add(w)
        if cls == 'alt':
            old.add(w)
            continue
        if tags & NAME or cls == 'name':
            names.add(w)
        if 'Possessivpronomen' in tags and cls=='normal' and not extra:
            # Possessivartikel werden nach dem Muster des unbestimmten Artikels flektiert.
            stem=w[:-2]+'R' if w.endswith('ER') and w[-3:-2] in {'A','E','I','O','U'} else w
            mixed.pronomen.update((w,stem+end) for end in ('E','ER','ES','EM','EN'))
        if cls == 'normal':
            mixed.lesart[w]=tags
            if links:
                mixed.verweise[w]=links.split(',')
            mixed.normal.add(w)
            words.add(w)
            if 'Substantiv' in tags:
                nouns.add(w)
            if 'Verb' in tags:
                bases.add(w)
            if tags & NAME:
                mixed[w] = kinds
            if tags & {'Partizip I','Partizip II'}:
                participles.add(w)
        if cls == 'gebeugt' and links:
            refs[w] = links.split(',')
    for row in lines(verbs):
        base, word, kind = row.rstrip('\n').split('\t')
        if base not in bases or word in old:
            continue
        words.add(word)
        mixed.verbformen.add(word)
        if kind=='Konjunktiv II' and word.endswith('E') and len(word)>=4 and freq.get(word[:-1],0)>=2.5:
            words.add(word[:-1])
            mixed.flex.add(word[:-1])
        if kind=='Imperativ' and word+'E' in words and not word.endswith('E') and len(word)>=4:
            mixed.kurz.add(word)
        if kind in {'Partizip I','Partizip II'}:
            participles.add(word)
    # Nur belegte Verweisketten auflösen, keine unbelegten Wortteile aufnehmen.
    for _ in range(4):
        extra = {w for w, links in refs.items() if any(b in words and b not in names for b in links)}
        if not extra - words:
            break
        words.update(extra)
    for p in participles:
        for ending in ('E','EN','EM','ER','ES'):
            if normal(p+ending):
                words.add(p+ending)
    words.update(f for base,f in mixed.pronomen if base in words and normal(f))
    for w in names & words:
        mixed.setdefault(w,'Nebeneintrag')
    return words-old, nouns, names, mixed, old

def spasswoerter(tool):
    """Die Spaßwörter der verwirrten Computer (Werkzeuge/spasswoerter.txt); sie dürfen nie gelten."""
    return {w for w,_ in custom(tool/'spasswoerter.txt')}

def decisions(path):
    result = {}
    for i, row in enumerate(lines(path),1):
        if not row.strip() or row.startswith('#'):
            continue
        w, op, reason = row.rstrip('\n').split('\t')
        if w != normal(w) or not w or w in result or op not in ('+','-','?') or not reason.strip():
            raise ValueError(f'{path}:{i} ungültige oder doppelte Entscheidung')
        result[w] = op
    return result

def report(folder, name, items, freq, details=None):
    with (folder/(name+'.tsv')).open('w',encoding='utf8') as out:
        print('Wort','Zipf','Grund',sep='\t',file=out)
        for w in sorted(items,key=lambda w:(-freq.get(w,0),w)):
            print(w, freq.get(w,0), (details or {}).get(w,''),sep='\t',file=out)

def filter_data(data, target, tool, decision_path, freq, minimum=5, bisher=None):
    words,nouns,names,mixed,old=data
    info=getattr(mixed,'info',{})
    pronouns={f for base,f in getattr(mixed,'pronomen',()) if base in words}
    review=target.parent.parent/'Pruefung'
    review.mkdir(exist_ok=True)
    hand=lambda name:{w for w,_ in custom(tool/(name+'.txt'))}
    manual=hand('erlaubliste')
    name_words=hand('namensliste')
    name_words |= {w+'S' for w in name_words if w+'S' in words and 'Substantiv' not in info.get(w+'S','')}
    report(review,'namen_ganz',name_words,freq)
    dec=decisions(decision_path)
    allow=manual|ZWEI|{w for w in dec if dec[w]=='+'}
    deny=hand('sperrliste')|{w for w in dec if dec[w]=='-'}
    hold={w for w in dec if dec[w]=='?'}
    if allow & (deny|old|hold) or any(len(w)==2 and w not in ZWEI for w in allow):
        raise ValueError('Widersprüchliche Handlisten oder abweichende Zweier')
    # Von Hand zugelassene Substantive mit in der Quelle belegtem Genitiv/Plural.
    for w,lemmas in getattr(mixed,'name_links',{}).items():
        if manual & lemmas and w not in deny|hold|old|name_words:
            allow.add(w)
    for w in (names|name_words)&words:
        mixed.setdefault(w,'Namensverdacht')
    report(review,'mischfaelle',mixed,freq,mixed)
    report(review,'vorgaben_ohne_quellbeleg',allow-words,freq)
    report(review,'redaktion_offen',hold,freq)
    # Die Handliste hat Vorrang. Bei Namen ist ein gewöhnlicher deutscher
    # Haupteintrag stärker als ein bloßer Verweis auf eine Verbform.
    reasons={w:'Hand-Sperrliste' for w in deny}
    reasons.update({w:'Handgeprüfter Name' for w in name_words-allow})
    reasons.update({w:'Redaktionelle Rückfrage' for w in hold})
    reasons.update({w:'Nur Name oder Kürzel' for w in names-words-allow})
    archaic=set()
    for line in lines(tool/'veraltet_von_hand.txt'):
        archaic.update(normal(w) for w in line.partition('#')[0].partition(':')[2].split())
    shortforms=getattr(mixed,'kurz',set())
    flex=getattr(mixed,'flex',set())
    weak=getattr(mixed,'fraglich',set())
    oet={w for w in words if w.endswith('ÖT') and w not in allow}
    for w in words-allow:
        if w in reasons:
            continue
        z=freq.get(w,0)
        tags=set(info.get(w,'').split(','))-{''}
        strong=tags-{'Versalien','Entlehnung','Kurzform'}
        if len(w)==2:
            reasons[w]='Nicht unter den 33 Zweiern'
        elif w in oet:
            reasons[w]='ÖT bis zur Familienentscheidung'
        elif 'Versalien' in tags and ('Kurzform' in tags or len(w)<=4):
            reasons[w]='Versalien oder Initialwort'
        elif w in weak:
            reasons[w]='Seltene Verbgrundform neben sehr häufiger Schreibung'
        elif w in mixed and w not in pronouns:
            # Namensregel (19.12.2026): Namen (Vor-, Nachname, Ort …) zählen nicht. Ein Mischfall gilt, wenn das
            # Wiktionary eine andere Lesart belegt – eigene Wortart oder Form eines gewöhnlichen Worts (KACHELN,
            # HÜGELS, AMME, MALTEN); sonst nicht (KLAUSES). Die Häufigkeit spielt keine Rolle.
            if not (hasattr(mixed,'andere_lesart') and mixed.andere_lesart(w)):
                reasons[w]='Nur Name, keine andere Lesart im Wiktionary'
        # Claude-v4: Ein Dreierwort mit Zipf ab 2,5 gilt, wenn es eine eigene gewöhnliche deutsche Lesart hat
        # oder eine Form aus einer Verbtabelle ist (HUF, EMU, ÖSE, WOK). Seltenere Dreier gehen in die Durchsicht.
        if len(w)==3 and z<3 and w not in archaic and not (w in flex and z>=2.5) and not (
                z>=2.5 and (strong & ORDENTLICH or w in getattr(mixed,'verbformen',()))):
            reasons.setdefault(w,'Seltenes Dreierwort ohne eigene Lesart')
    # Claude-v4 (Entscheidung der Familie vom 19.12.2026): Kurze Wörter bis 4 Buchstaben, die im bisherigen
    # Spiel nicht gelten, gelten erst nach einer Freigabe (+ in der Entscheidungsdatei). Der bisherige Bestand
    # dient nur diesem Zurückhalten; er fügt nie ein Wort hinzu.
    if bisher is not None:
        for w in words-allow:
            if len(w)<=4 and w not in bisher:
                reasons.setdefault(w,'Neues Kurzwort, Familienfreigabe ausstehend')
        report(review,'kurz_neu_offen',{w for w,r in reasons.items() if r=='Neues Kurzwort, Familienfreigabe ausstehend'}-allow,freq,reasons)
    blocked=set(reasons)-allow
    short={w for w in words & blocked if len(w)==3}
    report(review,'dreier_offen',short,freq,reasons)
    report(review,'zweier_abgelehnt',{w for w in words&blocked if len(w)==2},freq,reasons)
    report(review,'wortbau_oet',oet,freq,reasons)
    report(review,'mischfaelle_offen',set(mixed)&blocked,freq,reasons)
    report(review,'mischfaelle_automatisch',set(mixed)-blocked-allow,freq,mixed)
    report(review,'zurueckgestellt',blocked,freq,reasons)
    # Seltener, ungeklärter Bestand bleibt separat erhalten. Keine Auswahl nach Rangplatz.
    priority=hold|oet|{w for w in blocked-deny-name_words if len(w)>2 and (
        (w in words and freq.get(w,0)>=3) or freq.get(w,0)>=4.5)}
    report(review,'entscheidungsbedarf',priority,freq,reasons)
    candidates=getattr(mixed,'normal',words)
    report(review,'haeufige_quellwoerter',sorted(candidates,key=lambda w:(-freq.get(w,0),w))[:10000],freq,reasons)
    words=(words|allow)-blocked
    ns=nouns&words
    first,middle,last=parts(ns,minimum)
    # Wiederholt belegte linke Teile mit häufigem freiem Wort als Basis.
    # Auch ein selbständiges häufiges Wort kann links in Nominalkomposita stehen.
    from collections import Counter
    counts=Counter()
    for w in ns:
        for i in range(3,len(w)-2):
            if w[i:] in ns and w[:i] in words and freq.get(w[:i],0)>=4:
                counts[w[:i]]+=1
    first.update(w for w,n in counts.items() if n>=max(500,minimum))
    # Claude-v4: Anfangsteile, die kein Substantiv sind (STELL-PLATZ, WOHN-EINHEIT, SOZIAL-FORSCHUNG,
    # ZWISCHEN-STAND, RÜCK-NAHME): Verbstamm, Adjektiv, Adverb oder Präposition, belegt in mindestens
    # `minimum` Substantiven des Bestands, deren Rest selbst ein Substantiv ist.
    stems=Counter()
    for w in ns:
        for i in range(3,len(w)-2):
            left,right=w[:i],w[i:]
            if right in ns and left not in ns and (left in words or left+'EN' in words or left+'N' in words):
                stems[left]+=1
    def art(x):
        return set(info.get(x,'').split(','))
    def stamm(left):
        if art(left) & {'Adjektiv','Adverb','Präposition'}:
            return True
        return any('Verb' in art(left+e) for e in ('EN','N'))
    first.update(w for w,n in stems.items() if stamm(w) and n>=(minimum if len(w)>=4 else 4*minimum))
    last.update(parts(ns,1)[2])
    last.update(w for w in ns if len(w)>=3 and freq.get(w,0)>=1.4)
    # Mittelteile brauchen Belege in beiden Positionen, keine Erweiterung über die Frequenzliste.
    # Claude-v4: Ein Mittelteil mit drei Buchstaben braucht mindestens drei belegte Substantive, in denen es
    # zwischen Anfangs- und Endteil steht (sonst gilt Unsinn wie FREMD+FAX+BAR, RegelTests.swift:43).
    belegt=Counter()
    for w in ns:
        for i in range(3,len(w)-5):
            if w[:i] in first:
                for j in (i+3,):
                    if w[i:j] in middle and w[j:] in last:
                        belegt[w[i:j]]+=1
    middle.difference_update({m for m in middle if len(m)==3 and belegt[m]<3})
    for group in (first,middle,last):
        group.difference_update(blocked)
    # Claude-v4: Ein zurückgestelltes Wort, das sich zerlegen lässt, gilt als Zusammensetzung weiter
    # (heute z. B. WEINACHTEN = WEIN + ACHTEN). Häufige Bausteine wie WEIN, STEIN oder LAND werden dafür
    # nicht mehr entfernt; die Fälle stehen nur zur Durchsicht in gesperrte_zerlegungen.tsv.
    conflicts={}
    for w in sorted(blocked|old):
        if (split:=zerlegung(w,first,middle,last)):
            conflicts[w]='+'.join(split)+' (gilt als Zusammensetzung)'
    # Harte Fälle dürfen auch als Zusammensetzung nicht gelten: Hand-Sperrliste, redaktionelle Rückfragen
    # und die mitgelieferten Spaßwörter der App (BetrunkenTests: ein Spaßwort darf kein gültiges Wort sein).
    # Dafür wird der Randbaustein entfernt, der in weniger Substantiven des Bestands vorkommt, und protokolliert.
    def uses(part,links):
        return sum(1 for n in ns if len(n)>len(part) and (n.startswith(part) if links else n.endswith(part)))
    for w in sorted(deny|hold|spasswoerter(tool)):
        while (split:=zerlegung(w,first,middle,last)):
            left,right=split[0],split[-1]
            cut=left if uses(left,True)<=uses(right,False) else right
            conflicts[w]='+'.join(split)+' → Baustein '+cut+' entfernt'
            (first if cut==left else last).discard(cut)
    report(review,'gesperrte_zerlegungen',conflicts,freq,conflicts)
    # Claude-v4: Zusammengesetzte Substantive, die das Spiel über ihre Teile ohnehin annimmt, stehen wie im
    # bisherigen Spiel nicht in der Wortliste (bei abgeschalteter Regel gilt HAUSTÜR nicht, RegelTests.swift:54).
    # An der Annahme bei eingeschalteter Regel ändert das nichts.
    compound_only={w for w in (words&nouns)-allow if len(w)>=6 and zerlegung(w,first,middle,last)}
    report(review,'nur_als_zusammensetzung',compound_only,freq)
    words-=compound_only
    target.mkdir(parents=True,exist_ok=True)
    for name,group in zip(NAMES,(words,first,middle,last)):
        (target/(name+'.txt')).write_text(''.join(w+'\n' for w in sorted(group)),encoding='utf8')
    return blocked
