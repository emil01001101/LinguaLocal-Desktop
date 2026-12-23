"""The benchmark, deleting models, and setup respecting deletions. Run: python tests/check_bench.py (simulated Ollama)"""
import os,sys,time,json,tempfile,threading
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'src'))
os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
import llwindow as L,llengine as E,llbench as B

Q4='qwen3:4b';Q8='qwen3:8b';Q14='qwen3:14b';G12='gemma4:12b'
E.ROOT.mkdir(parents=True,exist_ok=True)
local=set(E.tags());loaded=set();deleted=[];refuse=[False];stream=[]
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,b,code=200):self.send_response(code);self.end_headers();self.wfile.write(b)
    def body(self):return json.loads(self.rfile.read(int(self.headers['Content-Length'])))
    def do_GET(self):
        names=loaded if self.path.endswith('/ps') else local
        self.reply(json.dumps({'version':'t','models':[{'name':m,'size':5200000000} for m in sorted(names)]}).encode())
    def do_POST(self):
        data=self.body();name=data.get('model')
        if self.path=='/api/pull':return self.reply(''.join(json.dumps(x)+'\n' for x in stream).encode())
        assert 'messages' not in data
        if data.get('keep_alive')==0:loaded.discard(name)
        elif name==Q14:return self.reply(b'{"error":"model requires more system memory"}',500)
        else:
            assert not loaded-{name},'two models loaded'
            loaded.add(name)
        self.reply(b'{"done":true}')
    def do_DELETE(self):
        name=self.body()['model'];assert self.path=='/api/delete' and name not in loaded,'deleted while loaded'
        if refuse[0]:return self.reply(b'{"error":"file in use"}',500)
        deleted.append(name);local.discard(name);self.reply(b'')
