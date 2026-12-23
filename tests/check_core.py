import os,sys,time,tempfile,json,threading
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory()
os.environ['LOCALAPPDATA']=tmp.name
import llwindow as L,llengine as E
def prompt(call):return '\n'.join(m['content'] for m in call['messages'])
calls=[];loaded=set();responses=[]
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        self.send_response(200);self.end_headers();self.wfile.write(json.dumps({'version':'test','models':[{'name':m} for m in (loaded.copy() if self.path.endswith('/ps') else E.tags())]}).encode())
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        calls.append(data);self.send_response(200);self.end_headers()
        name=data['model']
        if data.get('keep_alive')==0 and not data.get('prompt'):loaded.discard(name)
        else:
            assert not loaded-{name},'overlap'
            loaded.add(name)
        if 'generate' in self.path:self.wfile.write(b'{"done":true,"response":"OK"}');return
        key=next(iter(data['format']['properties']))
        value=responses.pop(0) if responses else 'Hola, David. Hoy no puedo. A lo mejor mañana me apetece.'
        if value=='cut':
            self.wfile.write(b'{"done":true,"done_reason":"length"}\n');return
        out=json.dumps({key:value})
        for part in (out[:3],out[3:]):self.wfile.write((json.dumps({'message':{'content':part}})+'\n').encode())
        self.wfile.write(b'{"done":true,"eval_count":2,"eval_duration":1000000000}\n')
server=ThreadingHTTPServer(('127.0.0.1',0),Server)
threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda host,port,**kw:conn('127.0.0.1',server.server_port,**kw)
app=L.QApplication([]);w=L.Window();w.flags['correct'].setChecked(False);w.cfg['correct']=False;w.show();app.processEvents()
def run(action):
    E.memory.clear()
    w.start(action)
    limit=time.time()+5
    while w.busy and time.time()<limit:app.processEvents();time.sleep(.01)
    assert not w.busy and 'Error' not in w.status.text(),w.status.text()
src='Buna David, azi nu pot, poate maine am chef.'
natural='Hola, David. Hoy no puedo. A lo mejor mañana me apetece.'
formal='¿Podría enviarme los documentos antes del viernes, por favor?'
w.src.setPlainText(src);w.cfg.update(history=True,auto=True)
responses.extend([src,natural]);run('write')
assert len(calls)==2 and w.out.toPlainText()==natural and app.clipboard().text()==natural
assert calls[0]['model']==E.DEFAULT and calls[0]['think'] is False and 'Spanish (Spain)' in prompt(calls[0])
assert calls[1]['options']['num_predict']>calls[0]['options']['num_predict']
def reject():
    E.memory.clear()
    count=w.db.execute('select count(*) from notes').fetchone()[0]
    app.clipboard().setText('sentinel');w.start('write')
    end=time.time()+6
    while w.busy and time.time()<end:app.processEvents();time.sleep(.01)
    assert 'Error' in w.status.text() and not w.out.toPlainText() and app.clipboard().text()=='sentinel'
    assert count==w.db.execute('select count(*) from notes').fetchone()[0]
for invalid in [src,'Bună, David! Azi nu pot, poate mâine am chef.', 'Bon dia, avui no puc venir.', 'I cannot come today.', 'cut','<think>test']:
    responses.extend([invalid,invalid]);reject()
for poor in ['¡Hola David, hoy no puedo, quizás mañana tengo ganas.', 'Bueno David, hoy no puedo, puede ser mañana tengo ganas.']:
    responses.extend([poor,natural]);run('write');assert w.out.toPlainText()==natural
w.src.setPlainText('Trimite-mi documentele până vineri, te rog.');w.model.setCurrentIndex(1);w.tone.setCurrentText('Formal');responses.extend(['Envíame el informe, por favor.']*2);reject();responses.extend(['cut',formal]);run('write')
assert w.out.toPlainText()==formal and 'usted' in prompt(calls[-1])
w.src.setPlainText(src)
for target,example in zip(L.LANG,['Hola, David. Hoy no puedo.','I cannot come today.','I cannot come today.','Avui no puc, potser demà.','Astăzi nu pot veni.','Salut, David, astăzi nu pot.']):
    w.target.setCurrentText(target);responses.append(example);run('write');assert w.out.toPlainText()==example
