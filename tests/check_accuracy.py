"""Regression tests for the 4.6 fixes. Run: python check_46.py (simulated Ollama)."""
import os,sys,time,json,tempfile,threading,socket
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
root=Path(tmp.name)/'LinguaLocal4';root.mkdir()
# Damaged user files must not stop the app from starting.
(root/'settings.json').write_text('[1,2]');(root/'model-routes50.json').write_text('{broken')
(root/'library.sqlite').write_bytes(b'not a database'*200)
import llwindow as L,llengine as E,llchecks as C

# ---- facts
def ok(a,b,d='English'):assert not C.fact_warnings(a,b,d),(a,b,C.fact_warnings(a,b,d))
def bad(a,b,d='English'):assert C.fact_warnings(a,b,d),(a,b)
ok('Total 1.500,50 lei','Total 1,500.50 lei')
ok('La ora 18:00','At 6 pm');ok('La ora 18:30','At 6:30 p.m.');ok('At 6 pm','La ora 18:00','Romanian')
ok('La ora 18:00','A las 18','Spanish');ok('Am 2 copii','Tengo dos hijos','Spanish')
ok('Am două întrebări','I have 2 questions');ok('Pe 12.05','On 12 May');ok('Camera 05','Room 5')
ok('Costă 20 €','It costs 20 euros');ok('12.05.2027','12/05/2027')
bad('900 euros','500 de euro','Romanian');bad('at 18:00','at 16:00');bad('20 lei','20 euros')
bad('Call 0712 345 678','Call 0712 345 679');bad('See you tomorrow','See you tomorrow at 5')
bad('5 and 5','5');bad('1.5 kg','15 kg')
for a,b in [('see https://a.ro/x?i=1.','vezi https://a.ro/y.'),('scrie la ion@x.ro','write to ion@y.ro'),('salut','hi www.evil.com')]:
    try:C.check_links(a,b);raise AssertionError((a,b))
    except ValueError:pass
C.check_links('Vezi (https://a.ro/x).','See https://a.ro/x')
print('PASS: numbers, currencies, links')

# ---- false rejections reported for 4.5
E.check_calendar('Merg vinerea la sală.','I go to the gym on Fridays.','English')
E.check_calendar('Sunt aici în ultimele luni.','I have been here for the last months.','English')
E.check_calendar('Trimite cel târziu vineri.','Send it by Friday.','English')
E.verify('The user wants a refund for the order.','Utilizatorul vrea banii înapoi.','English (UK)','Natural')
try:
    E.verify('I will come tomorrow morning, I promise you.','Vin mâine dimineață, îți promit.','Same language','Natural')
    raise AssertionError('translated rewrite accepted')
except ValueError:pass
print('PASS: former false rejections; rewrite stays in its language')

# ---- GUI against a simulated Ollama
responses=[];loaded=set();release_stream=threading.Event();stream_closed=threading.Event();calls=[]
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        self.send_response(200);self.end_headers()
        self.wfile.write(json.dumps({'version':'t','models':[{'name':m} for m in (loaded.copy() if self.path.endswith('/ps') else E.MODELS.values())]}).encode())
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(200);self.end_headers()
        if data.get('keep_alive')==0 and not data.get('messages'):loaded.discard(data['model']);self.wfile.write(b'{}');return
        loaded.add(data['model']);calls.append(data)
        value=responses.pop(0)
        if value=='HANG':
            # Behaves like a slow model: silent until the client hangs up.
            self.connection.settimeout(8)
            try:
                if self.connection.recv(1)==b'':stream_closed.set()
            except OSError:pass
            return
        key=next(iter(data['format']['properties']))
        self.wfile.write((json.dumps({'message':{'content':json.dumps({key:value})}})+'\n{"done":true}\n').encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda h,p,**kw:conn('127.0.0.1',server.server_port,**kw)
app=L.QApplication([]);w=L.Window();w.flags['correct'].setChecked(False);w.cfg['correct']=False;w.show();app.processEvents()
assert list(root.glob('library.sqlite.damaged-*')) and {k:v for k,v in w.cfg.items() if k!='correct'}=={} and E.available()=={}
print('PASS: damaged settings, routes and database')
def wait(cond,limit=6):
    end=time.time()+limit
    while not cond() and time.time()<end:app.processEvents();time.sleep(.01)
    assert cond(),w.status.text()
def history():return w.db.execute('select count(*) from notes where star=0').fetchone()[0]
def run():E.memory.clear();w.start('write');wait(lambda:not w.busy)
w.cfg.update(history=True,auto=True);app.clipboard().setText('sentinel')
w.target.setCurrentText('English (UK)');w.src.setPlainText('Îți dau 900 de euro mâine dimineață.')
wrong='I will give you 500 euros tomorrow morning.';right='I will give you 900 euros tomorrow morning.'
responses[:]=[wrong,wrong];run()
assert w.out.toPlainText()==wrong and 'VERIFY' in w.status.text() and app.clipboard().text()=='sentinel' and not history()
responses[:]=[wrong,right];run()
assert w.out.toPlainText()==right and 'VERIFY' not in w.status.text() and app.clipboard().text()==right and history()==1
responses[:]=[wrong,'Bon dia, avui no puc venir.'];run()
assert w.out.toPlainText()==wrong and 'VERIFY' in w.status.text()
print('PASS: doubtful facts are retried, flagged, never auto-copied')
for again in range(2):
    stream_closed.clear();responses[:]=['HANG'];n=len(calls);E.memory.clear();w.start('write');wait(lambda:len(calls)>n)
    started=time.time();w.cancel();wait(stream_closed.is_set,3);assert time.time()-started<3
    responses[:]=[right];run();assert w.out.toPlainText()==right,w.status.text()
print('PASS: Stop closes the model stream and the next request runs at once')
w.tabs.setCurrentIndex(1);w.received.setPlainText('Bonjour, je ne peux pas venir demain.');n=len(calls)
w.start('translate');wait(lambda:not w.busy);assert 'manually' in w.status.text() and len(calls)==n
w.close();wait(lambda:w.exiting);server.shutdown();server.server_close()
print('PASS: unsure language asks the user; clean close')
