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

Q4='qwen3:4b';Q8='qwen3:8b';Q14='qwen3:14b';G12='gemma4:12b'
# ---- the registry
assert E.tags()==[Q4,Q8,Q14,G12] and E.DEFAULT==Q4 and E.label(Q4)=='Qwen3 4B'
for entry in E.REGISTRY:
    assert {'name','tag','num_ctx','think_mode','prompt_suffix','json_support'}<=set(entry),entry
    assert entry['num_ctx']==4096
assert all(m['think_mode'] is False and m['json_support'] is True for m in E.REGISTRY)
assert E.spec(G12)['prompt_suffix']=='' and all(E.spec(m)['prompt_suffix']=='/no_think' for m in (Q4,Q8,Q14))
try:E.spec('other');raise AssertionError('unknown model accepted')
except ValueError:pass
print('PASS: registry, Qwen3 4B first')

# ---- a simulated server
local={Q4,Q8,Q14,G12};loaded=set();chats=[];loads=[];unloads=[];plain=[False];failing=['']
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
        if failing[0]:
            error=failing[0];failing[0]='';self.send_response(500);self.end_headers()
            return self.wfile.write(json.dumps({'error':error}).encode())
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

# ---- requests: /no_think reaches only Qwen3, think=False every model that can think
for model,qwen in ((G12,False),(Q4,True),(G12,False),(Q8,True),(Q14,True)):
    clear()
    E.correct(model,src,'Romanian');E.compose(model,src,'English (UK)','Natural');E.compose(model,src,'English (UK)','Natural','','reply','Hi');E.prime(model,'English (UK)','Natural')
    assert len(chats)==4 and all(c['model']==model for c in chats)
    for c in chats:
        text='\n'.join(m['content'] for m in c['messages'])
        assert c['think'] is False and ('/no_think' in text)==qwen,(model,c)
        if qwen:assert c['messages'][0]['content'].endswith(' /no_think')
        assert c['options']['num_ctx']==E.spec(model)['num_ctx']
    assert all('format' in c for c in chats[:3])
    # the primed prompt is the prefix of the real request, for every model
    assert chats[3]['messages'][0]['content']==chats[1]['messages'][0]['content']
assert loaded=={Q14}
# a model without a thinking mode gets no "think" field
with patch.dict(E.spec(G12),think_mode=None):assert 'think' not in E.chat_body(G12,'s','u')
print('PASS: /no_think only for Qwen3; one model at a time')

# one context size per model, for loads and requests alike
with patch.dict(E.spec(G12),num_ctx=2048):
    clear();E.warm(G12,True);E.compose(G12,src,'English (UK)','Natural')
    assert loads[1]['options']['num_ctx']==2048==chats[0]['options']['num_ctx'] and loaded=={G12}
# a model without reliable JSON output is asked for plain text
with patch.dict(E.spec(G12),json_support=False):
    clear();plain[0]=True
    assert E.compose(G12,src,'English (UK)','Natural')[0]==answers['final_english'] and 'format' not in chats[0]
    plain[0]=False
print('PASS: num_ctx and JSON support per model')

# ---- anything outside the registry is foreign
loaded.clear();loaded.update({'gemma3:4b'});clear()
assert E.foreign()=={'gemma3:4b'} and E.warm(Q4,True) is False
try:E.compose(Q4,src,'English (UK)','Natural');raise AssertionError('foreign model ignored')
except RuntimeError as err:assert 'gemma3:4b' in str(err)
assert loaded=={'gemma3:4b'} and not unloads
loaded.clear();loaded.add(Q4);assert E.foreign()==set()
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
assert w.model.currentText()=='Qwen3 4B' and w.model.currentData()==Q4 and w.route.text()=='Using Qwen3 4B'
local.discard(Q4);local.discard(Q14);local.discard(G12);clear()
w.target.setCurrentText('English (UK)');w.src.setPlainText(src);run('write')
assert {c['model'] for c in chats}=={Q8} and w.out.toPlainText()==answers['final_english']
pump(lambda:items()==['Qwen3 8B']);assert w.route.text()=='Using Qwen3 8B'
run('info');assert 'Qwen3 4B' in w.log.toPlainText() and 'ollama pull '+Q14 in w.log.toPlainText()
# installed later: it comes back, and the user's choice is kept
local.add(Q4);run('info');pump(lambda:'Qwen3 4B' in items() and 'Qwen3 8B' in items());assert w.model.currentText()=='Qwen3 8B'
# the running app learns this at start-up, without a request
loaded.clear();local.discard(Q8);w.enable_warmup();pump(lambda:items()==['Qwen3 4B'] and loaded=={Q4});w.warm_enabled=False;w.warm_timer.stop()
# no model at all: a clear message
gone=local.copy();local.clear();w.src.setPlainText(src);w.start('write');pump(lambda:not w.busy)
assert 'Install.cmd' in w.status.text() and w.model.count();local.update(gone)
print('PASS: missing models are hidden and skipped')

