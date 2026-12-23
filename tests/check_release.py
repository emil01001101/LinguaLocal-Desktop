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
assert 'RC' not in w.windowTitle() and '5.3' in w.windowTitle()
w.close()
print('PASS: window title and tab label')

# Reported on a new PC: setup stopped because another program's model was loaded in Ollama.
loaded={'gemma3:4b','qwen3:4b'};unloaded=[]
real_active,real_raw=E.active,E.raw
E.active=lambda:set(loaded)
def raw(path,body=None,*a,**k):unloaded.append(body['model']);loaded.discard(body['model']);return {}
E.raw=raw
try:E.free_memory(lambda q:'n');raise AssertionError('unloaded without consent')
except RuntimeError as err:assert 'gemma3:4b' in str(err)
assert loaded=={'gemma3:4b','qwen3:4b'} and not unloaded
E.free_memory(lambda q:'y');assert unloaded==['gemma3:4b'] and loaded=={'qwen3:4b'}
E.free_memory(lambda q:1/0)                     # nothing foreign: no question asked
E.active,E.raw=real_active,real_raw
print('PASS: setup asks before unloading another program\'s model')

# The release ZIP must hold every file its documentation and tests use. (tools/ itself is not in it.)
repo=Path(__file__).resolve().parent.parent
if (repo/'tools').is_dir():
    sys.path.insert(0,str(repo/'tools'));import build_release
    private=repo/'eval'/'results'/'check-release.tmp';made=not private.parent.exists()
    private.parent.mkdir(exist_ok=True);private.write_text('message text')
    try:names={p.relative_to(repo).as_posix() for p in build_release.contents()}
    finally:
        private.unlink()
        if made:private.parent.rmdir()
    assert {'Install.cmd','eval/README.md','eval/cases.jsonl','eval/run_eval.py','docs/DEVELOPMENT.md','src/llengine.py','tests/run_all.py'}<=names
    assert not any('results' in n or '__pycache__' in n for n in names)
    print('PASS: release ZIP contents')
