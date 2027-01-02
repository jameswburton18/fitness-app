"""The log reaching the trainer chat and coaching coming back, against a stand-in for Claude's database.
usage: python3 dev/synctest.py OUTDIR"""
import sys, pathlib, json, subprocess
from playwright.sync_api import sync_playwright
out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
root=pathlib.Path(__file__).resolve().parent
app=out/'app'; subprocess.run([sys.executable,str(root/'build_artifact.py'),str(app)],check=True)
url=(app/'index.html').as_uri(); res=[]; errs=[]
def ok(c,m): res.append(('PASS ' if c else 'FAIL ')+m)
# stand-in: documents live in Python, so they outlast a phone. Keys come back in another order, as a real store may.
DB={}; net={'up':True}
def call(op,path,data=None):
    if not net['up']: return {'err':'unavailable'}
    if op=='set': DB[path]=json.loads(data); return {}
    if op=='get': return {'docs':[[k.split('/')[1],dict(reversed(list(v.items())))] for k,v in DB.items() if k.startswith(path+'/')]}
    return {'doc':DB.get(path)}
FAKE="""window.claude={use:async n=>{ if(n!=='db') return null;
  const go=async(...a)=>{ const r=await window.__db(...a); if(r.err) throw {code:r.err}; return r; };
  return {collection:c=>({get:async()=>({metadata:{fromCache:false},docs:(await go('get',c)).docs.map(([id,d])=>({id,data:()=>d}))})}),
    doc:p=>({set:async d=>{ await go('set',p,JSON.stringify(d)); },
      onSnapshot:cb=>{ const f=async()=>{ try{ const d=(await go('one',p)).doc; cb({exists:!!d,data:()=>d}); }catch(e){} }; window.__poll=f; f(); return ()=>{}; }})}; }};"""
BACKUP={'app':'sturdy','progv':3,'levels':{'knee':1,'push':3,'toe':3,'calf':4},'kit':{'band':True},'blockStart':'2026-09-28','kneeMode':None,
  'kneeGate':{'passes':1,'pending':{'d':'2026-01-01','rung':1,'rating':'up'},'result':None},
  'tests':[{'d':'2026-11-05','calfL':28,'calfR':30}],'pain':[{'d':'2026-10-29','knee':0}],
  'history':[{'d':'2026-10-29','id':'yoga','title':'Yoga Flow','mins':21},{'d':'2026-11-02','id':'lowerA','title':'Rehab A: Knee & Hip','mins':35}]}
