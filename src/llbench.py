"""The model benchmark: how correct and how fast each installed model is on this PC.

Every model gets the same 40 fixed messages (llcases.py) through the app's own pipeline: correct
the original, translate, verify, retry once. Nothing the user typed is used or stored.

Points per message: 1 = translated, every expected fact present and nothing doubtful;
0.5 = the facts are present, but the app would show a VERIFY warning; 0 = no translation,
a fact is missing, or a known mistake is present. Correctness is the points in percent.
"""
import datetime,json,re,statistics,time,unicodedata
import llengine as E
from llcases import CASES

RESULTS=E.ROOT/'benchmark50.json'
LANGS=('Spanish','English','Catalan','Romanian')
CLOSE=10        # with 40 messages, a smaller difference in correctness may be chance

def normalize(text):
    text=unicodedata.normalize('NFC',text).replace('’',"'").replace('ş','ș').replace('ţ','ț')
    return text.replace('Ş','Ș').replace('Ţ','Ț').casefold()
def found(anchor,text):
    """An anchor is one or more alternatives separated by "|", matched as whole words,
    ignoring case. A leading or trailing "*" also accepts a longer word on that side."""
    text=normalize(text)
    for alternative in anchor.split('|'):
        core=normalize(alternative.strip('*'))
        left=r'(?<!\w)' if core[:1].isalnum() and not alternative.startswith('*') else ''
        right=r'(?!\w)' if core[-1:].isalnum() and not alternative.endswith('*') else ''
        if core and re.search(left+re.escape(core)+right,text):return True
    return False
def anchor_problems(case,output):
    missing=[a for a in case['must_contain'] if not found(a,output)]
    forbidden=[a for a in case['must_not_contain'] if found(a,output)]
    return missing,forbidden

def grade(case,output,warnings):
    """(points, problem) of one translation."""
    missing,forbidden=anchor_problems(case,output)
    if missing or forbidden:
        return 0,'; '.join((['missing: '+', '.join(missing)] if missing else [])+(['wrong: '+', '.join(forbidden)] if forbidden else []))
    # A short text may be impossible to attribute to one language; that is not a mistake.
    doubts=[w for w in warnings if not w.startswith('short text')]
    return (0.5,'; '.join(doubts)) if doubts else (1,'')
def run_case(model,case):
    """Translate one message as the app does, and time all of it."""
    E.corrections.clear()       # an identical earlier message must not make this one look faster
    start=time.monotonic();output='';count=spent=0
    try:
        text,_,_=E.correct(model,case['source'],E.source_language(case['source']))
        output,stats=E.compose(model,text,case['target'],case['tone'])
        points,problem=grade(case,output,stats['warnings'])
        count,spent=stats.get('eval_count',0),stats.get('eval_duration',0)/1e9
    except ValueError as err:points,problem=0,str(err)
    return dict(source=case['source'],target=case['target'],output=output,points=points,problem=problem,
                seconds=time.monotonic()-start,tokens=count,writing=spent)
def percent(records):return round(100*sum(r['points'] for r in records)/len(records)) if records else 0
def summarize(records):
    seconds=[r['seconds'] for r in records];writing=sum(r['writing'] for r in records)
    return dict(score=percent(records),
        languages={k:percent([r for r in records if r['target'].startswith(k)]) for k in LANGS},
        seconds=round(statistics.median(seconds),1),slowest=round(max(seconds),1),
        speed=round(sum(r['tokens'] for r in records)/writing,1) if writing else 0)

def load():
    """Saved results by model tag. A damaged file means "not tested yet"."""
    try:data=json.loads(RESULTS.read_text(encoding='utf8'))
    except (OSError,ValueError):return {}
    if not isinstance(data,dict):return {}
    return {k:v for k,v in data.items() if isinstance(v,dict) and (isinstance(v.get('error'),str) or
            (all(isinstance(v.get(x),(int,float)) for x in ('score','seconds','slowest','load')) and isinstance(v.get('languages'),dict)))}
def store(tag,result):
    data=load();data[tag]=result
    tmp=RESULTS.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding='utf8');tmp.replace(RESULTS)

def advice(results):
    """Conclusions from complete results only: {tag: result} of the installed models."""
    tested={k:v for k,v in results.items() if 'error' not in v}
    lines=[E.label(k)+' could not run on this PC. It can be deleted.' for k,v in results.items() if 'error' in v]
    if len(tested)<2:return lines
    best=max(tested,key=lambda k:(tested[k]['score'],-tested[k]['seconds']))
    fast=min(tested,key=lambda k:(tested[k]['seconds'],-tested[k]['score']))
    lines.append(f"Most correct: {E.label(best)} ({tested[best]['score']}%, {tested[best]['seconds']} s per message)")
    lines.append(f"Fastest: {E.label(fast)} ({tested[fast]['seconds']} s per message, {tested[fast]['score']}%)")
    kept=dict(tested)
    for tag in sorted(tested,key=lambda k:(tested[k]['score'],-tested[k]['seconds'])):
        mine=tested[tag]
        # Only when another model is at least as good in every language and at least as fast.
        better=next((k for k,v in kept.items() if k!=tag and v['seconds']<=mine['seconds'] and
                     all(v['languages'].get(x,0)>=mine['languages'].get(x,0) for x in LANGS)),None)
        if better:
            del kept[tag];lines.append(f'{E.label(tag)} can be deleted: {E.label(better)} is at least as correct in every language, and as fast.')
    if len(kept)==len(tested):lines.append('No model is worse at everything: choose between correctness and speed.')
    lines.append(f'Differences under {CLOSE} points may be chance.')
    return lines

def run(log,cases=None):
    """Test every installed model. Each finished model is saved, so Stop keeps the earlier ones."""
    cases=cases or CASES
    E.installed();E.ready(None);models=E.usable()
    log(f'{len(models)} models, {len(cases)} messages each. This can take an hour or more without a GPU. Stop keeps the finished models.\n')
    for m in models:E.api('generate',dict(model=m,keep_alive=0,stream=False))
    for m in models:
        log('\n'+E.label(m)+'\n')
        try:
            start=time.monotonic()
            E.api('generate',dict(model=m,keep_alive=E.KEEP,stream=False,options=dict(num_ctx=E.spec(m)['num_ctx'])),timeout=300)
            loading=time.monotonic()-start;records=[]
            for number,case in enumerate(cases,1):
                r=run_case(m,case);records.append(r)
                log(f"  {number}/{len(cases)}  {'OK' if r['points']==1 else 'CHECK' if r['points'] else 'WRONG'}  {r['seconds']:.1f} s  {case['target']}\n")
                if r['points']<1:log(f"      {r['source']}\n      => {r['output'] or '(no translation)'}\n      {r['problem']}\n")
            result=dict(summarize(records),load=round(loading,1),memory=E.hardware(m),records=records)
            log(f"{E.label(m)}: {result['score']}% correct, {result['seconds']} s per message, {result['speed']} tokens/s\n{result['memory']}\n")
        except (E.ModelError,TimeoutError) as err:
            # This PC cannot run this model (for example, not enough memory). Go on with the next.
            result=dict(error=str(err)[:250]);log('Failed: '+result['error']+'\n')
        finally:E.api('generate',dict(model=m,keep_alive=0,stream=False))
        store(m,dict(result,date=datetime.date.today().isoformat()))
    results=load()
    log('\n'+'\n'.join(advice({m:results[m] for m in models}))+'\n')
