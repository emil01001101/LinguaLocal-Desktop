"""The three-step pipeline: detect the language, correct the original, then translate.

Run: python tests/check_pipeline.py (simulated Ollama)
"""
import os,sys,time,json,tempfile,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'src'))
os.environ['QT_QPA_PLATFORM']='offscreen'
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
import llwindow as L,llengine as E

# ---- deterministic parts
typo='buna dimineataa, azi nu venim la cafea ca e prea frig afara si inauntru e prea cald.'
fixed='Bună dimineața, azi nu venim la cafea, că e prea frig afară și înăuntru e prea cald.'
bad='Hola, dimineta, ¿vienes a la cafetería antes del mediodía? Está frío afuera y dentro está caliente. ¿Te quedas para el café? 😊'
good='Buenos días, hoy no vamos a tomar café porque fuera hace demasiado frío y dentro hace demasiado calor.'
assert E.source_language(typo)=='Romanian'
try:E.verify(bad,typo,'Spanish (Spain)','Natural');raise AssertionError('reported bad translation accepted')
except ValueError as err:assert 'Negation' in str(err)
found=[];E.verify(good,fixed,'Spanish (Spain)','Natural',True,found);assert not found,found
for out,why in [('Buenos días, hoy no vamos a tomar café. ¿Te quedas?','a statement became a question'),
                ('Buenos días, hoy no vamos a tomar café porque hace frío fuera y calor dentro 😊','emoji added')]:
    found=[];E.verify(out,fixed,'Spanish (Spain)','Natural',True,found);assert why in found,(out,found)
assert 'Buenos días' in E.hints(fixed,'Spanish (Spain)') and 'Hola' not in E.hints(fixed,'Spanish (Spain)')
E.check_correction(typo,fixed,'Romanian')
E.check_correction('nu e problema','Nu e nicio problemă.','Romanian')
E.check_correction('no hay problema','No hay ningún problema.','Spanish')
for wrong,why in [('Bună dimineața, azi venim la cafea, că e frig afară.','negation'),
                  ('Bună dimineața, azi nu venim la cafea?','question'),
                  ('Good morning, today we are not coming for coffee, it is too cold outside.','language'),
                  ('Bună dimineața, azi nu venim la cafea la ora 10, că e frig.','numbers'),
                  ('Azi nu mergem nicăieri, rămânem acasă toată ziua cu copiii.','rewritten')]:
    try:E.check_correction(typo,wrong,'Romanian');raise AssertionError('correction accepted: '+wrong)
    except ValueError as err:assert why in str(err),(why,err)
# both negations kept: "nu ... nimic" stays two
E.verify('No he hecho nada hoy.','Azi nu am făcut nimic.','Spanish (Spain)','Natural')
print('PASS: negation, question form, emoji, greetings, correction guard')

