"""Profil ohne Wiktionary und wordfreq. Nur deklarierte CC0- oder eigene Eingaben."""
from collections import Counter, defaultdict
from math import log10, isfinite
import json
import re
import unicodedata
from quellen import normal, lines, CATEGORIES

def lexdata(path):
    words,nouns,suspect = set(),set(),set()
    owners = defaultdict(set)
    for row in lines(path):
        row = row.strip().removesuffix(',')
        if row in ('','[',']'):
            continue
        obj = json.loads(row)
        if obj['language']!='Q188':
            continue
        kind = obj['lexicalCategory']
        def values(data):
            return {normal(val['value']) for key,val in data.items() if key in {'de','de-de'}}-{''}
        base = values(obj['lemmas'])
        forms = set(base)
        for f in obj.get('forms',[]):
            forms.update(values(f['representations']))
        if kind not in CATEGORIES or not base:
            suspect.update(forms)
            continue
        words.update(forms)
        if kind=='Q1084':
            nouns.update(forms)
        for word in forms:
            owners[word].update(base)
    return (words,nouns,suspect,{},set()), owners

def corpus(path):
    # Wortgrenzen ohne Aufspalten von Bindestrichwörtern und Apostrophen.
    counts = Counter()
    total = 0
    for row in lines(path):
        for token in re.findall(r"[\w]+(?:[-’'‑][\w]+)*",unicodedata.normalize('NFC',row)):
            total += 1
            if (word:=normal(token)):
                counts[word]+=1
    if not counts:
        raise ValueError('Leeres Korpus')
    return {w:round(9+log10(n/total),4) for w,n in counts.items()}

def frequencies(path):
    freq = {}
    for row in lines(path):
        if not row.strip() or row.startswith('#'):
            continue
        raw,z = row.rstrip('\n').split('\t')
        z = float(z.replace(',','.'))
        if not isfinite(z) or not 0<=z<=9:
            raise ValueError('Ungültiger Zipf-Wert')
        if (w:=normal(raw)):
            freq[w]=max(freq.get(w,0),z)
    return freq

def grades(base, owners, freq, archaic):
    from fachlich import zerlegung
    from quellen import NAMES
    words,a,m,e = [set((base/'abgeglichen'/(n+'.txt')).read_text(encoding='utf8').splitlines()) for n in NAMES]
    if not words.intersection(freq):
        raise ValueError('Keine gemeinsamen Wörter mit den Frequenzdaten')
    folder = base/'haeufigkeit'
    (folder/'noten').mkdir(parents=True)
    old = set()
    for row in lines(archaic):
        old.update(normal(x) for x in row.partition('#')[0].partition(':')[2].split())
    mass = Counter()
    for w in sorted(words):
        if freq.get(w,0):
            for lemma in owners.get(w,()):
                mass[lemma]+=10**(freq[w]-9)/len(owners[w])
    def grade(z):
        return 1+sum(z<t for t in (5,4,3,2)) if z>0 else 7
    groups = [[] for _ in range(6)]
    with (folder/'spielwoerter.tsv').open('w',encoding='utf8') as out:
        print('Spielwort\tNote\tIm Spiel als\tArt\tGrundformen\tZipf Wort',file=out)
        for w in sorted(words | {w for w in freq if w not in words and zerlegung(w,a,m,e)}):
            z = freq.get(w,0)
            lemmas = sorted(owners.get(w,()))
            n = min([grade(9+log10(mass[l])) for l in lemmas if mass[l]] or [grade(z)])
            if len(lemmas)==1:
                n = min(n,grade(z))
            if w in old:
                n = 6
            if n<=6:
                groups[n-1].append(w)
            print(w,n,'Wortliste' if w in words else 'Zusammensetzung','Lexem',','.join(lemmas),z,sep='\t',file=out)
    for i,group in enumerate(groups,1):
        (folder/'noten'/f'note{i}.txt').write_text(''.join(w+'\n' for w in group),encoding='utf8')
