#!/usr/bin/env python3
"""ABCBeutel – isolierte Prüfläufe. Kein Zugriff auf das bisherige Spielwörterbuch."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import shutil
import datetime
import bewertung, csvpaket, fachlich, formen, offen, pruefen, wwd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent  # Wurzel dieses Bausatzes
XML = 'dewiktionary-latest-pages-articles-multistream.xml.bz2'
XML_HASH = '07758d0cc643a43a5e407dff586f399a92d2b1922a804ee26049dff5cdef1dff'
FREQ_HASH = '8ef04d3f4a28fb48d800d25fa80a96d90a5f80c8496c9a453f99f887c6ad3c12'
CACHE = {'merkmale.tsv':'6d335a35ec91a14bfa38a28ac9df6e302a7d43da776079fe6f4eed0cb17c6872','wortarten.tsv':'f4f4c2a1a38f58e5bd3fcb35093ea19e0689f011a3b6b2a1011dde229613c9ec',
         'verb.tsv':'5b457f419072314f4309811bf2f7f9f11b5b8e4b8aabacabcd1f196f4f15f16d'}
SCRIPTS = 'pipeline quellen fachlich offen formen auslesen merkmale bewertung wwd pruefen csvpaket'.split()

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def verified(path,expected):
    if not path.is_file() or sha(path)!=expected:
        raise ValueError(f'Quelle fehlt oder SHA-256 weicht ab: {path}')
    return path

def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf8')

def allowed(path,p):
    path = path.resolve()
    if any(x.lower().startswith('qs-') for x in path.parts) or any(x.lower() in {'abgeglichen','kontrolllauf','sigil','ersatz'} for x in path.parts) or path.suffix.lower() in {'.dic','.aff','.wwd'} or (path.is_relative_to(p) and not path.is_relative_to(HERE)):
        raise ValueError(f'Eingabe muss aus bau/ oder von außerhalb kommen: {path}')
    return path

def sources(a):
    p=a.projekt.resolve()
    tool=p/'Werkzeuge'
    result={}
    def own(file):
        digest=sha(file)
        result[str(file)]=dict(sha256=digest,quelle=file.as_uri(),fassung=digest[:12],
            datum=datetime.date.fromtimestamp(file.stat().st_mtime).isoformat(),
            lizenz='Projektintern, keine externe Lizenz zugesichert')
    for s in SCRIPTS:
        own(HERE/(s+'.py'))
    for s in ['spasswoerter.txt','erlaubliste.txt','sperrliste.txt','namensliste.txt','veraltet_von_hand.txt','dreiergruppen_erzeugen.py','bekannte_woerter_erzeugen.py']:
        own(tool/s)
    own(allowed(a.regeln,p))
    if a.noten and a.noten.exists():
        own(allowed(a.noten,p))
    if a.bisher:
        own(a.bisher.resolve())
        result[str(a.bisher.resolve())]['lizenz']='Nur Prüfvergleich (Zurückhalten neuer Kurzwörter), keine Wortquelle'
    if a.modus=='wiktionary':
        for s in ['wordfreq_lesen.py','formen_auslesen.py']:
            own(tool/s)
        own(p/'Woerterbuch/wordfreq/LIZENZ.txt')
        xml=verified(p/'Woerterbuch/wiktionary'/XML,XML_HASH)
        wf=verified(p/'Woerterbuch/wordfreq/large_de.msgpack.gz',FREQ_HASH)
        result[str(xml)]=dict(sha256=XML_HASH,quelle='https://dumps.wikimedia.org/dewiktionary/20261201/',
            urheber='Mitwirkende des deutschen Wiktionary',fassung='Abzug laut Projekt',datum='2026-12-01',lizenz='CC BY-SA 4.0')
        result[str(wf)]=dict(sha256=FREQ_HASH,quelle='https://pypi.org/project/wordfreq/3.1.1/',
            urheber='Robyn Speer et al.',fassung='3.1.1, large_de.msgpack.gz',datum='2026-12-13',lizenz='CC BY-SA 4.0')
        return result,(xml,wf)
    if not a.quellen:
        raise ValueError('Wikidata benötigt --quellen DATEI.json mit separatem Herkunftsnachweis je Eingabe.')
    path=allowed(a.quellen,p)
    meta=json.loads(path.read_text(encoding='utf8'))
    if set(meta) not in ({'lexeme','korpus'},{'lexeme','zipf'}):
        raise ValueError('Erwartet: lexeme und entweder korpus oder zipf')
    files={}
    for role,info in meta.items():
        required='datei quelle fassung datum lizenz sha256 urheber'.split()
        if not all(isinstance(info.get(k),str) and info[k].strip() for k in required):
            raise ValueError(f'Unvollständige Quellenangabe für {role}')
        datetime.date.fromisoformat(info['datum'])
        if info['lizenz'] not in {'CC0-1.0','Eigenwerk'} or info['sha256'] in {XML_HASH,FREQ_HASH,*CACHE.values(),'6f218af20ae1ee176e5d057be7abbccf1ea810ace838bd01ebf282cec5d7cb94'}:
            raise ValueError('Nur unabhängige CC0- oder eigene Eingaben zulässig')
        f=verified(allowed(path.parent/info['datei'],p),info['sha256'])
        result[str(f)]=info
        files[role]=f
    if len(set(files.values()))!=2:
        raise ValueError('Zwei unabhängige Quelldateien erforderlich')
    return result,files

def prepare(a,root,files):
    tool=a.projekt.resolve()/'Werkzeuge'
    b=root/'Woerterbuch'
    b.mkdir(parents=True)
    if a.modus=='wiktionary':
        xml,wf=files
        raw=HERE/'Rohdaten' if a.cache else b/'roh'
        if not a.cache:
            raw.mkdir()
            bewertung.execute(HERE/'auslesen.py',raw/'wortarten.tsv',dump=xml)
            formen.extract(tool/'formen_auslesen.py',xml,raw/'verb.tsv')
            bewertung.execute(HERE/'merkmale.py',tool/'formen_auslesen.py',raw/'merkmale.tsv',dump=xml)
        for k,v in CACHE.items():
            verified(raw/k,v)
        bewertung.execute(tool/'wordfreq_lesen.py',wf,b/'zipf.tsv')
        freq=offen.frequencies(b/'zipf.tsv')
        data=fachlich.wiki_data(raw/'wortarten.tsv',raw/'verb.tsv',raw/'merkmale.tsv',freq)
    else:
        data,owners=offen.lexdata(files['lexeme'])
        if not data[0]:
            raise ValueError('Keine deutschen Lexeme')
        freq=offen.corpus(files['korpus']) if 'korpus' in files else offen.frequencies(files['zipf'])
        (b/'zipf.tsv').write_text(''.join(f'{w}\t{freq[w]}\n' for w in sorted(freq)),encoding='utf8')
    bisher=None
    if a.bisher:
        # Nur Prüfvergleich: hält neue Kurzwörter bis zur Familienfreigabe zurück, fügt nichts hinzu.
        bisher={w for w in a.bisher.read_text(encoding='utf8').split() if len(w)<=4}
    blocked=fachlich.filter_data(data,b/'abgeglichen',tool,a.regeln,freq,bisher=bisher)
    if a.modus=='wiktionary':
        bewertung.grades(a.projekt.resolve(),root,xml,b/'zipf.tsv')
    else:
        offen.grades(b,owners,freq,tool/'veraltet_von_hand.txt')
    if a.noten and a.noten.exists():
        bewertung.noten_von_hand(root,a.noten)
    bewertung.helpers(a.projekt.resolve(),root)
    wwd.build(root)
    csvpaket.build(root)
    pruefen.audit(root,blocked)

def finish(a,root,inputs,test):
    review=root/'Pruefung'
    result=json.loads((review/'abnahme.json').read_text(encoding='utf8'))
    issues=['Historischen Vergleich getrennt auswerten, Simulation ausstehend','Familienfreigabe ausstehend',
            'Spielstände, gemischte Geräteversionen und Verteilung offen']
    if result['fehler']:
        issues.append('Fachliche Prüfungen fehlgeschlagen')
    for name in ('entscheidungsbedarf','mischfaelle_offen','gesperrte_zerlegungen','redaktion_offen','vorgaben_ohne_quellbeleg','wortbau_oet'):
        n=len((review/(name+'.tsv')).read_text(encoding='utf8').splitlines())-1
        if n:
            issues.append(f'{name}: {n} prüfen')
    if test!=0:
        issues.append('Swift-Tests nicht bestanden oder nicht ausgeführt')
    if a.modus=='wiktionary':
        issues.append('CC BY-SA: App-Store-Verteilung nicht geklärt')
        text=('ENTWURF · Deutsches Wiktionary, Abzug 01.12.2026 laut Projekt, bearbeitet. '
              'Mitwirkende siehe Versionsgeschichte des jeweiligen Artikels unter https://de.wiktionary.org/ . '
              'https://dumps.wikimedia.org/dewiktionary/\nWortarten und Wortformen ausgewertet, Wörter '
              'vereinheitlicht und gefiltert, Zusammensetzungen, Noten und Wortgraphen erzeugt. '
              'Wiktionary und wordfreq-Daten sowie daraus abgeleitete Daten: CC BY-SA 4.0 '
              'https://creativecommons.org/licenses/by-sa/4.0/\n\n'+
              (a.projekt/'Woerterbuch/wordfreq/LIZENZ.txt').read_text(encoding='utf8'))
    else:
        issues.append('Eigenangaben und Lexem-Verbnoten gegen vollständige Grammatik prüfen')
        text='ENTWURF · Deutsche Formen normalisiert, gefiltert und nach Häufigkeit bewertet.\n'+ '\n'.join(
            f"{d['urheber']} · {d['fassung']} · {d['datum']} · {d['lizenz']} · {d['quelle']}" for d in inputs.values() if 'urheber' in d)
    (root/'Quellen.txt').write_text(text,encoding='utf8')
    (root/'NICHT_FREIGEGEBEN.txt').write_text('\n'.join(issues)+'\n',encoding='utf8')
    files={str(f.relative_to(root)):sha(f) for f in root.rglob('*') if f.is_file() and f.name!='manifest.json'}
    save(root/'manifest.json',dict(freigabe=False,modus=a.modus,python=sys.version,aufruf=sys.argv,
        eingaben=inputs,ausgaben=files,swift_exit=test,offen=issues,
        schritte=['Quellen prüfen','Import und Formen','Handlisten und Prüfentscheidungen','Zusammensetzungen',
                  'Noten','Swift-Tabellen','WWD1 und Rücklesen','Abnahme und Swift-Test']))
    print('Prüffassung – keine Freigabe.',result,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modus',choices=['wikidata','wiktionary'])
    parser.add_argument('ziel',type=Path)
    parser.add_argument('--projekt',type=Path,default=PROJECT)
    parser.add_argument('--regeln',type=Path,default=HERE/'entscheidungen.tsv')
    parser.add_argument('--quellen',type=Path)
    parser.add_argument('--cache',action='store_true')
    parser.add_argument('--noten',type=Path,default=HERE/'noten_von_hand.tsv',help='Noten von Hand: WORT<TAB>NOTE<TAB>Begründung')
    a=parser.parse_args()
    a.bisher=None  # kein Vergleich mit fremden Wortlisten
    dst=a.ziel.resolve()
    if dst.exists() or a.ziel.is_symlink() or dst.is_relative_to(a.projekt.resolve()):
        parser.error('Neues Ziel außerhalb dieses Ordners angeben.')
    if (a.cache and a.modus!='wiktionary') or (a.quellen and a.modus!='wikidata'):
        parser.error('Unpassende Quellenoption')
    inputs,files=sources(a)
    dst.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dst.parent,prefix='.abc-') as name:
        root=Path(name)/'build'
        prepare(a,root,files)
        finish(a,root,inputs,None)
        root.rename(dst)
    return 2  # Prüffassung ohne Freigabe, für CI ausdrücklich kein Erfolg

if __name__=='__main__':
    sys.exit(main())
