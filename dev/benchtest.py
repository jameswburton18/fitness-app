"""Benchmarks log only what was measured: untouched fields are not saved. usage: python3 dev/benchtest.py OUTDIR"""
import sys, pathlib, json
from playwright.sync_api import sync_playwright
out=pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
root=pathlib.Path(__file__).resolve().parent.parent
url=(root/'index.html').as_uri(); errs=[]; fails=[]
def check(c,m): print(('ok   ' if c else 'FAIL ')+m); (None if c else fails.append(m))
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(viewport={'width':412,'height':860}, device_scale_factor=2, has_touch=True, is_mobile=True, color_scheme='dark')
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
    pg.on('console', lambda m: errs.append('console: '+m.text) if m.type=='error' else None)
    pg.goto(url)
    pg.evaluate("""()=>{ localStorage.clear(); localStorage.setItem('sturdy.onboarded','true'); localStorage.setItem('sturdy.progv','3');
      localStorage.setItem('sturdy.sound', JSON.stringify('mute'));
      localStorage.setItem('sturdy.tests', JSON.stringify([{d:'2026-11-01',calfL:18,calfR:20,toeKneel:4,stepDown:3,haunch:5,drift:2}])); }""")
    pg.reload(); pg.wait_for_timeout(400)
    # 1. save with nothing touched: nothing logged
    pg.evaluate("openBench()"); pg.wait_for_timeout(300)
    pg.screenshot(path=str(out/'bench-open.png'), full_page=False)
    pg.click('#bench-save'); pg.wait_for_timeout(300)
    t=pg.evaluate("JSON.parse(localStorage.getItem('sturdy.tests'))")
    check(len(t)==1, 'save with nothing measured logs nothing (%d entries)'%len(t))
    if pg.evaluate("document.getElementById('bench-save')!==null"): pg.evaluate("closeModal()"); pg.wait_for_timeout(300)
    # 2. measure only the right calf (+ twice from last time) and the toe slider; the rest is not logged
    pg.evaluate("openBench()"); pg.wait_for_timeout(300)
    pg.click('[data-step="calfR"][data-d="1"]'); pg.click('[data-step="calfR"][data-d="1"]')
    pg.evaluate("()=>{ const el=document.getElementById('t-toeKneel'); el.value='2'; el.dispatchEvent(new Event('input',{bubbles:true})); }")
    pg.click('#bench-save'); pg.wait_for_timeout(300)
    t=pg.evaluate("JSON.parse(localStorage.getItem('sturdy.tests'))")
    today=pg.evaluate("todayISO()"); e=[x for x in t if x['d']==today]
    check(len(e)==1, 'one entry for today')
    e=e[0] if e else {}
    check(e.get('calfR')==22, 'calfR stepped from last time: %r'%e.get('calfR'))
    check(e.get('toeKneel')==2, 'toe slider saved when moved: %r'%e.get('toeKneel'))
    for k in ['calfL','stepDown','haunch','drift']: check(k not in e, k+' untouched, not logged')
    # 3. readers cope with the partial entry
    road=pg.evaluate("roadCheckpoints().map(c=>c.label+':'+c.val)")
    print(road)
    check('L 18 · R 22' in road[0], 'road card uses last measured calfL with new calfR')
    check(road[2]=='Step-downs:3/10', 'step-downs falls back to the last measured value')
    pg.evaluate("document.querySelector('nav button[data-scr=progress]').click()"); pg.wait_for_timeout(400)
    rows=pg.evaluate("[...document.querySelectorAll('#bench-list .bench-row')].length")
    check(rows>=4, 'progress shows benchmark rows (%d)'%rows)
    # 4. a second save today merges instead of wiping
    pg.evaluate("openBench()"); pg.wait_for_timeout(300)
    pg.click('[data-drift="0"]'); pg.click('#bench-save'); pg.wait_for_timeout(300)
    e=[x for x in pg.evaluate("JSON.parse(localStorage.getItem('sturdy.tests'))") if x['d']==today][0]
    check(e.get('calfR')==22 and e.get('drift')==0, 'second save today keeps earlier fields: %r'%e)
    pg.evaluate("document.querySelector('nav button[data-scr=today]').click()"); pg.wait_for_timeout(300)
    pg.screenshot(path=str(out/'today.png'))
    b.close()
print('\n'.join(errs) or 'no page errors')
sys.exit(1 if fails or errs else 0)