# ---- the window, against a simulated Ollama
queue={'corrected':[],'final':[]};seen=[];loaded=set()
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,b):self.send_response(200);self.end_headers();self.wfile.write(b)
    def do_GET(self):
        names=loaded.copy() if self.path.endswith('/ps') else E.MODELS.values()
        self.reply(json.dumps({'version':'t','models':[{'name':m} for m in names]}).encode())
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if data.get('keep_alive')==0:loaded.discard(data['model'])
        else:loaded.add(data['model'])
        if 'messages' not in data:return self.reply(b'{}')
        key=next(iter(data['format']['properties']))
        seen.append((key,data['messages'][0]['content'],data['messages'][1]['content']))
        value=queue['corrected' if key=='corrected' else 'final'].pop(0)
        self.reply((json.dumps({'message':{'content':json.dumps({key:value})}})+'\n'+
                    json.dumps({'done':True,'load_duration':1e9,'prompt_eval_duration':2e9,'eval_duration':3e9})+'\n').encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda h,p,**kw:conn('127.0.0.1',server.server_port,**kw)
app=L.QApplication([]);w=L.Window();w.show()
def wait(cond,limit=6):
    end=time.time()+limit
    while not cond() and time.time()<end:app.processEvents();time.sleep(.01)
    assert cond(),w.status.text()
def run(kind):w.start(kind);wait(lambda:not w.busy);assert 'Error' not in w.status.text(),w.status.text()

assert w.cfg.get('correct',True) and w.flags['correct'].isChecked()     # on by default
# the reported case: corrected first, bad translation rejected, good one shown
w.src.setPlainText(typo)
queue['corrected']=[fixed];queue['final']=[bad,good];run('write')
assert [k for k,*_ in seen]==['corrected','final_spanish','final_spanish']
assert 'Romanian' in seen[0][1] and json.loads(seen[0][2])=={'message':typo}                   # step 2 knows the language
assert fixed in seen[1][2] and typo not in seen[1][2]                   # step 3 gets the corrected text
assert 'Buenos días' in seen[1][2] and 'Negation lost' in seen[2][2]
assert w.fixed.toPlainText()==fixed and w.out.toPlainText()==good
assert '3 model calls' in w.status.text() and 'reading 6.0 s' in w.status.text(),w.status.text()
print('PASS: reported case corrected, rejected once, then translated')
# another target reuses the correction
seen.clear();w.target.setCurrentText('English (UK)');w.src.setPlainText(typo)
queue['final']=["Good morning, we're not coming for coffee today, because it's too cold outside and too warm inside."];run('write')
assert [k for k,*_ in seen]==['final_english']
# a correction that changes the meaning is ignored: the original is translated, with a note
E.memory.clear();E.corrections.clear();seen.clear();w.src.setPlainText(typo)
queue['corrected']=['Bună dimineața, azi venim la cafea.']*2;queue['final']=["Good morning, we're not coming for coffee today, because it's too cold outside and too warm inside."]
run('write');assert [k for k,*_ in seen]==['corrected','corrected','final_english'] and typo in seen[2][2] and w.fixed.toPlainText()==typo and 'VERIFY' in w.status.text() and 'without correction' in w.status.text()
# "Same language" needs no extra step; correction can be turned off
seen.clear();w.target.setCurrentText('Same language');queue['final']=[fixed];run('write');assert [k for k,*_ in seen]==['rewritten']
w.flags['correct'].setChecked(False);w.apply();assert w.cfg['correct'] is False
seen.clear();E.memory.clear();w.target.setCurrentText('English (UK)');w.src.setPlainText(typo)
queue['final']=["Good morning, we're not coming for coffee today, because it's too cold outside and too warm inside."];run('write')
assert [k for k,*_ in seen]==['final_english'] and not w.fixed.toPlainText()
w.flags['correct'].setChecked(True);w.apply()
print('PASS: correction reused across targets, meaning guard, Same language, preference')
# incoming message and reply draft are corrected in their own languages
seen.clear();w.tabs.setCurrentIndex(1)
w.received.setPlainText('ola, mañana no puedo ir a la reunion, lo siento mucho de verdad');w.idea.setPlainText('nu e problema, ne vedem saptamana viitoare')
queue['corrected']=['Hola, mañana no puedo ir a la reunión, lo siento mucho de verdad.','Nu e nicio problemă, ne vedem săptămâna viitoare.']
queue['final']=['Bună, mâine nu pot veni la ședință, îmi pare foarte rău, sincer.','No pasa nada, nos vemos la semana que viene.']
run('reply')
assert [k for k,*_ in seen]==['corrected','final_romanian','corrected','final_spanish'],seen
assert 'Spanish' in seen[0][1] and 'Romanian' in seen[2][1]
assert 'semana que viene' in w.answer.toPlainText() and 'Nu e nicio problemă' in seen[3][2]
print('PASS: incoming message and reply draft corrected first')

# Reported in 5.1: Qwen3 4B changed the negation while correcting, so the uncorrected text was translated.
david='Buna david azi dimineata nu am putut iesi din garaj asa c ao sa merg pamien pala la brutarie ca sa iau paine'
expected='Bună, David! Azi-dimineață nu am putut ieși din garaj, așa că o să merg mâine până la brutărie ca să iau pâine.'
spanish='¡Hola, David! Esta mañana no he podido salir del garaje, así que mañana iré a la panadería a comprar pan.'
E.check_correction(david,expected,'Romanian')
E.check_correction('nam putut veni','N-am putut veni.','Romanian')          # glued negation is still a negation
for a,b in E.EXAMPLES['Romanian']:E.check_correction(a,b,'Romanian')       # the examples obey the guard
w.tabs.setCurrentIndex(0);w.target.setCurrentText('Spanish (Spain)');seen.clear()
w.src.setPlainText(david)
dropped='Bună, David! Azi-dimineață am putut ieși din garaj, așa că o să merg mâine până la brutărie ca să iau pâine.'
queue['corrected']=[dropped,expected];queue['final']=[spanish];run('write')
assert [k for k,*_ in seen]==['corrected','corrected','final_spanish'],seen
assert 'negation changed' in seen[1][2] and json.dumps(dropped,ensure_ascii=False) in seen[1][2]   # the retry says why
assert seen[1][1]==seen[0][1]                                    # same fixed prompt: cache reuse
assert w.fixed.toPlainText()==expected and expected in seen[2][2] and 'VERIFY' not in w.status.text()
assert 'Example:' in seen[0][1] and 'phone' in seen[0][1]
# both attempts rejected: the original is used and the proposal is shown to the user
E.corrections.clear();E.memory.clear();seen.clear();w.src.setPlainText(david)
queue['corrected']=[dropped,dropped];queue['final']=[spanish];run('write')
assert w.fixed.toPlainText()==david and 'Model proposed' in w.status.toolTip() and 'Azi-dimineață am putut' in w.status.toolTip()
w.close();server.shutdown()
print('PASS: rejected correction is retried with the reason; proposal shown when it still fails')
