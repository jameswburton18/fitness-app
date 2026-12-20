"""Visual eval: screenshots of Sturdy's key screens for two versions, scored against the
delightful-ui checks, written as a before/after page you can open on a phone.

usage: python3 dev/visualeval.py [--base REF] [--head REF|.] [--out DIR] [--label-base TXT] [--label-head TXT]
  --base  git ref for "before" (default: origin's live branch)
  --head  git ref for "after", or "." for the working tree (default ".")
  --out   output folder (default /tmp/sturdy-eval); open OUT/index.html, or publish the folder

Each version runs the same script: same fake date, same saved data, Pixel 8 size, sound muted.
Checks are behaviour tests (does it save, can you undo, does Back keep you in the app) and
measurements (touch targets, words broken across lines, layout shift, endless animations).
A check that a version can't run (missing screen) counts as a fail and says why.
"""
import sys, json, html, pathlib, subprocess, tempfile, shutil, argparse, datetime
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIVE = 'origin/claude/personal-android-fitness-app-juilwq'
MON = datetime.datetime(2026, 12, 21, 9, 0)    # a rehab day
SUN = datetime.datetime(2026, 12, 20, 9, 0)    # a rest day
PHONE = dict(viewport={'width': 412, 'height': 860}, device_scale_factor=2, has_touch=True, is_mobile=True, color_scheme='dark')

SEED = """()=>{ localStorage.clear();
  const s=(k,v)=>localStorage.setItem('sturdy.'+k, JSON.stringify(v));
  localStorage.setItem('sturdy.onboarded','true'); localStorage.setItem('sturdy.progv','3');
  s('sound','mute'); s('soundTip',true);
  s('history',[{d:'2026-12-14',id:'lowerA',title:'Rehab A: Knee & Hip',mins:38},{d:'2026-12-15',id:'upper',title:'Upper Body + Core',mins:31},
               {d:'2026-12-16',id:'lowerB',title:'Rehab B: Hinge & Knee',mins:44},{d:'2026-12-18',id:'lowerC',title:'Rehab C: Knee & Toe',mins:41}]);
  s('tests',[{d:'2026-12-10',calfL:18,calfR:22,toeKneel:3,stepdown:3,drift:0}]);
  s('pain',[{d:'2026-12-14',knee:2,toe:3},{d:'2026-12-16',knee:2,toe:2},{d:'2026-12-18',knee:1,toe:2}]);
  s('levels',{hip:1,calf:1,toe:1});
}"""

# ---- measurements run inside the page ----
JS_TARGETS = """()=>{ const out=[]; const seen=new Set();
  for(const el of document.querySelectorAll('button,a,[role=button],input,summary,select')){
    const r=el.getBoundingClientRect(); const cs=getComputedStyle(el);
    if(r.width===0||r.height===0||cs.visibility==='hidden'||r.bottom<0||r.top>innerHeight) continue;
    if(el.closest('[aria-hidden=true]')) continue;
    // only what a finger can reach: the target must be on top at its centre (not under a sheet or the player)
    const cx=Math.min(innerWidth-1,Math.max(0,r.left+r.width/2)), cy=Math.min(innerHeight-1,Math.max(0,r.top+r.height/2));
    const hit=document.elementFromPoint(cx,cy); if(!hit || !(el===hit || el.contains(hit) || hit.contains(el))) continue;
    // links inside running text are exempt (WCAG 2.5.8 inline exception)
    if(cs.display==='inline' && el.parentElement && /\S/.test([...el.parentElement.childNodes].filter(x=>x.nodeType===3).map(x=>x.data).join(''))) continue;
    // a ::after hit-area expander counts
    const a=getComputedStyle(el,'::after'); let w=r.width,h=r.height;
    if(a.content!=='none' && a.position==='absolute'){ const t=parseFloat(a.top)||0, l=parseFloat(a.left)||0; if(t<0) h-=2*t; if(l<0) w-=2*l; }
    const m=Math.min(w,h); const label=(el.getAttribute('aria-label')||el.textContent||el.id||el.tagName).trim().replace(/\\s+/g,' ').slice(0,40);
    if(seen.has(label+m)) continue; seen.add(label+m);
    if(m<24) out.push({label, w:Math.round(w), h:Math.round(h)});
  } return out; }"""
