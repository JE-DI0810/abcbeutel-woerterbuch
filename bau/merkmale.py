"""Zusätzliche Merkmale aus den deutschen Abschnitten des originalen Abzugs."""
import sys,re,unicodedata
from pathlib import Path
# Wird mit -P gestartet (bewertung.execute): eigenen Ordner für die Nachbarmodule ergänzen.
sys.path.insert(0,str(Path(__file__).resolve().parent))
import auslesen as a
from quellen import normal
from collections import defaultdict

class Merkmale(a.Sammler):
    def __init__(self):
        self.flags=defaultdict(set)
        self.forms=set()
    def abschnitt(self,titel,arten,zeilen):
        w=normal(titel)
        if not w or not arten or arten & a.NAME or a.ALT.search('\n'.join(zeilen)):
            return
        flags=self.flags[w]
        text='\n'.join(zeilen)
        flags.update(arten-a.GEBEUGT-a.SONST)
        if titel.isupper() and len(titel)>=3:
            flags.add('Versalien')
        if re.search(r'(?im)^:[^\n]{0,100}(Kurzform|Abkürzung|Abkürzungswort|Initialwort|Akronym)\b',text):
            flags.add('Kurzform')
        if re.search(r'(?im)^:[^\n]{0,100}(Anglizismus|aus dem Englischen|englisch:|englisch für)',text):
            flags.add('Entlehnung')
        if 'Possessivpronomen' in arten or any(t.endswith('pronomen') for t in arten):
            for z in zeilen:
                match=a.PARAM.match(z)
                if match and a.FORM_PARAM.match(match[1]):
                    for part in re.split(r'[,/;]|<br\s*/?>',match[2]):
                        form=normal(a.saeubern(part))
                        if form:
                            self.forms.add((w,form))
    def write(self,target):
        with open(target,'w',encoding='utf8') as f:
            for w,tags in sorted(self.flags.items()):
                if tags:
                    print(w,','.join(sorted(tags)),sep='\t',file=f)
            for w,form in sorted(self.forms):
                print(w,'Form:'+form,sep='\t',file=f)

if __name__=='__main__':
    import importlib.util
    spec=importlib.util.spec_from_file_location('grammatik',sys.argv[1])
    tool=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=tool
    spec.loader.exec_module(tool)
    m=Merkmale()
    m.flexion=lambda *_:None
    tool.abzug_lesen(m,sys.stdin)
    m.write(sys.argv[2])