# setup downloads every missing model, and tests what is installed
disk=type('Disk',(),{'free':50*2**30})
for have,pulled in ((set(),[Q4,Q8,Q14,G12]),({Q8},[Q4,Q14,G12]),(set(E.tags()),[])):
    local.clear();local.update(have)
    with patch.object(E,'engine',lambda:'ollama'),patch.object(E.shutil,'disk_usage',return_value=disk),patch.object(E.subprocess,'run',side_effect=lambda a,**k:local.add(a[2])) as pull:
        E.provision();assert [c.args[0][2] for c in pull.call_args_list]==pulled
local.clear();local.update({Q4,Q8});tested=[]
E.ROUTES.write_text(json.dumps({'steps':{'correction':Q8}}),encoding='utf8')
def compose(name,text,dest,tone,*a):
    tested.append(name)
    return {'Spanish':'viernes david hoy mañana no document confirm gracias podría '+tone,'English':'friday cannot','Catalan':'divendres matí'}[dest.split(' (')[0]],{'warnings':[]}
with patch.object(E,'compose',compose):E.validate(lambda t:None)
assert set(tested)=={Q4,Q8} and E.available()=={k:[Q4,Q8] for k in ('Spanish','English','Catalan')}
print('PASS: setup downloads all models and tests the installed ones')

# ---- optional model per step: off unless the routing file asks for it
assert json.loads(E.ROUTES.read_text(encoding='utf8'))['steps']=={'correction':Q8},'the language test dropped the step settings'
assert E.step_model('correction',Q4)==Q8 and E.step_model('translation',Q4)==Q4 and E.choose(Q4,'English (UK)')==Q4
routes={k:[Q4,Q8] for k in ('Spanish','English')};routes['Catalan']=[Q4]
E.ROUTES.write_text(json.dumps(dict(routes,steps={'translation':Q8})),encoding='utf8')
assert E.choose(Q4,'English (UK)')==Q8 and E.choose(Q4,'Catalan (Catalonia)')==Q4     # never a model that failed
for bad in ({},[],None,{'correction':'other'},{'correction':Q14},{'correction':5},{'correction':[Q8]}):
    E.ROUTES.write_text(json.dumps(dict(routes,steps=bad)),encoding='utf8');assert E.step_model('correction',Q4)==Q4,bad
E.ROUTES.write_text(json.dumps(dict(routes,steps={'correction':Q8})),encoding='utf8')
clear();w.model.setCurrentIndex(w.model.findData(Q4));w.target.setCurrentText('English (UK)');w.src.setPlainText('Nu pot ajunge vineri');run('write')
assert [c['model'] for c in chats]==[Q8,Q4]
E.ROUTES.write_text(json.dumps(routes),encoding='utf8')
clear();w.src.setPlainText('Nu pot ajunge vineri');run('write');assert [c['model'] for c in chats]==[Q4,Q4]
print('PASS: optional model per step')

# ---- PCs with little memory: a model that cannot run fails alone, the others are still tested
E.ROUTES.unlink();local.clear();local.update({Q8,Q14});loaded.clear()
real=E.raw;broken=['model requires more system memory (7.9 GiB) than is available (4.1 GiB)'];tried=[]
good={'final_spanish':['Hola, David. Hoy no puedo. A lo mejor mañana me apetece.','¿Podría confirmar si los documentos pueden llegar antes del viernes? Gracias.',
    'Envíame los documentos antes del viernes, por favor.','¿Podría enviarme los documentos antes del viernes, por favor?'],
    'final_english':['I cannot come on Friday.'],'final_catalan':['Ens veiem divendres al matí.']}