JS_BROKEN = """()=>{ const out=[]; const tw=document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while(n=tw.nextNode()){
    const p=n.parentElement; if(!p || !p.offsetParent && getComputedStyle(p).position!=='fixed') continue;
    // labels only (up to 3 words): a label should read at a glance; paragraphs may wrap at hyphens
    if(n.data.trim().split(/\s+/).length>3) continue;
    const r=p.getBoundingClientRect(); if(r.bottom<0||r.top>innerHeight) continue;
    const re=/[A-Za-z][A-Za-z'’-]{2,}[A-Za-z]/g; let m;
    while(m=re.exec(n.data)){ const rg=document.createRange(); rg.setStart(n,m.index); rg.setEnd(n,m.index+m[0].length);
      const tops=new Set([...rg.getClientRects()].filter(x=>x.width>0).map(x=>Math.round(x.top)));
      if(tops.size>1) out.push(m[0]); }
  } return [...new Set(out)]; }"""
JS_ENDLESS = """()=>document.getAnimations().filter(a=>a.playState==='running' && a.effect && a.effect.getComputedTiming().iterations===Infinity)
  .map(a=>(a.animationName||'anim')+' on '+((a.effect.target&&(a.effect.target.id||a.effect.target.className))||'?'))"""
JS_GRAMMAR = r"""()=>{ const t=document.body.innerText; const m=t.match(/(^|[^\d.])1\s+(minutes|sets|reps|days|mornings|sessions|rungs|ladders)\b/gi); return m?m.map(x=>x.trim()):[]; }"""


def checkout(ref, tmp):
    if ref == '.':
        return ROOT
    d = pathlib.Path(tmp) / ref.replace('/', '_')
    subprocess.run(['git', '-C', str(ROOT), 'fetch', '-q', 'origin'], check=False)
    subprocess.run(['git', '-C', str(ROOT), 'worktree', 'add', '-q', '--detach', str(d), ref], check=True)
    return d


