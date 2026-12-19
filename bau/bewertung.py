"""Aufruf der unveränderten Projektgeneratoren in einem eigenen Arbeitsordner."""
import bz2
import os
from pathlib import Path
import shutil
import subprocess
import sys

def execute(script, *args, dump=None):
    cmd = [sys.executable, '-s', '-P', '-B', '-X', 'utf8', str(script), *map(str,args)]
    env = {k:v for k,v in os.environ.items() if not k.startswith('PYTHON')}
    env['PYTHONHASHSEED']='0'
    if not dump:
        subprocess.run(cmd, check=True, env=env)
        return
    with bz2.open(dump, 'rb') as src, subprocess.Popen(cmd, stdin=subprocess.PIPE,env=env) as proc:
        with proc.stdin:
            shutil.copyfileobj(src, proc.stdin, 1024*1024)
        if proc.wait():
            raise subprocess.CalledProcessError(proc.returncode, cmd)

# Claude-v4: Notengrenzen der Grundformnote (Zipf ≥ Grenze → Note 1–4), geeicht mit noten_eichen.py, damit jede
# Note ungefähr so viele Wörter enthält wie im bisherigen Spiel (Computerstufen bleiben gleich stark).
# Das Projektwerkzeug bleibt unverändert; der Lauf verwendet eine Kopie mit diesen Grenzen.
GRENZEN = (5.0, 4.07, 3.12, 2.25)   # geeicht am 19.12.2026 (Lauf 8)
ORIGINAL = 'GRUNDFORM_GRENZEN = [(5.0, 1), (4.0, 2), (3.0, 3), (2.0, 4)]'

def bewerter(project, ziel, grenzen=None):
    """Kopie von formen_auslesen.py mit den gewünschten Notengrenzen nach ZIEL schreiben."""
    grenzen = grenzen or GRENZEN
    text = (project/'Werkzeuge/formen_auslesen.py').read_text(encoding='utf8')
    if text.count(ORIGINAL) != 1:
        raise ValueError('Notengrenzen in formen_auslesen.py nicht gefunden')
    neu = 'GRUNDFORM_GRENZEN = [' + ', '.join(f'({g!r}, {i})' for i, g in enumerate(grenzen, 1)) + ']'
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text.replace(ORIGINAL, neu), encoding='utf8')
    # Das Werkzeug liest die Handliste veralteter Formen neben sich selbst.
    shutil.copyfile(project/'Werkzeuge/veraltet_von_hand.txt', ziel.parent/'veraltet_von_hand.txt')
    return ziel

def grades(project, root, dump, frequency, grenzen=None):
    base = root/'Woerterbuch'
    tool = bewerter(project, root/'Werkzeuge/formen_auslesen.py', grenzen)
    execute(tool, frequency, base/'abgeglichen/woerter.txt', base/'haeufigkeit', dump=dump)

def helpers(project, root):
    (root/'WortwerkKern/Sources/WortwerkKern').mkdir(parents=True,exist_ok=True)
    (root/'Werkzeuge').mkdir(exist_ok=True)
    for name in ('dreiergruppen_erzeugen.py', 'bekannte_woerter_erzeugen.py'):
        execute(shutil.copyfile(project/'Werkzeuge'/name,root/'Werkzeuge'/name))

def noten_von_hand(root, datei):
    """Claude-v4: Noten einzelner Wörter von Hand setzen (z. B. englisch überhöhte Häufigkeit).
    Nur Wörter, die schon eine Note haben; das Wort wandert in die angegebene Notendatei."""
    ordner = root/'Woerterbuch/haeufigkeit/noten'
    regeln = {}
    for zeile in datei.read_text(encoding='utf8').splitlines():
        if not zeile.strip() or zeile.startswith('#'):
            continue
        wort, note, *_ = zeile.split('\t')
        if note not in {'1','2','3','4','5','6'}:
            raise ValueError(f'Note von Hand ungültig: {zeile}')
        regeln[wort] = int(note)
    listen = {i: set((ordner/f'note{i}.txt').read_text(encoding='utf8').split()) for i in range(1, 7)}
    alle = set().union(*listen.values())
    fehlt = sorted(w for w in regeln if w not in alle)
    if fehlt:
        print('Noten von Hand ohne bisherige Note übersprungen:', ' '.join(fehlt), flush=True)
    for wort, note in regeln.items():
        if wort in alle:
            for i in listen:
                listen[i].discard(wort)
            listen[note].add(wort)
    for i, woerter in listen.items():
        (ordner/f'note{i}.txt').write_text(''.join(w + '\n' for w in sorted(woerter)), encoding='utf8')
    # Die Gesamtliste mit einer Note je Spielwort muss dazu passen.
    spiel = root/'Woerterbuch/haeufigkeit/spielwoerter.tsv'
    zeilen = spiel.read_text(encoding='utf8').splitlines(True)
    for k, zeile in enumerate(zeilen[1:], 1):
        teile = zeile.split('\t')
        if teile[0] in regeln and teile[0] in alle:
            teile[1] = str(regeln[teile[0]])
            zeilen[k] = '\t'.join(teile)
    spiel.write_text(''.join(zeilen), encoding='utf8')
