"""The evaluation set and its runner. Run: python tests/check_eval.py (simulated Ollama)"""
import os,sys,json,tempfile,threading,io
from contextlib import redirect_stdout
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import http.client
root=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(root/'src'));sys.path.insert(0,str(root/'eval'))
tmp=tempfile.TemporaryDirectory();os.environ['LOCALAPPDATA']=tmp.name
import run_eval as R,llengine as E

# ---- the committed cases
cases=R.load_cases(root/'eval/cases.jsonl')
assert not R.validate_cases(cases),R.validate_cases(cases)
assert sum(c['source_lang']=='Romanian' for c in cases)>=120 and sum(c['target']=='Romanian' for c in cases)>=60
assert {c['category'] for c in cases}==set(R.CATEGORIES) and {c['tone'] for c in cases}==set(E.STYLES)
assert R.found('no','No, gracias.') and not R.found('no','nota') and R.found('confirm*','confirmar')
assert R.found("*n't",'I can’t') and R.found('?','¿Vienes?') and R.found('Ședinț*','şedinţa') and R.found('a|b c','b c.')
print('PASS: 200 cases are complete and consistent with the checks')

# ---- the runner
TAGS=[{'name':E.DEFAULT,'size':6},{'name':'qwen3:4b','size':3},{'name':'qwen3:8b','size':5},{'name':'qwen3:14b','size':9},
      {'name':'qwen3:480b-cloud','size':99},{'name':'gemma3:4b','size':4}]
loaded=set();posts=[];intrude=[]
chosen=[next(c for c in cases if c['source']==s and c['target']==t) for s,t in (
    ('Nu am făcut nimic.','Catalan (Catalonia)'),('Bună dimineața!','Spanish (Spain)'),('Good morning, I hope you slept well.','Romanian'))]
class Server(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,b):self.send_response(200);self.end_headers();self.wfile.write(b)
    def do_GET(self):
        if self.path.endswith('/ps'):models=[{'name':m,'size':3*2**30,'size_vram':0} for m in loaded]
        else:models=TAGS
        self.reply(json.dumps({'version':'t','models':models}).encode())
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])));name=data['model'];posts.append(data)
        if data.get('keep_alive')==0:loaded.discard(name);return self.reply(b'{}')
        assert not loaded-{name},'two models loaded'
        assert data['options']['num_ctx']==E.CONTEXT
        loaded.add(name)
        if 'messages' in data:      # Qwen3's switches never reach another model
            qwen=name.startswith('qwen3:')
            assert ('think' in data)==qwen and ('/no_think' in data['messages'][0]['content'])==qwen,data
        if 'messages' not in data:return self.reply(b'{}')
        keys=list(data['format']['properties']);user=data['messages'][1]['content']
        if keys[0]=='score':
            return self.reply(json.dumps({'message':{'content':json.dumps({'score':2,'reason':'ok'})}}).encode())
        if keys[0]=='corrected':answer=json.loads(user.splitlines()[-1])['message']
        else:
            case=next(c for c in chosen if user.endswith(c['source']))
            answer=case['reference'] if case['source']!='Bună dimineața!' else '¡Hola!'
        if intrude:loaded.add(intrude.pop())
        self.reply((json.dumps({'message':{'content':json.dumps({keys[0]:answer})}})+'\n'+
                    json.dumps({'done':True,'load_duration':1e9,'prompt_eval_duration':2e9,'eval_duration':3e9})+'\n').encode())
server=ThreadingHTTPServer(('127.0.0.1',0),Server);threading.Thread(target=server.serve_forever,daemon=True).start()
conn=http.client.HTTPConnection
E.http.client.HTTPConnection=lambda h,p,**kw:conn('127.0.0.1',server.server_port,**kw)
work=Path(tmp.name);small=work/'small.jsonl'
small.write_text(''.join(json.dumps({k:c[k] for k in R.FIELDS},ensure_ascii=False)+'\n' for c in chosen),encoding='utf-8')
def run(*args,out='out'):
    buffer=io.StringIO()
    with redirect_stdout(buffer):code=R.main([*args,'--cases',str(small),'--out',str(work/out)])
    return code,buffer.getvalue()
def reports(out='out'):return {r['model']:r for r in (json.loads(p.read_text(encoding='utf-8')) for p in (work/out).glob('*.json'))}

code,text=run();assert code==0,text
done=reports();assert set(done)==set(E.tags()) and not loaded
nothing,morning,incoming=done['qwen3:4b']['results']
assert incoming['passed'] and incoming['corrected'] is None and incoming['model_calls']==1
assert morning['corrected']=='Bună dimineața!' and not morning['passed'] and morning['missing']==['buenos días']
assert morning['model_calls']>=2 and morning['latency']['write']==3*morning['model_calls']
assert nothing['known_limit'] and morning['memory']['size']==3*2**30 and 'judge' not in morning
assert not any('score' in p.get('format',{}).get('properties',{}) for p in posts)
assert len(list((work/'out').glob('*.md')))==len(E.tags())
print('PASS: pipeline, anchors, timing, memory; judge off by default; models unloaded')

posts.clear();code,text=run('qwen3:4b','--judge',out='judged');assert code==0,text
report=reports('judged')['qwen3:4b']
assert report['judge']=={'model':'qwen3:14b','same_as_evaluated':False},report['judge']
assert report['results'][2]['judge']['score']==2 and report['summary']['judge_mean']==2 and not loaded
assert 'qwen3:14b' not in E.tags()
# another size or quantization of a known model keeps its switches; an unknown model gets no /no_think
assert R.settings('qwen3:14b')['prompt_suffix']=='/no_think' and R.settings(E.DEFAULT.replace('Q5_K_M','Q4_K_M'))['think_mode'] is None
assert R.settings('gemma3:4b')['prompt_suffix']=='' and R.settings('gemma3:4b')['think_mode'] is False
print('PASS: judge is the largest local Qwen3, never a cloud model')

posts.clear();loaded.add('gemma3:4b');code,text=run('qwen3:4b',out='blocked')
assert code==3 and 'gemma3:4b' in text and loaded=={'gemma3:4b'} and not posts,text
loaded.clear();intrude.append('gemma3:4b');code,text=run('qwen3:4b',out='intruded')
assert code==3 and loaded=={'gemma3:4b'},(code,text,loaded)
assert not any(p['model']=='gemma3:4b' for p in posts)
loaded.clear();loaded.add('qwen3:14b');code,text=run('qwen3:14b',out='held')
assert code==3 and loaded=={'qwen3:14b'},text
loaded.clear();posts.clear();code,text=run('qwen3:480b-cloud',out='cloud')
assert code==2 and not posts,text
server.shutdown();server.server_close()
print('PASS: foreign models are never unloaded; cloud models refused')
