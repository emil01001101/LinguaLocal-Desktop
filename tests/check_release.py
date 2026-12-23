"""Checks for problems found on real hardware with 5.0 fixes. Run: python tests/check_release.py"""
import os,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
import llengine as E,llwindow as L

def rejected(src,out,target,tone='Natural'):
    try:E.verify(out,src,target,tone);return False
    except ValueError:return True
src='Trimite-mi documentele pana vineri, te rog.'
# Seen with qwen3:8b: a deadline became "until Friday".
assert rejected(src,'¡Envíamelo hasta el viernes, por favor!','Spanish (Spain)')
assert rejected(src,'Send me the documents until Friday, please.','English (UK)')
assert rejected(src,'Envia\'m els documents fins divendres, si us plau.','Catalan (Catalonia)')
for good,target in [('¿Me envías los documentos antes del viernes, por favor?','Spanish (Spain)'),
                    ('¿Me envías los documentos para el viernes, por favor?','Spanish (Spain)'),
                    ('Please send me the documents by Friday.','English (UK)')]:
    assert not rejected(src,good,target),good
# "until" is right when nothing has to be delivered.
assert not rejected('Stau la Madrid până vineri.','Me quedo en Madrid hasta el viernes.','Spanish (Spain)')
assert not rejected('Lucrez de acasă până vineri.','I am working from home until Friday.','English (UK)')
print('PASS: deadline versus until')

# The fixed prompt must not depend on the message, or the prompt cache cannot be reused.
a=E.instructions('Spanish (Spain)','Formal','Keep product names.')
assert a==E.instructions('Spanish (Spain)','Formal','Keep product names.') and 'hasta' in a and 'pronoun' in a
assert a!=E.instructions('Spanish (Spain)','Natural','Keep product names.')
assert 'viernes' in E.hints(src,'Spanish (Spain)') and E.hints('Hola','English (UK)')==''
print('PASS: fixed prompt, message hints separate')

# A local variable named "job" used to hide the progress callback.
seen=[]
def fake(path,body,chunk=None,**k):
    chunk('{"final_english": "Please send me the documents by Friday."}');return '{"final_english": "Please send me the documents by Friday."}',{}
E.api=fake;E.bind(None,seen.append)
E.compose('qwen3:4b',src,'English (UK)','Natural');assert seen,'progress not reported'
print('PASS: progress callback')

app=L.QApplication([]);w=L.Window(managed=False)
assert w.tabs.tabText(1)=='Incoming && reply'   # shows as "Incoming & reply"
assert 'RC' not in w.windowTitle() and '5.1.1' in w.windowTitle()
w.close()
print('PASS: window title and tab label')