def run_version(app, shots, br):
    url = (app / 'index.html').as_uri()
    checks, errs, notes = {}, [], {}

    def chk(cid, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, 'could not run: ' + str(e).splitlines()[0][:120]
        checks[cid] = {'pass': bool(ok), 'detail': detail}

    def ctx_page(when, **kw):
        ctx = br.new_context(timezone_id='Europe/London', **{**PHONE, **kw})
        pg = ctx.new_page()
        pg.clock.set_fixed_time(when)
        pg.on('pageerror', lambda e: errs.append(str(e)[:160]))
        pg.on('console', lambda m: errs.append(m.text[:160]) if m.type == 'error' else None)
        pg.goto(url); pg.evaluate(SEED)
        pg.add_init_script("""new PerformanceObserver(l=>{for(const e of l.getEntries()) if(!e.hadRecentInput) window.__cls=(window.__cls||0)+e.value}).observe({type:'layout-shift', buffered:true});""")
        pg.reload(); pg.wait_for_timeout(1200)
        return ctx, pg

    def shot(pg, name):
        pg.screenshot(path=str(shots / (name + '.jpg')), type='jpeg', quality=82)

    small, broken, grammar = {}, {}, {}

    def measure(pg, screen):
        small[screen] = pg.evaluate(JS_TARGETS)
        broken[screen] = pg.evaluate(JS_BROKEN)
        grammar[screen] = pg.evaluate(JS_GRAMMAR)

    def sheet_open(pg):
        return pg.evaluate("(()=>{const w=document.getElementById('modal-wrap'); return w.classList.contains('on') && !w.classList.contains('closing')})()")

    # ---------- rehab day ----------
    ctx, pg = ctx_page(MON)
    shot(pg, '01-today'); measure(pg, 'Today')
    cls = pg.evaluate("window.__cls||0")
    chk('cls', lambda: (cls < 0.1, f'layout shift {cls:.3f} while Today loads (under 0.1 is good)'))
    pg.wait_for_timeout(9000)
    endless = pg.evaluate(JS_ENDLESS)
    chk('calm', lambda: (not endless, 'nothing loops forever after 10 s' if not endless else 'still looping after 10 s: ' + ', '.join(endless)))

    pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(900)
    shot(pg, '02-player-first'); measure(pg, 'Player')
    has_knee = pg.evaluate("(()=>{const n=curDef('knee').n; const i=steps.findIndex(s=>s.kind==='work'&&s.name===n); if(i<0) return false; stepIx=i; showStep({dir:'f'}); return true})()")
    pg.wait_for_timeout(1500)
    if has_knee: shot(pg, '03-player-knee')
    pg.evaluate("(()=>{const i=steps.findIndex(s=>s.kind==='work'&&s.mode==='time'); if(i>=0){stepIx=i; showStep({dir:'f'});}})()")
    pg.wait_for_timeout(600)
    if pg.evaluate("phase") == 'ready':
        pg.click('#p-primary')
    pg.wait_for_timeout(1500); shot(pg, '04-player-timed')

    # Back in a session
    pg.go_back(); pg.wait_for_timeout(500)
    in_app = 'index.html' in pg.url and pg.evaluate("!!document.getElementById('player')")
    if in_app:
        asked = pg.evaluate("document.getElementById('player').classList.contains('on')") and sheet_open(pg)
        chk('back-player', lambda: (asked, 'Back opened "End this session?"' if asked else 'Back did not ask before ending'))
        if not asked:
            pg.goto(url); pg.wait_for_timeout(800); pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(600)
    else:
        chk('back-player', lambda: (False, 'Back left the app mid-session'))
        pg.goto(url); pg.wait_for_timeout(800); pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(600)
    if not sheet_open(pg):
        pg.click('#p-quit'); pg.wait_for_timeout(500)
    shot(pg, '05-end-sheet'); measure(pg, 'End sheet')
    focus_in = pg.evaluate("!!(document.activeElement && document.activeElement.closest('#modal'))")
    chk('focus', lambda: (focus_in, 'focus moves into the sheet' if focus_in else 'focus stays behind the sheet'))
    pg.keyboard.press('Escape'); pg.wait_for_timeout(400)
    esc = not sheet_open(pg)
    chk('esc', lambda: (esc, 'Esc closes the sheet' if esc else 'Esc does nothing'))

    # finish sheet
    pg.evaluate("sessionStart=Date.now()-38*60000; setsDone=31; finishSession(false)")
    pg.wait_for_timeout(120)
    anim = pg.evaluate("getComputedStyle(document.getElementById('modal')).animationName")
    vals = [pg.evaluate("[...document.querySelectorAll('.fin-stats b')].map(b=>b.textContent).join(',')")]
    pg.wait_for_timeout(150); vals.append(pg.evaluate("[...document.querySelectorAll('.fin-stats b')].map(b=>b.textContent).join(',')"))
    chk('sheet-motion', lambda: (anim not in ('none', ''), f'sheet enters with "{anim}"' if anim not in ('none', '') else 'sheet appears with only a fade'))
    pg.wait_for_timeout(1200)
    final = pg.evaluate("[...document.querySelectorAll('.fin-stats b')].map(b=>b.textContent).join(',')")
    glide = vals[0] != final or vals[1] != final
    chk('glide', lambda: (glide, 'stats count up to ' + final if glide else 'stats appear at ' + final))
    shot(pg, '06-finish'); measure(pg, 'Finish sheet')
    rows = pg.locator('.fb-row[data-slot]')
    slot = pg.evaluate("document.querySelectorAll('.fb-row[data-slot]')[1].dataset.slot")
    before_lvl = pg.evaluate(f"lvl('{slot}')")
    rows.nth(1).locator('button[data-fb=up]').click()
    pg.wait_for_timeout(40)
    slides = pg.evaluate("""(()=>{const r=document.querySelectorAll('.fb-row[data-slot]')[1];
      return document.getAnimations().some(a=>a.effect&&a.effect.target&&r.contains(a.effect.target)&&a.effect.target.tagName!=='BUTTON'&&a.transitionProperty==='transform')})()""")
    chk('slide', lambda: (slides, 'one marker slides to the chosen answer' if slides else 'the old answer blinks off, the new one blinks on'))
    rows.nth(2).locator('button[data-fb=down]').click(); pg.wait_for_timeout(600)
    shot(pg, '07-finish-rated')
    # dismiss by backdrop: does it keep the ratings?
    pg.mouse.click(206, 20); pg.wait_for_timeout(700)
    after_lvl = pg.evaluate(f"lvl('{slot}')")
    pending = pg.evaluate("!!(kneeGate && kneeGate.pending)")
    kept = after_lvl == before_lvl + 1 and pending
    chk('dismiss-saves', lambda: (kept, 'tapping outside the finish sheet keeps the ratings and books the knee check' if kept
                                   else f'tapping outside threw the ratings away (rung {before_lvl} stayed {after_lvl}; knee check booked: {pending})'))
    pg.wait_for_timeout(100); shot(pg, '08-after-finish')
    if not kept:   # save properly so the undo check below tests undo, not the dismiss bug
        pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(500)
        pg.evaluate("sessionStart=Date.now()-38*60000; finishSession(false)"); pg.wait_for_timeout(900)
        pg.locator('.fb-row[data-slot]').nth(1).locator('button[data-fb=up]').click(); pg.click('#fb-close'); pg.wait_for_timeout(300)
    has_undo = pg.locator('#toast button').count() > 0
    undone = False
    if has_undo:
        lv = pg.evaluate(f"lvl('{slot}')"); pg.click('#toast button'); pg.wait_for_timeout(300); undone = pg.evaluate(f"lvl('{slot}')") == lv - 1
    chk('undo-rung', lambda: (has_undo and undone, 'Undo after a rung change puts it back' if has_undo and undone else 'no way to undo a rung change'))
    # Back on a sheet
    pg.evaluate("openDemo(defByName(curDef('hip').n))"); pg.wait_for_timeout(500)
    pg.go_back(); pg.wait_for_timeout(500)
    stay = 'index.html' in pg.url and pg.evaluate("!!document.getElementById('modal-wrap')") and not sheet_open(pg)
    chk('back-sheet', lambda: (stay, 'Back closes the sheet and stays in the app' if stay else 'Back left the app instead of closing the sheet'))
    if 'index.html' not in pg.url: pg.goto(url); pg.wait_for_timeout(800)
    for tab, name in (('plan', '09-plan'), ('library', '10-library'), ('progress', '11-progress')):
        pg.click(f'nav button[data-scr={tab}]'); pg.wait_for_timeout(700); shot(pg, name); measure(pg, tab.title())
    ctx.close()

    # ---------- rest day ----------
    ctx, pg = ctx_page(SUN)
    shot(pg, '12-rest-day')
    road = pg.locator('.road-grid').first
    if road.count():
        road.scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0,120)"); pg.wait_for_timeout(900); shot(pg, '13-road-back'); measure(pg, 'Road back')
    pg.evaluate("window.scrollTo(0,0)"); pg.wait_for_timeout(200)
    undo_rest = False
    if pg.locator('#log-rest').count():
        pg.click('#log-rest'); pg.wait_for_timeout(400); shot(pg, '14-rest-logged')
        if pg.locator('#toast button').count():
            n1 = pg.evaluate("JSON.parse(localStorage['sturdy.history']).length")
            pg.click('#toast button'); pg.wait_for_timeout(300)
            undo_rest = pg.evaluate("JSON.parse(localStorage['sturdy.history']).length") == n1 - 1
    chk('undo-rest', lambda: (undo_rest, 'Undo after "Mark rest day taken"' if undo_rest else 'a mis-tap on "Mark rest day taken" can\'t be undone'))
    ctx.close()

    # ---------- small phone (360 px) ----------
    ctx, pg = ctx_page(SUN, viewport={'width': 360, 'height': 780})
    ow = pg.evaluate("document.documentElement.scrollWidth - innerWidth")
    chk('narrow', lambda: (ow <= 0, 'nothing wider than a 360 px screen' if ow <= 0 else f'page is {ow}px wider than a 360 px screen'))
    road = pg.locator('.road-grid').first
    if road.count():
        road.scroll_into_view_if_needed(); pg.wait_for_timeout(900); shot(pg, '15-road-360'); measure(pg, 'Road back, 360 px')
    ctx.close()

    # ---------- light + reduced motion ----------
    ctx, pg = ctx_page(MON, color_scheme='light', reduced_motion='reduce')
    pg.evaluate("startSession('lowerA')"); pg.wait_for_timeout(500)
    pg.evaluate("sessionStart=Date.now()-38*60000; setsDone=31; finishSession(false)"); pg.wait_for_timeout(700)
    shot(pg, '16-finish-light-reduced')
    mark = pg.evaluate("(()=>{const c=document.querySelector('.fin-check circle'); return c? parseFloat(getComputedStyle(c).strokeDashoffset)||0 : -1})()")
    chk('reduced', lambda: (mark == 0, 'with reduced motion the finish check mark still shows' if mark == 0 else 'with reduced motion the finish check mark is never drawn'))
    ctx.close()

    # ---------- rolled-up measurements ----------
    tiny = {k: v for k, v in small.items() if v}
    n_tiny = sum(len(v) for v in tiny.values())
    chk('targets', lambda: (n_tiny == 0, 'every tap target is at least 24 px' if not n_tiny else
                            f'{n_tiny} tap targets under 24 px: ' + '; '.join(f"{k}: " + ', '.join(f"{t['label'] or '?'} {t['w']}×{t['h']}" for t in v[:3]) for k, v in tiny.items())))
    br_ = {k: v for k, v in broken.items() if v}
    chk('words', lambda: (not br_, 'no label split mid-word' if not br_ else 'labels split mid-word: ' + '; '.join(f"{k}: " + ', '.join(v[:5]) for k, v in br_.items())))
    gr = sorted({x for v in grammar.values() for x in v})
    chk('grammar', lambda: (not gr, 'counts read right ("1 minute")' if not gr else 'reads wrong: ' + ', '.join(gr)))
    uniq = sorted(set(errs))
    chk('errors', lambda: (not uniq, 'no script errors' if not uniq else f'{len(uniq)} errors: ' + ' | '.join(uniq[:3])))
    return checks