bf=out/'backup.json'; bf.write_text(json.dumps(BACKUP))
with sync_playwright() as p:
    b=p.chromium.launch()
    def phone():
        ctx=b.new_context(viewport={'width':412,'height':860},has_touch=True,is_mobile=True,color_scheme='dark')
        ctx.expose_function('__db',call); ctx.add_init_script(FAKE); pg=ctx.new_page()
        pg.on('pageerror',lambda e:errs.append(str(e))); pg.on('console',lambda m:errs.append(m.text) if m.type=='error' and 'ERR_' not in m.text else None)
        pg.goto(url); pg.wait_for_timeout(500); return pg
    pg=phone()
    ok(pg.is_visible('#cc-file') and not pg.evaluate("sheetOpen()") and not DB,'first run asks for the old log and sends nothing')
    pg.screenshot(path=str(out/'1-first.png'))
    with pg.expect_file_chooser() as fc: pg.click('#cc-file')
    fc.value.set_files(str(bf)); pg.wait_for_timeout(1300)
    ok(len(DB.get('log/2026-10',{}).get('history',[]))==1 and len(DB['log/2026-11']['history'])==1 and DB['log/now']['tests'],'old log lands in the database')
    ok('2 of 13' in DB['log/now']['rungNames']['knee'],'rungs readable in words: '+DB['log/now']['rungNames']['knee'])
    # a workout while offline, then the connection returns
    net['up']=False
    pg.evaluate("startSession('upper')"); pg.wait_for_timeout(300)
    pg.evaluate("sessionStart=Date.now()-20*60000; setsDone=9; finishSession(true)"); pg.wait_for_timeout(300)
    pg.locator('.fb-row[data-slot=push] button[data-fb=up]').click(); pg.click('#fb-close'); pg.wait_for_timeout(1000)
    mon=pg.evaluate("todayISO().slice(0,7)")
    ok('log/'+mon not in DB and 'Saved on this phone' in pg.inner_text('#data-note') if pg.is_visible('#data-note') else 'Saved on this phone' in pg.text_content('#data-note'),'offline: kept on the phone and says so')
    net['up']=True; pg.evaluate("dispatchEvent(new Event('online'))"); pg.wait_for_timeout(600)
    h=DB.get('log/'+mon,{}).get('history',[{}])[-1]
    ok(h.get('sets')==9 and h.get('early') and h.get('rate')=={'push':'easy'} and h['rungs']['push']==3,'workout arrives with sets, rungs and ratings '+json.dumps(h))
    ok(DB['log/now']['levels']['push']==4,'new rung arrives')
    # second phone picks the whole log up
    p2=phone(); ok(p2.evaluate("history.length")==3 and p2.evaluate("levels.push")==4 and p2.is_hidden('#coach-card'),'another phone gets the full log'); 
    # trainer sends a plan
    DB['coach/now']={'id':'t1','d':'2027-01-04','note':'Good week. Shoulder moves on.','levels':{'shoulder':3},'plan':{'why':'Short days first.','week':['cmend1','rest','cmend1','rest','cmend1','yoga','rest'],
      'sessions':{'cmend1':{'title':'Back and shoulder','short':'Mend','desc':'Short and easy on the foot.','rehab':True,'blocks':[{'h':'Main'},{'drill':'wallsit','sets':2,'secs':40,'rest':20},{'slot':'shoulder'},{'move':{'n':'Towel squeeze','d':'Squeeze a towel','mode':'reps','reps':'8 / side'}}]}}}}
    pg.evaluate("__poll()"); pg.wait_for_timeout(300); pg.evaluate("scrollTo(0,0)"); pg.screenshot(path=str(out/'2-plan.png'))
    ok(pg.evaluate("WEEK[0]")=='lowerA' and pg.is_visible('#cc-yes'),'plan is shown, not applied')
    pg.click('#cc-yes'); pg.wait_for_timeout(1200); pg.screenshot(path=str(out/'3-used.png'))
    ok(pg.evaluate("WEEK[0]")=='cmend1' and DB['log/now']['coachAck']['did']=='used' and DB['log/now']['levels']['shoulder']==3,'Use this applies it and tells the chat')
    ok(pg.evaluate("buildSteps('cmend1').steps.filter(s=>s.kind==='work').map(s=>s.secs||s.reps)")[:2]==[40,40],'plan sets its own dose')
    pg.click('#toast .t-act'); pg.wait_for_timeout(1000)
    ok(pg.evaluate("WEEK[0]")=='lowerA' and 'shoulder' not in DB['log/now']['levels'],'Undo puts the old plan back')
    pg.evaluate("document.querySelector('#cc-yes').click()"); pg.wait_for_timeout(1000)
    pg.evaluate("startSession('cmend1')"); pg.wait_for_timeout(300)
    pg.evaluate("stepIx=steps.length-1; showStep({dir:'f'})"); pg.wait_for_timeout(500); pg.screenshot(path=str(out/'4-newmove.png')); pg.evaluate("closePlayer()")
    pg.reload(); pg.wait_for_timeout(600); ok(pg.evaluate("WEEK[0]")=='cmend1','plan survives a reload')
    # messages that break the rules are refused and reported
    for i,(bad,why) in enumerate([({'levels':{'knee':99}},'rung'),({'plan':{'week':['nope']*7}},'session'),({'note':'<img src=x onerror=alert(1)>'},'plain'),({'levels':{'toe':4}},'springy'),({'plan':{'week':['constructor']*7}},'session')]):
        DB['coach/now']=dict({'id':'b%d'%i,'note':'hi'},**bad); pg.evaluate("__poll()"); pg.wait_for_timeout(1000)
        a=DB['log/now']['coachAck']; ok(a['did']=='problem' and why in a['why'] and pg.is_hidden('#coach-card'),'refused: '+a.get('why',''))
    DB['coach/now']={'id':'n','note':'Rest today.'}; pg.evaluate("__poll()"); pg.wait_for_timeout(200); pg.click('#cc-ok'); pg.wait_for_timeout(900)
    ok(DB['log/now']['coachAck']['did']=='read','a plain note is marked read')
    old=dict(BACKUP,history=BACKUP['history'][:1]); bf.write_text(json.dumps(old)); pg.evaluate("d=>applyBackup(d)",old); ok(pg.evaluate("history.length")==3,'an older backup cannot overwrite the log')
    b.close()
print('\n'.join(res)); print('errors:',errs); sys.exit(any(r.startswith('FAIL') for r in res) or bool(errs))