for tone in L.TONES:
    w.tone.setCurrentText(tone);w.target.setCurrentIndex(0);run('write');assert E.STYLES[tone] in prompt(calls[-1])
w.tabs.setCurrentIndex(1);w.received.setPlainText('Bon dia');responses.append('Bună ziua');run('translate')
assert w.ro.toPlainText()=='Bună ziua'
n=len(calls);w.idea.setPlainText('Multumesc');responses.append('Moltes gràcies per la informació.');run('reply')
assert len(calls)==n+1 and 'Multumesc' in calls[-1]['messages'][1]['content'] and 'Bon dia' in calls[-1]['messages'][1]['content']
responses.append('Mulțumesc pentru informații.');run('check')
assert w.back.toPlainText()=='Mulțumesc pentru informații.'
w.save(w.answer);assert len(w.rows)==1
w.flags['dark'].setChecked(True);w.apply()
run('info');responses.extend([E.TEST,formal,'cut',formal,formal,formal]);run('bench');assert w.log.toPlainText().count('Spanish verified')==len(E.tags()) and w.log.toPlainText().count('Load ')==len(E.tags())
good=[natural,'¿Podría confirmar si los documentos pueden llegar antes del viernes? Gracias.','Envíame los documentos antes del viernes, por favor.',formal,'I cannot come on Friday.','Ens veiem divendres al matí.']
# Captured regressions: simulated responses, native language detector, actual GUI
w.model.setCurrentIndex(0);w.tabs.setCurrentIndex(0);w.tone.setCurrentText('Natural')
w.src.setPlainText('Ne vedem vineri dimineață.');w.target.setCurrentText('Catalan (Catalonia)')
for wrong in ('No ens vèiem dimarts matin. (No veurem dimarts matin.)','Ens veiem dimecres al matí.','No ens veiem divendres al matí.','Ens veiem divendres a la tarda.'):
    responses.extend([wrong,wrong]);reject()
    responses.extend([wrong,good[-1]]);run('write');assert w.out.toPlainText()==good[-1]
    assert 'divendres' in prompt(calls[-1]) and 'Correct this error' in prompt(calls[-1])
w.src.setPlainText('Nu pot ajunge vineri.');w.target.setCurrentText('English (UK)')
responses.extend(["I won't be able to get there by Friday.",good[-2]]);run('write')
assert w.out.toPlainText()==good[-2] and 'on instead of by' in prompt(calls[-1])
w.src.setPlainText('Trimite-mi documentele pana vineri, te rog.');w.target.setCurrentText('Spanish (Spain)');w.tone.setCurrentText('Formal')
responses.extend(['Envíame los documentos para el viernes, por favor.',formal]);run('write')
assert w.out.toPlainText()==formal and 'Informal address' in prompt(calls[-1])
responses.extend(['¿Podría enviarme los documentos para viernes?',formal]);run('write')
assert 'Use para el' in prompt(calls[-1])
for name,week in E.DAYS.items():
    for i,day in enumerate(week):
        for target,foreign in E.DAYS.items():
            E.check_calendar(day,foreign[i],target)
            try:E.check_calendar(day,foreign[(i+1)%7],target);raise AssertionError('Changed weekday accepted')
            except ValueError:pass
E.check_calendar('Am lucrat trei luni.','I worked for three months.','English')
print('PASS: 112 weekday pairs, 112 incorrect pairs, reported regression cases')