CHECKS = [  # id, floor, name, why
    ('dismiss-saves', 'Trusted', 'Closing the finish sheet keeps what you rated', 'The session is already logged; losing the ratings also skips the next-morning knee check.'),
    ('undo-rung', 'Trusted', 'Undo a rung change', 'Undo over confirm: act at once, offer a way back.'),
    ('undo-rest', 'Trusted', 'Undo "Mark rest day taken"', 'A mis-tap should cost nothing.'),
    ('back-sheet', 'Usable', 'Android Back closes a sheet', 'Their mental model: Back closes the top thing, not the app.'),
    ('back-player', 'Usable', 'Back mid-session asks first', 'No dead ends; a stray Back must not end a session.'),
    ('esc', 'Usable', 'Esc closes a sheet', 'Keyboard path.'),
    ('focus', 'Usable', 'Focus moves into an open sheet', 'Screen readers and keyboards follow what is on top.'),
    ('targets', 'Usable', 'Tap targets at least 24 px', "Fitts's law."),
    ('words', 'Usable', 'No label split mid-word', 'Short labels read in one glance (checked at 412 and 360 px).'),
    ('narrow', 'Usable', 'Fits a 360 px phone', 'Designing the extremes.'),
    ('sheet-motion', 'Delightful', 'Sheets slide in from the bottom', 'Origin-aware motion: it comes from where it lives.'),
    ('slide', 'Delightful', 'Hard / Right / Easy marker slides', 'Sliding selection: one indicator moves to the choice.'),
    ('glide', 'Delightful', 'Finish numbers count up', 'Numbers glide.'),
    ('calm', 'Delightful', 'Nothing loops forever on Today', 'Alive but calm.'),
    ('reduced', 'Craft', 'Works with reduced motion', 'Swap motion for instant changes; never lose content.'),
    ('cls', 'Craft', 'Today does not jump while loading', 'Layout stability.'),
    ('grammar', 'Craft', '"1 minute", not "1 minutes"', 'Care about what nobody sees.'),
    ('errors', 'Craft', 'No script errors', ''),
]

