"""Normalisierung und unabhängige Quellen für das Wortwerk-Alphabet."""
import bz2
import gzip
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ'
NAMES = ('woerter', 'anfang', 'mitte', 'ende')
# Nomen, Verb, Adjektiv, Adverb, Präposition, Konjunktion, Pronomen, Interjektion.
CATEGORIES = {'Q1084','Q24905','Q34698','Q380057','Q4833830','Q36484','Q36224','Q83034'}

def normal(raw):
    s = unicodedata.normalize('NFC', raw.strip())
    if not re.fullmatch('[a-zA-ZäöüÄÖÜßẞ]+', s):
        return ''
    s = s.replace('ẞ', 'SS').upper()
    return s if 2 <= len(s) <= 15 else ''

def lines(path):
    opener = {'.bz2': bz2.open, '.gz': gzip.open}.get(path.suffix, open)
    with opener(path, 'rt', encoding='utf-8-sig') as f:
        yield from f

def lexemes(path):
    """Wikibase JSON-Dump mit einem Objekt pro Zeile, optional als JSONL."""
    for i, line in enumerate(lines(path), 1):
        line = line.strip()
        if line in ('[', ']', ''):
            continue
        obj = json.loads(line.removesuffix(','))
        if not isinstance(obj, dict):
            raise ValueError(f'Zeile {i}: ein Lexem je Zeile erforderlich')
        if obj.get('language') != 'Q188' or obj.get('lexicalCategory') not in CATEGORIES:
            continue
        noun = obj['lexicalCategory'] == 'Q1084'
        for data in [obj['lemmas']] + [form['representations'] for form in obj['forms']]:
            for language in ('de', 'de-de'):
                raw = data.get(language, {}).get('value', '')
                w = normal(raw)
                if w:
                    yield w, noun

def wiki(path):
    for line in lines(path):
        raw, cls, kinds = line.rstrip('\r\n').split('\t')
        w = normal(raw)
        if w and cls == 'normal':
            yield w, 'Substantiv' in kinds.split(',')

def custom(path):
    for line in lines(path):
        raw, _, kind = line.strip().partition('\t')
        if raw and not raw.startswith('#'):
            w = normal(raw)
            if w:
                yield w, kind == 'Substantiv'

def parts(nouns, minimum):
    """Nur wiederholt belegte linke Teile und beobachtete rechte Teile."""
    pairs = []
    counts = Counter()
    for word in sorted(nouns):
        for i in range(3, len(word)-2):
            left, right = word[:i], word[i:]
            if right not in nouns:
                continue
            if left in nouns or any(left.endswith(f) and len(left)-len(f)>=3 and
                                    left[:-len(f)] in nouns for f in ('S','ES','EN','ER','N','E')):
                counts[left] += 1
                pairs.append((left,right))
    first = {w for w in counts if counts[w] >= minimum}
    last = {b for a,b in pairs if a in first}
    return first, first & last, last

def prepare(source, mode, target, minimum, allow=None, block=None):
    target.mkdir(parents=True, exist_ok=True)
    words, nouns = set(), set()
    for word, noun in {'wiktionary':wiki,'wikidata':lexemes,'liste':custom}[mode](source):
        words.add(word)
        if noun:
            nouns.add(word)
    if not words:
        raise ValueError('Keine brauchbaren Wörter in der Quelle')
    if allow:
        for w, noun in custom(allow):
            words.add(w)
            if noun:
                nouns.add(w)
    denied = {w for w,_ in custom(block)} if block else set()
    words -= denied
    if not words:
        raise ValueError('Leerer Wortbestand nach Filterung')
    sets = (words, *parts(nouns & words, minimum))
    for name, items in zip(NAMES, sets):
        with (target / (name+'.txt')).open('w', encoding='utf-8') as f:
            f.writelines(w+'\n' for w in sorted(items - denied))
    return [len(group - denied) for group in sets]

def rules(target, files):
    if not files:
        return
    paths = [target/(name+'.txt') for name in NAMES]
    sets = [set(path.read_text(encoding='utf-8').splitlines()) for path in paths]
    words, first, middle, last = sets
    for path in files:
        for i,line in enumerate(lines(path),1):
            fields = line.partition('#')[0].split()
            if not fields:
                continue
            op, *args = fields
            fields = [normal(w) for w in args]
            if not all(fields) or op not in ('+','-','*') or len(fields)!=(2 if op=='*' else 1):
                raise ValueError(f'{path}:{i}: ungültige Regel')
            if op=='+':
                words.add(fields[0])
            elif op=='-':
                for group in sets:
                    group.discard(fields[0])
            else:
                a,b = fields
                first.add(a)
                last.add(b)
                words.discard(a+b)
    if not words:
        raise ValueError('Keine Wörter übrig')
    for path, group in zip(paths,sets):
        with path.open('w',encoding='utf-8') as f:
            f.writelines(w+'\n' for w in sorted(group))
