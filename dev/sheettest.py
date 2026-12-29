"""Sheets, undo, Back and the road-back card at Pixel 8 size. usage: python3 dev/sheettest.py APPDIR OUTDIR [--func]"""
import sys, pathlib, json
from playwright.sync_api import sync_playwright
app=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
func='--func' in sys.argv
url=(app/'index.html').as_uri()
errs=[]; res=[]
def ok(c,m): res.append(('PASS' if c else 'FAIL')+' '+m)
with sync_playwright() as p:
    b=p.chromium.launch()
    ctx=b.new_context(viewport={'width':412,'height':860}, device_scale_factor=2, has_touch=True, is_mobile=True, color_scheme='dark')
    pg=ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.on('console', lambda m: errs.append(m.text) if m.type=='error' else None)
    pg.goto(url)
    pg.evaluate("""()=>{ localStorage.clear(); localStorage.setItem('sturdy.onboarded','true'); localStorage.setItem('sturdy.progv','3');
      localStorage.setItem('sturdy.history', JSON.stringify([{d:'2026-12-14',id:'lowerA',title:'Rehab A: Knee & Hip',mins:34}]));
      localStorage.setItem('sturdy.tests', JSON.stringify([{d:'2026-12-10',calfL:18,calfR:22,toeKneel:3,stepdown:3,drift:0}]));
      localStorage.setItem('sturdy.sound', JSON.stringify('mute')); }""")
    pg.reload(); pg.wait_for_timeout(900)
    road=pg.locator('.road-grid').first
    road.scroll_into_view_if_needed(); pg.wait_for_timeout(900)
    pg.locator('.road-grid').first.locator('..').screenshot(path=str(out/'road.png'))
    pg.evaluate("window.scrollTo(0,0)")
    # rest day log
    if pg.locator('#log-rest').count():
        pg.click('#log-rest'); pg.wait_for_timeout(350); pg.screenshot(path=str(out/'rest-toast.png'))
        if func:
            n1=pg.evaluate("JSON.parse(localStorage['sturdy.history']).length")
            pg.click('#toast .t-act'); pg.wait_for_timeout(200)
            n2=pg.evaluate("JSON.parse(localStorage['sturdy.history']).length")
            ok(n1==2 and n2==1, f'rest undo {n1}->{n2}')
    # finish sheet
    pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(700)
    pg.evaluate("sessionStart=Date.now()-34*60000; setsDone=31; finishSession(false)")
    pg.wait_for_timeout(250); pg.screenshot(path=str(out/'finish-enter.png'))
    pg.wait_for_timeout(900)
    rows=pg.locator('.fb-row[data-slot]')
    rows.nth(1).locator('button[data-fb=up]').click(); rows.nth(2).locator('button[data-fb=down]').click()
    pg.wait_for_timeout(120); pg.screenshot(path=str(out/'finish-mid-slide.png'))
    pg.wait_for_timeout(400); pg.screenshot(path=str(out/'finish-rated.png'))
    if func:
        lv0=pg.evaluate("JSON.stringify(levels)")
        slot1=pg.evaluate("document.querySelectorAll('.fb-row[data-slot]')[1].dataset.slot")
        # drag the handle down halfway: should follow the finger
        g=pg.locator('.sheet-grab').bounding_box(); x=g['x']+g['width']/2; y=g['y']+g['height']/2
        pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,y+80,steps=5); pg.wait_for_timeout(50)
        pg.screenshot(path=str(out/'finish-drag.png'))
        pg.mouse.move(x,y+60,steps=3); pg.mouse.up(); pg.wait_for_timeout(450)
        ok(pg.evaluate("sheetOpen()"), 'short drag springs back, sheet stays')
        pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,y+420,steps=8); pg.mouse.up(); pg.wait_for_timeout(500)
        ok(not pg.evaluate("$('#modal-wrap').classList.contains('on')"), 'long drag closes sheet')
        lv=pg.evaluate("levels"); kg=pg.evaluate("kneeGate.pending")
        ok(lv.get(slot1,0)==1, f'drag-close saved Easy on {slot1}: {lv}')
        ok(kg is not None, 'drag-close set knee next-morning check')
        pg.wait_for_timeout(100); pg.screenshot(path=str(out/'finish-undo-toast.png'))
        pg.click('#toast .t-act'); pg.wait_for_timeout(200)
        ok(pg.evaluate("JSON.stringify(levels)")==lv0 and pg.evaluate("kneeGate.pending") is None, 'undo restores ladders and knee check')
        # backdrop on a demo sheet + Back button
        pg.evaluate("openDemo(defByName('Clamshell'))"); pg.wait_for_timeout(400)
        pg.go_back(); pg.wait_for_timeout(400)
        ok(not pg.evaluate("$('#modal-wrap').classList.contains('on')"), 'Back closes a sheet')
        ok(pg.url.startswith('file:') and 'index.html' in pg.url, 'still in the app after Back')
        # Back in the player opens the end sheet
        pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(600)
        pg.go_back(); pg.wait_for_timeout(400)
        ok(pg.evaluate("$('#player').classList.contains('on') && sheetOpen() && !!document.getElementById('end-keep')"), 'Back in player asks before ending')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        pg.focus('#p-quit'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300); pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        ok(not pg.evaluate("sheetOpen()") and pg.evaluate("$('#player').classList.contains('on')"), 'Esc closes end sheet, player stays')
        ok(pg.evaluate("document.activeElement && document.activeElement.id")=='p-quit', 'focus returns to the button that opened the sheet')
    b.close()
for r in res: print(r)
for e in errs: print('ERR', e)
print('done')