SCREENS = [  # file, title, what to look at
    ('01-today', 'Today, rehab day', 'First screen: is Start the obvious next step?'),
    ('02-player-first', 'Session: first exercise', ''),
    ('03-player-knee', 'Session: slow knee reps', 'Tempo pacer for 3 s down, 3 s up.'),
    ('04-player-timed', 'Session: timed hold', ''),
    ('05-end-sheet', 'End this session?', 'Here after pressing Back mid-session, if the version handles Back.'),
    ('06-finish', 'Finish sheet', 'The ending: how the session is remembered.'),
    ('07-finish-rated', 'Finish sheet, rated', 'Easy on the 2nd ladder, Hard on the 3rd.'),
    ('08-after-finish', 'After tapping outside the sheet', 'Were the ratings kept? Is there an Undo?'),
    ('09-plan', 'Plan', ''),
    ('10-library', 'Library', ''),
    ('11-progress', 'Progress', ''),
    ('12-rest-day', 'Today, rest day', ''),
    ('13-road-back', 'Road back to football', ''),
    ('14-rest-logged', 'After "Mark rest day taken"', 'Is there an Undo?'),
    ('15-road-360', 'Road back on a 360 px phone', 'Do labels break mid-word?'),
    ('16-finish-light-reduced', 'Light mode, reduced motion', 'Is the check mark there?'),
]


