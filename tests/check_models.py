"""The model registry: defaults, per-model requests, missing models, optional step routing.

Run: python tests/check_models.py (simulated Ollama)
"""
import os,sys,time,json,tempfile,threading
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
import llwindow as L,llengine as E

EURO='hf.co/mradermacher/EuroLLM-9B-Instruct-2512-GGUF:Q5_K_M';Q4='qwen3:4b';Q8='qwen3:8b'
# ---- the registry
assert E.tags()==[EURO,Q4,Q8] and E.DEFAULT==EURO and E.label(EURO)=='EuroLLM 9B'
for entry in E.REGISTRY:
    assert {'name','tag','num_ctx','think_mode','prompt_suffix','json_support'}<=set(entry),entry
    assert entry['num_ctx']==4096 and entry['json_support'] is True
assert E.spec(EURO)['think_mode'] is None and E.spec(EURO)['prompt_suffix']==''
assert all(E.spec(m)['think_mode'] is False and E.spec(m)['prompt_suffix']=='/no_think' for m in (Q4,Q8))
try:E.spec('other');raise AssertionError('unknown model accepted')
except ValueError:pass
print('PASS: registry, EuroLLM 9B first')

# ---- a simulated server
local={EURO,Q4,Q8};loaded=set();chats=[];loads=[];unloads=[];plain=[False]
answers={'corrected':'Nu pot ajunge vineri.','final_english':'I cannot come on Friday.','final_spanish':'No puedo ir el viernes.'}
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,b):self.send_response(200);self.end_headers();self.wfile.write(b)
    def do_GET(self):
        self.reply(json.dumps({'version':'t','models':[{'name':m} for m in (loaded.copy() if self.path.endswith('/ps') else local.copy())]}).encode())
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));name=data['model']
        if data.get('keep_alive')==0:unloads.append(name);loaded.discard(name);return self.reply(b'{}')
        assert name in local,'request for a model that is not installed: '+name
        assert not loaded-{name},'two models loaded'
        if name not in loaded:loads.append(name)
        loaded.add(name)
        if 'messages' not in data:loads.append(data);return self.reply(b'{"done":true}')
        chats.append(data)
        if data['options']['num_predict']==1:return self.reply(b'{"message":{"content":"x"},"done":true}\n')
        if plain[0]:out=answers['final_english']
        else:
            key=next(iter(data['format']['properties']));out=json.dumps({key:answers.get(key,answers['final_english'])})
        self.reply((json.dumps({'message':{'content':out}})+'\n{"done":true}\n').encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda h,p,**kw:conn('127.0.0.1',server.server_port,**kw)
def clear():chats.clear();loads.clear();unloads.clear();E.memory.clear();E.corrections.clear()
src='Nu pot ajunge vineri.'

# ---- requests: Qwen3 switches reach only Qwen3
for model,qwen in ((EURO,False),(Q4,True),(EURO,False),(Q8,True)):
    clear()
    E.correct(model,src,'Romanian');E.compose(model,src,'English (UK)','Natural');E.compose(model,src,'English (UK)','Natural','','reply','Hi');E.prime(model,'English (UK)','Natural')
    assert len(chats)==4 and all(c['model']==model for c in chats)
    for c in chats:
        text='\n'.join(m['content'] for m in c['messages'])
        assert ('think' in c)==qwen and ('/no_think' in text)==qwen,(model,c)
        if qwen:assert c['think'] is False and c['messages'][0]['content'].endswith(' /no_think')
        assert c['options']['num_ctx']==E.spec(model)['num_ctx']
    assert all('format' in c for c in chats[:3])
    # the primed prompt is the prefix of the real request, for every model
    assert chats[3]['messages'][0]['content']==chats[1]['messages'][0]['content']
assert loaded=={Q8}
print('PASS: /no_think and think=False only for Qwen3; one model at a time')

# one context size per model, for loads and requests alike
with patch.dict(E.spec(EURO),num_ctx=2048):
    clear();E.warm(EURO,True);E.compose(EURO,src,'English (UK)','Natural')
    assert loads[1]['options']['num_ctx']==2048==chats[0]['options']['num_ctx'] and loaded=={EURO}
# a model without reliable JSON output is asked for plain text
with patch.dict(E.spec(EURO),json_support=False):
    clear();plain[0]=True
    assert E.compose(EURO,src,'English (UK)','Natural')[0]==answers['final_english'] and 'format' not in chats[0]
    plain[0]=False
print('PASS: num_ctx and JSON support per model')

# ---- anything outside the registry is foreign
loaded.clear();loaded.update({'gemma3:4b'});clear()
assert E.foreign()=={'gemma3:4b'} and E.warm(EURO,True) is False
try:E.compose(EURO,src,'English (UK)','Natural');raise AssertionError('foreign model ignored')
except RuntimeError as err:assert 'gemma3:4b' in str(err)
assert loaded=={'gemma3:4b'} and not unloads
loaded.clear();loaded.add(EURO);assert E.foreign()==set()
loaded.clear()
print('PASS: models outside the registry are never unloaded')

# ---- missing models neither appear nor block
def pump(cond,limit=6):
    end=time.time()+limit
    while not cond() and time.time()<end:app.processEvents();time.sleep(.01)
    assert cond(),w.status.text()
def run(kind):w.start(kind);pump(lambda:not w.busy);assert 'Error' not in w.status.text(),w.status.text()
def items():return [w.model.itemText(i) for i in range(w.model.count())]
app=L.QApplication([]);w=L.Window();w.show()
assert w.model.currentText()=='EuroLLM 9B' and w.model.currentData()==EURO and w.route.text()=='Using EuroLLM 9B'
local.discard(EURO);local.discard(Q8);clear()
w.target.setCurrentText('English (UK)');w.src.setPlainText(src);run('write')
assert {c['model'] for c in chats}=={Q4} and w.out.toPlainText()==answers['final_english']
pump(lambda:items()==['Qwen3 4B']);assert w.route.text()=='Using Qwen3 4B'
run('info');assert 'EuroLLM 9B' in w.log.toPlainText() and 'ollama pull '+Q8 in w.log.toPlainText()
# installed later: it comes back, and the user's choice is kept
local.add(EURO);run('info');pump(lambda:items()==['EuroLLM 9B','Qwen3 4B']);assert w.model.currentText()=='Qwen3 4B'
# the running app learns this at start-up, without a request
loaded.clear();local.discard(Q4);w.enable_warmup();pump(lambda:items()==['EuroLLM 9B'] and loaded=={EURO});w.warm_enabled=False;w.warm_timer.stop()
# no model at all: a clear message
gone=local.copy();local.clear();w.src.setPlainText(src);w.start('write');pump(lambda:not w.busy)
assert 'Install.cmd' in w.status.text() and w.model.count();local.update(gone)
print('PASS: missing models are hidden and skipped')

# setup needs only the default model, and tests what is installed
disk=type('Disk',(),{'free':50*2**30})
for have,pulled in ((set(),[EURO]),({Q4},[EURO]),({EURO,Q8},[])):
    local.clear();local.update(have)
    with patch.object(E,'engine',lambda:'ollama'),patch.object(E.shutil,'disk_usage',return_value=disk),patch.object(E.subprocess,'run',side_effect=lambda a,**k:local.add(a[2])) as pull:
        E.provision();assert [c.args[0][2] for c in pull.call_args_list]==pulled
local.clear();local.update({EURO,Q8});tested=[]
E.ROUTES.write_text(json.dumps({'steps':{'correction':Q8}}),encoding='utf8')
def compose(name,text,dest,tone,*a):
    tested.append(name)
    return {'Spanish':'viernes david hoy mañana no document confirm gracias podría '+tone,'English':'friday cannot','Catalan':'divendres matí'}[dest.split(' (')[0]],{'warnings':[]}
with patch.object(E,'compose',compose):E.validate(lambda t:None)
assert set(tested)=={EURO,Q8} and E.available()=={k:[EURO,Q8] for k in ('Spanish','English','Catalan')}
print('PASS: setup downloads the default model and tests the installed ones')

# ---- optional model per step: off unless the routing file asks for it
assert json.loads(E.ROUTES.read_text(encoding='utf8'))['steps']=={'correction':Q8},'the language test dropped the step settings'
assert E.step_model('correction',EURO)==Q8 and E.step_model('translation',EURO)==EURO and E.choose(EURO,'English (UK)')==EURO
routes={k:[EURO,Q8] for k in ('Spanish','English')};routes['Catalan']=[EURO]
E.ROUTES.write_text(json.dumps(dict(routes,steps={'translation':Q8})),encoding='utf8')
assert E.choose(EURO,'English (UK)')==Q8 and E.choose(EURO,'Catalan (Catalonia)')==EURO     # never a model that failed
for bad in ({},[],None,{'correction':'other'},{'correction':Q4},{'correction':5},{'correction':[Q8]}):
    E.ROUTES.write_text(json.dumps(dict(routes,steps=bad)),encoding='utf8');assert E.step_model('correction',EURO)==EURO,bad
E.ROUTES.write_text(json.dumps(dict(routes,steps={'correction':Q8})),encoding='utf8')
clear();w.model.setCurrentIndex(w.model.findData(EURO));w.target.setCurrentText('English (UK)');w.src.setPlainText('Nu pot ajunge vineri');run('write')
assert [c['model'] for c in chats]==[Q8,EURO]
E.ROUTES.write_text(json.dumps(routes),encoding='utf8')
clear();w.src.setPlainText('Nu pot ajunge vineri');run('write');assert [c['model'] for c in chats]==[EURO,EURO]
print('PASS: optional model per step')
w.close();pump(lambda:w.exiting);assert not loaded
server.shutdown();server.server_close()
