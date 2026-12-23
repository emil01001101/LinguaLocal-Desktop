"""Performance tests for 4.7 (simulated Ollama): python check_47.py [package_dir]

Counts model loads and generations. It does not measure real inference speed.
"""
import os,sys,time,json,tempfile,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
package=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).resolve().parent.parent/'src')
sys.path.insert(0,str(package));os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
import llwindow as L,llengine as E
loaded=set();loads=[];chats=[];primes=[];hang_load=threading.Event();aborted=threading.Event()
answers={'Romanian':'Bună ziua, mâine nu pot veni, îmi pare rău.','Catalan':'Demà no puc venir, ho sento molt.','English':'I cannot come tomorrow, sorry.'}
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,body):self.send_response(200);self.end_headers();self.wfile.write(body)
    def do_GET(self):
        self.reply(json.dumps({'version':'t','models':[{'name':m} for m in (loaded.copy() if self.path.endswith('/ps') else E.MODELS.values())]}).encode())
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));name=data['model']
        if data.get('keep_alive')==0 and not data.get('messages'):loaded.discard(name);return self.reply(b'{}')
        if name not in loaded:
            if hang_load.is_set() and 'messages' not in data:       # a very slow load
                self.connection.settimeout(8)
                try:
                    if self.connection.recv(1)==b'':aborted.set()
                except OSError:pass
                return
            loads.append((name,data['options']['num_ctx']));loaded.add(name)
        if 'messages' not in data:return self.reply(b'{"done":true}')
        if 'format' not in data:                          # prompt priming, one token
            primes.append(data);return self.reply(b'{"message":{"content":"{"},"done":true,"done_reason":"length"}\n')
        chats.append(data)
        key=next(iter(data['format']['properties']))
        text=answers.get(key.replace('final_','').title(),answers['English'])
        self.reply((json.dumps({'message':{'content':json.dumps({key:text})}})+'\n{"done":true}\n').encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda h,p,**kw:conn('127.0.0.1',server.server_port,**kw)
E.ROOT.mkdir(parents=True,exist_ok=True)
E.ROUTES.write_text(json.dumps({'Catalan':['qwen3:8b'],'English':list(E.MODELS.values()),'Spanish':list(E.MODELS.values())}))
app=L.QApplication([]);w=L.Window();w.flags['correct'].setChecked(False);w.cfg['correct']=False;w.show()
def pump(seconds):
    end=time.time()+seconds
    while time.time()<end:app.processEvents();time.sleep(.01)
def wait(cond,limit=6):
    end=time.time()+limit
    while not cond() and time.time()<end:app.processEvents();time.sleep(.01)
    assert cond(),w.status.text()
def run(kind):
    w.start(kind);wait(lambda:not w.busy);assert 'Error' not in w.status.text(),w.status.text()
def reset():loaded.clear();loads.clear();chats.clear();primes.clear()

# 1. one Catalan conversation with 4B selected, while Catalan is routed to 8B
w.tabs.setCurrentIndex(1);w.received.setPlainText('Bon dia, pots venir demà a la tarda?')
run('translate');w.idea.setPlainText('Mâine nu pot veni, îmi pare rău.');run('reply');run('check')
print(f'conversation: {len(loads)} model loads, {len(chats)} generations')
conversation=len(loads)
# 2. the same translation asked three times
reset();w.tabs.setCurrentIndex(0);w.target.setCurrentText('English (UK)');w.src.setPlainText('Mâine nu pot veni, îmi pare rău.')
for _ in range(3):run('write')
print(f'same request x3: {len(chats)} generations')
repeated=len(chats)
if not hasattr(w,'enable_warmup'):
    print('no preload in this version: the first request waits for the model to load');server.shutdown();sys.exit()
assert conversation==1 and repeated==1 and 'Reused' in w.status.text()

# 3. preload at start-up, then the first request needs no load
reset();E.memory.clear();w.enable_warmup();wait(lambda:len(primes)==1)
assert loads==[('qwen3:4b',E.CONTEXT)] and not chats
# the primed prompt is exactly the fixed prefix of the real request
system=primes[0]['messages'][0]['content'];assert primes[0]['options']['num_predict']==1
run('write');assert len(loads)==1 and chats[0]['options']['num_ctx']==E.CONTEXT and 'Done in' in w.status.text()
assert chats[0]['messages'][0]['content']==system,'fixed prompt changed: no cache reuse'
assert w.chars>0,'progress was not reported'
# a different message keeps the same fixed prompt
answers['English']='On Friday at 10 I will send the invoice, please confirm.'
w.src.setPlainText('Vineri la ora 10 trimit factura, te rog confirmă.');run('write')
assert w.out.toPlainText()==answers['English']
assert chats[-1]['messages'][0]['content']==system and 'Friday' in chats[-1]['messages'][1]['content']
# changing the tone primes the new prompt; progress reached the status bar
n=len(primes);w.tone.setCurrentText('Formal');wait(lambda:len(primes)>n)
assert primes[-1]['messages'][0]['content']!=system
# 4. choosing a language that needs 8B loads it ahead of time
w.target.setCurrentText('Catalan (Catalonia)');wait(lambda:loaded=={'qwen3:8b'})
# 5. start-up/focus preload never unloads, and a foreign model is never touched
assert E.warm('qwen3:4b',False) is False and loaded=={'qwen3:8b'}
loaded.clear();loaded.add('other');assert E.warm('qwen3:4b',True) is False and loaded=={'other'}
# 6. the preference turns it off
reset();w.cfg['preload']=False;w.target.setCurrentIndex(0);pump(1.2);assert not loads
w.cfg['preload']=True
# 7. a request for another model does not wait for a slow preload
reset();E.memory.clear();hang_load.set();aborted.clear()
w.model.setCurrentIndex(1);w.target.setCurrentText('English (UK)');pump(1.2)
hang_load.clear();w.warm_timer.stop()
w.model.blockSignals(True);w.model.setCurrentIndex(0);w.model.blockSignals(False)
started=time.time();run('write');assert time.time()-started<3 and aborted.is_set() and chats[-1]['model']=='qwen3:4b'
# focus changes during a slow load must not restart it
reset();loaded.clear();hang_load.set();aborted.clear();w.schedule_warm(True);pump(1.2);first=w.warm_thread
w.schedule_warm(False);pump(1.2);assert w.warm_thread is first and first.is_alive() and not aborted.is_set()
E.abort(w.warm_event);wait(lambda:not first.is_alive());hang_load.clear()
# 8. closing during a slow preload is immediate
reset();hang_load.set();aborted.clear();w.schedule_warm(True);pump(1.2)
started=time.time();w.close();wait(lambda:w.exiting);assert time.time()-started<3 and aborted.is_set() and not loaded
server.shutdown();server.server_close()
print('PASS: preload, reuse, single model per conversation, abortable load, close')
# 9. the longest permitted input must leave room for the answer inside the context
sizes=[]
E.api=lambda path,body,chunk=None,**k:(sizes.append(sum(len(m['content']) for m in body['messages'])),(_ for _ in ()).throw(RuntimeError))[1]
for tone in E.STYLES:
    try:E.compose('qwen3:4b','a'*600,'Spanish (Spain)',tone,'n'*600,'reply','b'*2200)
    except RuntimeError:pass
tokens=max(sizes)/2.5
print(f'longest prompt: {max(sizes)} characters, about {tokens:.0f} tokens; output cap {E.MAX_OUTPUT}; context {E.CONTEXT}')
assert tokens+E.MAX_OUTPUT<E.CONTEXT