def dims(path):
    """width/height attributes from a JPEG header, so the page reserves space before images load."""
    d = path.read_bytes(); i = 2
    while i < len(d) - 9:
        if d[i] != 0xFF: i += 1; continue
        m = d[i + 1]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = int.from_bytes(d[i + 5:i + 7], 'big'), int.from_bytes(d[i + 7:i + 9], 'big')
            return f'width="{w}" height="{h}"'
        i += 2 + int.from_bytes(d[i + 2:i + 4], 'big')
    return ''


def page(res, labels, out):
    e = html.escape
    tot = {k: sum(c['pass'] for c in res[k].values()) for k in ('a', 'b')}
    n = len(CHECKS)
    floors = []
    for fl in ('Trusted', 'Usable', 'Delightful', 'Craft'):
        rows = ''
        for cid, f, name, why in CHECKS:
            if f != fl: continue
            a, b = res['a'][cid], res['b'][cid]
            tag = 'fixed' if b['pass'] and not a['pass'] else 'broke' if a['pass'] and not b['pass'] else ''
            rows += (f'<li class="{tag}"><div class="cn"><b>{e(name)}</b>' + (f'<small>{e(why)}</small>' if why else '') + '</div>'
                     f'<span class="m {"y" if a["pass"] else "n"}" title="{e(a["detail"])}">{"✓" if a["pass"] else "✗"}</span>'
                     f'<span class="m {"y" if b["pass"] else "n"}" title="{e(b["detail"])}">{"✓" if b["pass"] else "✗"}</span>'
                     f'<p class="d">{e(b["detail"] if b["pass"] or not a["pass"] else a["detail"])}' +
                     (f'<br><s>{e(a["detail"])}</s>' if a['detail'] != b['detail'] else '') + '</p></li>')
        floors.append(f'<h3>{fl}</h3><ul class="ck">{rows}</ul>')
    cards = ''
    for i, (f, t, note) in enumerate(SCREENS):
        ha, hb = (out / 'img' / 'a' / (f + '.jpg')).exists(), (out / 'img' / 'b' / (f + '.jpg')).exists()
        if not (ha or hb): continue
        ia = f'<img src="img/a/{f}.jpg" {dims(out / "img" / "a" / (f + ".jpg"))} alt="{e(labels[0])}: {e(t)}" loading="lazy">' if ha else '<div class="none">No such screen</div>'
        ib = f'<img src="img/b/{f}.jpg" {dims(out / "img" / "b" / (f + ".jpg"))} alt="{e(labels[1])}: {e(t)}" loading="lazy">' if hb else '<div class="none">No such screen</div>'
        cards += (f'<section class="card" id="s{i}"><header><h2>{e(t)}</h2>' + (f'<p>{e(note)}</p>' if note else '') + '</header>'
                  f'<div class="seg" role="tablist"><button data-v="a">{e(labels[0])}</button><button data-v="b" class="on">{e(labels[1])}</button><i></i></div>'
                  f'<div class="pair" data-v="b"><figure class="a"><figcaption>{e(labels[0])}</figcaption>{ia}</figure><figure class="b"><figcaption>{e(labels[1])}</figcaption>{ib}</figure></div></section>')
    when = datetime.datetime.now().strftime('%d %b %Y, %H:%M')
    doc = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sturdy UI eval</title>