def raw(path,body=None,chunk=None,timeout=420):
    if path!='chat':return real(path,body,chunk,timeout)
    tried.append(body['model'])
    if body['model']==Q8:
        if isinstance(broken[0],Exception):raise broken[0]
        failing[0]=broken[0];return real(path,body,chunk,timeout)
    key=next(iter(body['format']['properties']));n=sum(m==Q14 for m in tried)-1
    return json.dumps({key:good[key][n if key=='final_spanish' else 0]}),{}
with patch.object(E,'raw',raw):
    E.validate(lambda t:None)
    assert tried.count(Q8)==1 and E.available()=={k:[Q14] for k in ('Spanish','English','Catalan')},(tried,E.available())
    assert 'more system memory' in (E.ROOT/'translation-checks-5.0.txt').read_text(encoding='utf8') and not loaded
    broken[0]=TimeoutError('timed out');tried.clear();E.validate(lambda t:None);assert E.available()['Spanish']==[Q14]
    # a lost server or Stop still ends the tests, and leaves the previous routing alone
    for stop in (ConnectionRefusedError('gone'),InterruptedError()):
        broken[0]=stop;tried.clear()
        try:E.validate(lambda t:None);raise AssertionError('kept testing')
        except type(stop):assert Q14 not in tried and E.available()['Spanish']==[Q14]
    loaded.add('gemma3:4b')
    try:E.validate(lambda t:None);raise AssertionError('foreign model ignored')
    except RuntimeError as err:assert 'gemma3:4b' in str(err)
    loaded.clear()
    # nothing works: the report says what else can be installed
    local.discard(Q14);broken[0]='model requires more system memory';log=[]
    try:E.validate(log.append);raise AssertionError('no model passed')
    except ValueError:assert 'ollama pull '+Q4 in ''.join(log)
try:E.choose(Q8,'English (UK)');raise AssertionError('blocked language allowed')
except ValueError as err:assert 'ollama pull '+Q4 in str(err) and 'Test languages' in str(err)
local.update({Q4,Q8,Q14,G12});E.installed()
try:E.choose(Q8,'English (UK)');raise AssertionError('blocked language allowed')
except ValueError as err:assert 'ollama pull' not in str(err)      # everything is installed already
E.ROUTES.unlink()
# setup continues without default only if another model is there
def refused(a,**k):raise E.subprocess.CalledProcessError(1,a)
small=type('Disk',(),{'free':2**30})
for free,pull in ((disk,refused),(disk,lambda a,**k:None),(small,refused)):
    for have in ({Q8},set()):
        local.clear();local.update(have)
        with patch.object(E,'engine',lambda:'ollama'),patch.object(E.shutil,'disk_usage',return_value=free),patch.object(E.subprocess,'run',pull):
            try:E.provision();assert have,'setup continued without any model'
            except (RuntimeError,E.subprocess.CalledProcessError):assert not have
local.update({Q4,Q8,Q14,G12});E.installed();w.show_models()
print('PASS: a model that cannot be downloaded or loaded does not stop setup')

# ---- only registry models can be requested
for call in (dict(prompt='x'),dict(keep_alive=0),dict(messages=[])):
    clear()
    try:E.api('generate',dict(model='unknown-model',**call));raise AssertionError('unknown model accepted')
    except ValueError:assert not loads and not unloads
print('PASS: models outside the registry are refused')

# ---- the chosen model is remembered
w.model.setCurrentIndex(w.model.findData(Q8));w.cfg['notes']='';w.apply()
assert json.loads(w.settings.read_text(encoding='utf8'))['model']==Q8,'Preferences dropped the model'
w.close();pump(lambda:w.exiting);assert not loaded
E.closing.clear();w=L.Window();assert w.model.currentData()==Q8 and w.route.text()=='Using Qwen3 8B'
# missing for a while: another model is shown, but the choice is not forgotten
local.discard(Q8);run('info');pump(lambda:w.model.currentData()==Q4)
local.add(Q8);run('info');pump(lambda:w.model.currentData()==Q8)
with patch.object(L,'QApplication',lambda a:app):L.smoke()          # setup's window test, with a saved choice
w.close();pump(lambda:w.exiting)
for bad in ('other',5,[Q4],None):
    E.closing.clear();w.settings.write_text(json.dumps({'model':bad}),encoding='utf8')
    w=L.Window(managed=False);assert w.model.currentData()==Q4,bad
    w.close()
print('PASS: the chosen model is kept across restarts')
server.shutdown();server.server_close()