# Models are tested in registry order.
responses.extend(good*4);E.validate()
assert not loaded
bad=good.copy();bad[2]=formal;responses.extend(good+bad*3)
E.validate()
assert E.available()['Spanish']==[E.DEFAULT]
assert not responses and not loaded
wrong_day='Ens veiem dimecres al matí.'
partial=good[:-1]+[wrong_day,wrong_day]
responses.extend(partial+good+partial*2)
run('quality')
assert E.available()['Catalan']==['qwen3:8b']
assert E.choose(E.DEFAULT,'English (UK)')==E.DEFAULT
assert E.choose(E.DEFAULT,'Spanish (Spain)')==E.DEFAULT and E.choose('qwen3:4b','Spanish (Spain)')=='qwen3:4b'
w.target.setCurrentText('Catalan (Catalonia)');w.tone.setCurrentText('Natural')
assert w.route.text()=='Using Qwen3 8B'
w.src.setPlainText('Ne vedem vineri dimineață.')
responses.append(good[-1]);run('write')
assert calls[-1]['model']=='qwen3:8b' and w.out.toPlainText()==good[-1]
w.reset();w.received.setPlainText('Bon dia');w.idea.setPlainText('Mulțumesc')
responses.extend(['Bună ziua','Moltes gràcies per la informació.']);run('reply')
assert calls[-1]['model']=='qwen3:8b' and w.answer.toPlainText()=='Moltes gràcies per la informació.'
responses.extend(partial*4);E.validate()
assert E.available()['Catalan']==[]
n=len(calls);reject();assert len(calls)==n
w.target.setCurrentText('Spanish (Spain)');w.src.setPlainText(src);run('write')
assert calls[-1]['model']==E.DEFAULT
responses.extend(good*4);run('quality')
assert E.choose(E.DEFAULT,'Catalan')==E.DEFAULT and not loaded
print('PASS: default model fails Catalan, 8B routing, incoming reply, all fail, Spanish stays on the default, recovery')
loaded.add('qwen3:8b')
with patch.object(E,'release',lambda name:None):
    try:E.api('generate',dict(model='qwen3:4b',prompt='test'));raise AssertionError('Switch should be blocked')
    except RuntimeError:pass
loaded.clear()
for existing in [set(),{'qwen3:8b'},{E.DEFAULT},set(E.tags())]:
    have=existing.copy()
    with patch.object(E,'installed',lambda:have),patch.object(E,'engine',lambda:'ollama'),patch.object(E.shutil,'disk_usage',return_value=type('Disk',(),{'free':50*2**30})),patch.object(E.subprocess,'run',side_effect=lambda args,**kw:have.add(args[2])) as pull:
        E.provision();assert have==existing|{E.DEFAULT} and pull.call_count==(E.DEFAULT not in existing)
def wait_for(predicate):
    until=time.monotonic()+6
    while not predicate() and time.monotonic()<until:
        app.processEvents();time.sleep(.01)
    assert predicate()
loaded.update(E.tags())
w.showMinimized();app.processEvents()
assert not E.closing.is_set()
w.showNormal();w.close();wait_for(lambda:w.exiting)
assert not loaded and not w.isVisible()
print('PASS: minimize keeps session, close unloads every registry model on shared server')
from unittest.mock import Mock
E.closing.clear()
p=Mock();p.poll.return_value=None
p.terminate.side_effect=lambda:setattr(p.poll,'return_value',0)
E.owned=p
loaded.add('qwen3:4b')
E.shutdown()
p.terminate.assert_called_once();p.wait.assert_called_once()
assert E.owned is None and not loaded
print('PASS: server started by app stopped')
E.closing.clear()
loaded.add('other')
E.shutdown()
assert loaded=={'other'}
loaded.clear()
E.closing.clear()
w=L.Window();w.flags['correct'].setChecked(False);w.cfg['correct']=False;w.show();w.src.setPlainText(src)
slow=threading.Event()
original=E.raw
def delayed(path,*a,**kw):
    if path=='chat':
        loaded.add('qwen3:4b');slow.set()
        assert E.closing.wait(5)
        raise InterruptedError()
    return original(path,*a,**kw)
with patch.object(E,'raw',delayed):
    w.start('write');wait_for(slow.is_set)
    w.close();wait_for(lambda:w.exiting)
assert not loaded
server.shutdown();server.server_close()
print('PASS: close during inference and unrelated model isolation')