<meta name="claude:search" content="A before and after comparison of a fitness app's screens at phone size, with a scorecard of interface checks. Tap a screen to flip between the two versions; on a wide screen they sit side by side.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;600;800&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--bg:light-dark(#ffe3dc,#1c1512);--card:light-dark(#fff4f0,#261d19);--ink:light-dark(#1a1817,#f3e9e4);--mut:light-dark(#6b5f5a,#b3a49c);--line:light-dark(#efc9bf,#3a2d27);--teal:light-dark(#0d7680,#4fb7c0);--claret:light-dark(#990f3d,#ff7a9c)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Libre Franklin",system-ui,sans-serif;overflow-x:clip}}
main{{max-width:1240px;margin:0 auto;padding:20px 16px 60px}}
h1{{font-weight:800;font-size:clamp(32px,6vw,52px);line-height:1.05;margin:8px 0 6px;text-wrap:balance}}
.sub{{color:var(--mut);margin:0 0 18px;text-wrap:pretty}}
.score{{display:grid;grid-template-columns:1fr auto 1fr;gap:12px;align-items:center;max-width:560px;margin:0 0 26px}}
.score div{{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:14px 16px}}
.score b{{display:block;font-size:44px;font-weight:800;line-height:1;font-variant-numeric:tabular-nums}}
.score .b b{{color:var(--teal)}} .score span{{color:var(--mut);font-size:14px}} .score em{{font-style:normal;font-size:28px;color:var(--mut)}}
.grid{{display:grid;gap:20px}} @media(min-width:900px){{.grid{{grid-template-columns:minmax(0,5fr) minmax(0,7fr);align-items:start}} .checks{{position:sticky;top:16px}}}}
.checks{{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:14px 16px}}
.checks h3{{font-size:14px;margin:14px 0 4px;color:var(--teal)}} .checks h3:first-child{{margin-top:0}}
.ck{{list-style:none;margin:0;padding:0}}
.ck li{{display:grid;grid-template-columns:minmax(0,1fr) 30px 30px;gap:2px 6px;align-items:center;padding:8px 0;border-top:1px solid var(--line)}}
.ck .cn b{{font-weight:600;font-size:15px}} .ck small{{display:block;color:var(--mut);font-size:13px;line-height:1.35}}
.m{{width:28px;height:28px;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:15px}}
.m.y{{background:color-mix(in srgb,var(--teal) 18%,transparent);color:var(--teal)}} .m.n{{background:color-mix(in srgb,var(--claret) 14%,transparent);color:var(--claret)}}
.ck li.fixed .cn b::after{{content:" fixed";color:var(--teal);font-size:13px}} .ck li.broke .cn b::after{{content:" got worse";color:var(--claret);font-size:13px}}
.d{{grid-column:1/-1;margin:0;font-size:13px;color:var(--mut);line-height:1.4}} .d s{{opacity:.75}}
.hd{{display:grid;grid-template-columns:minmax(0,1fr) 30px 30px;gap:6px;font-size:13px;color:var(--mut);font-weight:600;padding-bottom:6px}} .hd span{{text-align:center;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:20px;padding:14px;margin-bottom:18px}}
.card h2{{font-size:20px;font-weight:800;margin:0}} .card header p{{margin:2px 0 0;color:var(--mut);font-size:14px}}
.seg{{position:relative;display:grid;grid-template-columns:1fr 1fr;margin:12px 0;background:var(--bg);border:1px solid var(--line);border-radius:12px;padding:3px}}
.seg button{{position:relative;z-index:1;font:600 15px "Libre Franklin",sans-serif;color:var(--mut);background:none;border:0;min-height:40px;border-radius:9px;cursor:pointer}}
.seg button.on{{color:var(--bg)}} .seg i{{position:absolute;top:3px;bottom:3px;left:3px;width:calc(50% - 3px);border-radius:9px;background:var(--ink);transition:transform .28s cubic-bezier(.22,1,.36,1)}}
.seg:has(button[data-v=b].on) i{{transform:translateX(100%)}}
.seg button:focus-visible{{outline:2px solid var(--teal);outline-offset:2px}}
.pair{{display:grid;cursor:pointer}} .pair figure{{grid-area:1/1;margin:0;transition:opacity .18s}}
.pair[data-v=a] .b,.pair[data-v=b] .a{{opacity:0;pointer-events:none}}
figcaption{{display:none}} .pair img{{display:block;width:100%;height:auto;max-width:412px;margin:0 auto;border-radius:14px;border:1px solid var(--line)}}
.none{{display:grid;place-items:center;aspect-ratio:412/860;max-width:412px;margin:0 auto;border:1px dashed var(--line);border-radius:14px;color:var(--mut)}}
@media(min-width:760px){{.seg{{display:none}} .pair{{grid-template-columns:1fr 1fr;gap:14px;cursor:default}} .pair figure{{grid-area:auto;opacity:1!important;pointer-events:auto!important}} figcaption{{display:block;font-weight:600;font-size:14px;color:var(--mut);text-align:center;margin-bottom:6px}}}}
.how{{color:var(--mut);font-size:14px;margin-top:28px;max-width:70ch}} code{{overflow-wrap:anywhere}}
@media(prefers-reduced-motion:reduce){{*{{transition:none!important}}}}
</style></head><body><main>
<h1>Sturdy UI eval</h1>
<p class="sub">{e(labels[0])} vs {e(labels[1])}. The same script runs on both: Pixel 8 size, the same saved data, Monday 21 Dec for a rehab day and Sunday 20 Dec for a rest day. On a phone, tap a screenshot to flip between versions. Run {e(when)}.</p>
<div class="score"><div class="a"><b>{tot["a"]}<span>/{n}</span></b><span>{e(labels[0])}</span></div><em>→</em><div class="b"><b>{tot["b"]}<span>/{n}</span></b><span>{e(labels[1])}</span></div></div>
<div class="grid"><aside class="checks"><div class="hd"><span style="text-align:left">Check</span><span>{e(labels[0][:6])}</span><span>{e(labels[1][:6])}</span></div>{"".join(floors)}</aside>
<div class="screens">{cards}</div></div>
<p class="how">Re-run after any change: <code>python3 dev/visualeval.py --base origin/claude/personal-android-fitness-app-juilwq --head . --out /tmp/eval</code>. Checks are grouped by the delightful-ui floors: trusted, usable, delightful, then craft. These are automated, so they show whether something works, not how it feels in the hand. Nobody has tried these on a real phone yet.</p>
</main>
<script>{{
for(const c of document.querySelectorAll('.card')){{
  const p=c.querySelector('.pair'), bs=c.querySelectorAll('.seg button');
  const set=v=>{{p.dataset.v=v; bs.forEach(b=>b.classList.toggle('on',b.dataset.v===v));}};
  bs.forEach(b=>b.addEventListener('click',()=>set(b.dataset.v)));
  p.addEventListener('click',()=>{{ if(matchMedia('(min-width:760px)').matches) return; set(p.dataset.v==='a'?'b':'a'); }});
}}
}}</script></body></html>'''
    (out / 'index.html').write_text(doc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=LIVE); ap.add_argument('--head', default='.')
    ap.add_argument('--out', default='/tmp/sturdy-eval')
    ap.add_argument('--label-base', default='Live'); ap.add_argument('--label-head', default='This branch')
    a = ap.parse_args()
    out = pathlib.Path(a.out); shutil.rmtree(out, ignore_errors=True)
    tmp = tempfile.mkdtemp()
    res = {}
    try:
        with sync_playwright() as p:
            br = p.chromium.launch()
            for key, ref in (('a', a.base), ('b', a.head)):
                app = checkout(ref, tmp)
                shots = out / 'img' / key; shots.mkdir(parents=True, exist_ok=True)
                res[key] = run_version(app, shots, br)
            br.close()
    finally:
        for d in pathlib.Path(tmp).iterdir():
            subprocess.run(['git', '-C', str(ROOT), 'worktree', 'remove', '--force', str(d)], check=False)
    page(res, (a.label_base, a.label_head), out)
    (out / 'results.json').write_text(json.dumps(res, indent=1))
    for k, lab in (('a', a.label_base), ('b', a.label_head)):
        print(f"{lab}: {sum(c['pass'] for c in res[k].values())}/{len(CHECKS)}")
    for cid, *_ in CHECKS:
        print(f"  {cid:14} {'✓' if res['a'][cid]['pass'] else '✗'} → {'✓' if res['b'][cid]['pass'] else '✗'}  {res['b'][cid]['detail']}")
    print('page:', out / 'index.html')


if __name__ == '__main__':
    main()
