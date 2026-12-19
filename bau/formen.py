"""Paradigmen aus der projektinternen Grammatik, ausschließlich aus dem XML-Abzug."""
import bz2
import importlib.util
import sys
from pathlib import Path
from quellen import normal


def extract(tool, dump, target):
    spec = importlib.util.spec_from_file_location('grammatik', tool)
    grammar = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = grammar
    spec.loader.exec_module(grammar)
    s = grammar.Sammler()
    with bz2.open(dump, 'rt', encoding='utf8') as stream:
        grammar.abzug_lesen(s, stream)
    with target.open('w', encoding='utf8') as out:
        for verb, tables in sorted(s.paradigmen.items()):
            base = normal(verb)
            if not base:
                continue
            forms = set()
            for table in tables:
                for (slot, _), values in table.formen.items():
                    for value in values:
                        word = normal(value)
                        if word:
                            forms.add((word, slot[0]))
            for word, kind in sorted(forms):
                print(base, word, kind, sep='\t', file=out)

if __name__ == '__main__':
    extract(*map(Path,sys.argv[1:]))
