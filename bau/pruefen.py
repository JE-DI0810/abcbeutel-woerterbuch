"""Prüfung der fertigen WWD1-Datei, unabhängig vom Import."""
import json
from fachlich import ZWEI, zerlegung
# Gelten nur über ihre Teile, wie im bisherigen Spiel (RegelTests.swift:54)
ZUSAMMEN = {'HAUSTÜR','FUSSBALL','MITARBEITER','GEMEINSCHAFT'}
# Claude-v4: TÄT und FRUG gelten im bisherigen Spiel nicht und sind damit neue Kurzwörter; sie gelten erst nach
# Familienfreigabe (Entscheidung vom 19.12.2026; TÄT laut WortbauTests ohnehin Sache der Familienliste).
MUSS = set('GEMEINSCHAFT HERAUSGABE ZURECHT EUREN BESTEHENDEN HAUSTÜR MITARBEITER FUSSBALL MÜLLER WOLF ERNST GING MÖCHTEST'.split())
NEIN = set('ANNA HANS MARIA MERKEL FACEBOOK BMW CPU DNA PS TO IS QI SVEN FRITZCHEN'.split())
VERBOT = NEIN | set('LIESCHEN YOUTUBE AMAZON MICROSOFT FIREFOX ABS LCD DS ON MY ME AS CETERA CLAUSUS BERLIN BERLINS PETER UNO LKW HAMBURG AMERIKA TOLKIEN SAMSUNG BECKER'.split())
KONFLIKTE = set('HUNT BAUME ZERDACHT BADEWAHNE POPKORN'.split())
NOTEN = {w:2 for w in 'GAB KAM GING HÄTTEST KÖNNTEST MÖCHTEST'.split()} | {'BUK':6}


FILES = ('Wortwerk/Ressourcen/woerterbuch.wwd',
         'WortwerkKern/Sources/WortwerkKern/Dreiergruppen.swift',
         'WortwerkKern/Sources/WortwerkKern/BekannteWoerter.swift')
import wwd

def audit(root,blocked=()):
    tables = [set(g) for g in wwd.decode((root/FILES[0]).read_bytes())]
    if len(tables)!=10:
        raise ValueError('WWD1 muss zehn Graphen enthalten')
    words,first,middle,last,*notes = tables
    def accepted(w):
        return w in words or bool(zerlegung(w,first,middle,last))
    def grade(w):
        return next((i for i,t in enumerate(notes,1) if w in t),7)
    def effective(w):
        if grade(w)!=7 or not zerlegung(w,first,middle,last):
            return grade(w)
        def part(t):
            variants = [t]+[t[:-len(f)] for f in ('ES','EN','ER','S','N','E') if t.endswith(f) and len(t)-len(f)>=2]
            return min(grade(x) for x in variants+[t+'E',t+'EN',t+'N'])
        def end(i):
            choices = [part(w[i:])] if i and w[i:] in last else []
            for j in range(i+2,len(w)-1):
                if w[i:j] in (middle if i else first):
                    choices.append(max(part(w[i:j]),end(j)))
            return min(choices,default=7)
        return end(0)
    bad = []
    def test(name, failures):
        if failures:
            bad.append([name,sorted(failures)])
    test('Pflichtwörter fehlen',{w for w in MUSS if not accepted(w)})
    test('Nur als Zusammensetzung',MUSS-words-ZUSAMMEN)
    # Zurückgestellte Wörter dürfen nicht in der Wortliste stehen; über eine Zerlegung dürfen sie gelten.
    test('Zurückgestellt, aber in der Wortliste',set(blocked)&words)
    test('Verboten, aber angenommen',{w for w in VERBOT if accepted(w)})
    test('Computerbeispiele gültig',{w for w in KONFLIKTE if accepted(w)})
    test('Zweier abweichend',{w for w in words if len(w)==2} ^ ZWEI)
    test('Zusammensetzung fehlt',{w for w in ('HAUSTÜR','KÜCHENTISCHLAMPE','VORBAR','UHRLAUB') if not zerlegung(w,first,middle,last)})
    test('HAUSTÜR gilt ohne Zusammensetzungen',{'HAUSTÜR'}&words)
    test('Notenabweichung',{f'{w}: {grade(w)} statt {n}' for w,n in NOTEN.items() if grade(w)!=n or w not in words})
    if sum(map(len,notes))!=len(set().union(*notes)):
        raise ValueError('Mehrfache Note')
    with (root/'Woerterbuch/haeufigkeit/spielwoerter.tsv').open(encoding='utf8') as f:
        next(f)
        for row in f:
            w,n,kind,*_ = row.split('\t')
            if effective(w)!=int(n) or not accepted(w) or (kind=='Wortliste')!=(w in words):
                raise ValueError(f'Inkonsistente Spielwortliste: {w}')
    info = dict(woerter=len(words),zweier=sum(len(w)==2 for w in words),
                dreier=sum(len(w)==3 for w in words),pflicht_gueltig=sorted(w for w in MUSS if accepted(w)),
                verboten_gueltig=sorted(w for w in NEIN if accepted(w)),
                noten={w:grade(w) for w in NOTEN},fehler=bad)
    (root/'Pruefung/abnahme.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return info