server=ThreadingHTTPServer(('127.0.0.1',0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda h,p,**kw:conn('127.0.0.1',server.server_port,**kw)

# ---- the cases: balanced, and the same as in eval/
rows=[json.loads(x) for x in (root/'eval/cases.jsonl').read_text(encoding='utf8').splitlines() if x.strip()]
reference={}
for c in B.CASES:
    row=next(r for r in rows if r['source']==c['source'] and r['target']==c['target'])
    assert all(row[k]==v for k,v in c.items()),c['source']
    reference[c['source'],c['target']]=row['reference']
    warnings=[];E.verify(row['reference'],row['source'],row['target'],row['tone'],True,warnings)
    assert B.grade(c,row['reference'],warnings)[0]==1,(c['source'],warnings)      # a perfect model gets 100%
assert len(B.CASES)==40 and all(sum(c['target'].startswith(k) for c in B.CASES)==10 for k in B.LANGS)
case=next(c for c in B.CASES if c['source']=='Ne vedem vineri dimineață.')
assert B.grade(case,'No veurem el divendres matí.',[])[0]==0
assert B.grade(case,'Ens veiem divendres al matí.',['emoji added'])==(0.5,'emoji added')
assert B.grade(case,'Ens veiem divendres al matí.',['short text, language not certain'])[0]==1
print('PASS: benchmark cases and points')

# ---- meaning reversed: both seen on a real PC with Qwen3 4B
def problem(src,out,target):
    found=[]
    try:E.verify(out,src,target,'Natural',True,found)
    except ValueError as err:return str(err)
    return '; '.join(found)
assert 'negation' in problem('Ne vedem vineri dimineață.','No veurem el divendres matí.','Catalan (Catalonia)').lower()
assert 'weekday' in problem('Nu pot ajunge vineri.','I cannot reach Friday on time.','English (UK)')
assert 'negation added' in problem('Vin mâine la birou cu documentele.','I am not coming to the office with the documents tomorrow.','English (UK)')
assert 'negation' not in problem('Abia aștept să ne vedem mâine la birou.','I cannot wait to see you tomorrow at the office.','English (UK)')
assert 'negation' not in problem('Trimite-mi documentele până vineri.','Send me the documents no later than Friday.','English (UK)')
print('PASS: added negation and "reach Friday" are caught')

# ---- one run over every model
def correct(model,text,lang):return text,[],None
def compose(model,text,dest,tone,*a):
    good=reference[text,dest]
    if model==G12 and dest.startswith('Catalan'):raise ValueError('No verified result')
    if model==Q8:time.sleep(.003)
    return good,{'warnings':['emoji added'] if model==Q4 and dest.startswith('Spanish') else [],'eval_count':10,'eval_duration':10**9}
log=[]
with patch.object(E,'correct',correct),patch.object(E,'compose',compose):B.run(log.append)
r=B.load();text=''.join(log)
assert not loaded and set(r)=={Q4,Q8,Q14,G12}
assert r[Q8]['score']==100 and r[Q4]['score']==88 and r[Q4]['languages']=={'Spanish':50,'English':100,'Catalan':100,'Romanian':100}
assert r[G12]['score']==75 and r[G12]['languages']['Catalan']==0 and r[Q8]['speed']==10 and 'memory' in r[Q14]['error']
assert 'could not run' in text and 'Most correct: Qwen3 8B' in text
def result(score,seconds,**lang):return dict(score=score,seconds=seconds,languages=dict(dict.fromkeys(B.LANGS,score),**lang))
said='\n'.join(B.advice({Q4:result(90,5.0),Q8:result(80,9.0)}));assert 'Qwen3 8B can be deleted' in said and 'Qwen3 4B can' not in said
said='\n'.join(B.advice({Q4:result(80,5.0),Q8:result(90,9.0)}));assert 'can be deleted' not in said
said='\n'.join(B.advice({Q4:result(90,5.0,Catalan=60),Q8:result(80,9.0)}));assert 'can be deleted' not in said    # better at Catalan
assert '\n'.join(B.advice({Q4:result(80,5.0),Q8:result(80,5.0)})).count('can be deleted')==1      # never both
# Stop keeps what is finished, and unloads
B.RESULTS.unlink();calls=[]
def stopping(model,*a):
    calls.append(model)
    if model==Q8:raise InterruptedError()
    return compose(model,*a)
with patch.object(E,'correct',correct),patch.object(E,'compose',stopping):
    try:B.run(lambda t:None);raise AssertionError('not stopped')
    except InterruptedError:pass
assert set(B.load())=={Q4} and not loaded
for damaged in ('','[]','{"qwen3:4b":5}','{"qwen3:4b":{"score":"x"}}'):
    B.RESULTS.write_text(damaged,encoding='utf8');assert B.load()=={}
B.RESULTS.unlink()
print('PASS: scores, seconds, advice, Stop, damaged results')

# ---- the window
app=L.QApplication([]);w=L.Window();w.show()
def pump(cond,limit=20):
    end=time.time()+limit
    while not cond() and time.time()<end:app.processEvents();time.sleep(.01)
    assert cond(),w.status.text()
def run(kind):w.start(kind);pump(lambda:not w.busy);assert 'Error' not in w.status.text(),w.status.text()
def cell(tag,column):return w.table.item(E.tags().index(tag),L.COLUMNS.index(column)).text()
run('info');assert cell(Q8,'Disk')=='5.2 GB' and cell(Q8,'Correct')=='Not tested'
with patch.object(E,'correct',correct),patch.object(E,'compose',compose):run('score')
assert cell(Q8,'Correct')=='100%' and cell(Q4,'Spanish')=='50%' and cell(Q8,'Seconds / message').endswith(' s') and cell(Q14,'Correct')=='Cannot run'
w.tabs.setCurrentIndex(w.tabs.count()-1);app.processEvents()
if len(sys.argv)>1:w.resize(1100,800);app.processEvents();w.grab().save(sys.argv[1])
def pick(tag):w.table.selectRow(E.tags().index(tag));app.processEvents()
answer=[L.QMessageBox.No];asked=[]
L.QMessageBox.question=lambda *a:asked.append(a[2]) or answer[0]
pick(Q14);assert w.remove.isEnabled();w.delete_model();assert not deleted and '5.2 GB' in asked[0] and not w.busy
answer[0]=L.QMessageBox.Yes
refuse[0]=True;w.delete_model();pump(lambda:not w.busy);assert 'could not delete' in w.status.text() and E.removed()==set();refuse[0]=False
loaded.add(Q14);w.delete_model();pump(lambda:not w.busy)
assert deleted==[Q14] and 'was deleted' in w.status.text() and cell(Q14,'Disk')=='Not installed' and cell(Q14,'Correct')==''
pump(lambda:w.model.findData(Q14)<0);assert E.removed()=={Q14} and not w.remove.isEnabled()
# the default model can go too; the last one cannot
for tag in (Q4,G12):pick(tag);w.delete_model();pump(lambda:not w.busy)
assert local=={Q8} and deleted==[Q14,Q4,G12];pump(lambda:w.model.currentData()==Q8 and w.model.count()==1)
pick(Q8);assert not w.remove.isEnabled()
for bad in (Q8,Q4,'gemma3:4b'):
    try:E.delete(bad);raise AssertionError('deleted '+bad)
    except ValueError:pass
assert deleted==[Q14,Q4,G12]
print('PASS: table, delete with confirmation, last model kept')

# ---- setup does not bring deleted models back, unless nothing is left
disk=type('Disk',(),{'free':50*2**30})
def setup():
    with patch.object(E,'engine',lambda:'ollama'),patch.object(E.shutil,'disk_usage',return_value=disk),patch.object(E,'pull',side_effect=local.add) as pull:E.provision()
    return [c.args[0] for c in pull.call_args_list]
assert setup()==[] and local=={Q8}
local.add(Q14);assert setup()==[] and E.removed()=={Q4,G12}      # pulled by hand: no longer "deleted"
local.clear();assert setup()==E.tags() and E.removed()==set()
E.REMOVED.write_text('broken',encoding='utf8');assert E.removed()==set()
print('PASS: setup respects deleted models')

# ---- the download shows its progress
import io,contextlib
def layer(done,digest='a',total=9300000000):return dict(status='pulling '+digest,digest=digest,total=total,completed=done)
def download(live=False):
    out=io.StringIO();out.isatty=lambda:live
    with contextlib.redirect_stdout(out):
        try:E.pull(Q14);return out.getvalue(),''
        except RuntimeError as err:return out.getvalue(),str(err)
start=[dict(status='pulling manifest'),dict(status='pulling a',digest='a',total=9300000000)]
end=[layer(10,'b',1000),dict(status='verifying sha256 digest'),dict(status='writing manifest'),dict(status='success')]
stream[:]=start+[layer(4650000000),layer(9300000000)]+end
text,error=download();assert not error and '  0%  0.0 of 9.3 GB' in text and '100%  9.3 of 9.3 GB' in text and 'Checking' in text and '\r' not in text,text
text,error=download(True);assert not error and text.count('\r')>=2 and '100%' in text and text.endswith('\n'),text
seconds=iter(range(0,1000,20))
with patch.object(E.time,'monotonic',lambda:next(seconds)):text,error=download()
assert ' 50%  4.7 of 9.3 GB  232.5 MB/s, about 1 min left' in text,text
stream[:]=start+[dict(error='no space left on device')];assert 'no space' in download()[1]
stream[:]=start+[layer(5)];assert 'interrupted' in download()[1]
print('PASS: download progress, speed, errors')

# ---- the version, in one place for the user
import re
assert E.VERSION==re.search(r'version="([^"]+)"',(root/'src/pyproject.toml').read_text(encoding='utf8')).group(1)
assert E.VERSION in w.windowTitle() and 'v'+E.VERSION in w.about.text() and 'href="'+E.HOMEPAGE+'"' in w.about.text() and w.about.openExternalLinks()
run('info');assert 'LinguaLocal '+E.VERSION in w.log.toPlainText()
print('PASS: version and project link')
w.close();pump(lambda:w.exiting)
