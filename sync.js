/* Sturdy inside Claude: keeps the training log in the page's own private database, where the trainer chat reads it,
   and shows what the trainer sends back. On GitHub Pages (no window.claude) this file does nothing.

   log/now       rungs, kit, benchmarks, knee state, plan in use, last answer to the trainer
   log/YYYY-MM   that month's sessions, body scores and next-morning knee checks
   coach/now     written by the trainer chat: {id, d, note, levels?, plan?}   (format: dev/TRAINER.md)

   The phone's own copy is always written first, so a dropped connection never loses a workout. */
(function(){
  if(!IN_CLAUDE) return;
  const NOW_KEYS=['levels','kit','tests','blockStart','kneeMode','kneeGate','plan','coachAck'];
  const MONTH_KEYS=['history','pain','checks'];
  let db=null, ready=false, busy=false, again=false, timer=0, tries=0, state='connecting', offer=null;
  let synced=store.get('synced', {});            // path → fingerprint of what the database last held

  /* ---- what each document should hold ---- */
  // Same value, same text, whatever order the database returns keys in.
  const canon = v => Array.isArray(v) ? '['+v.map(canon).join()+']'
    : v && typeof v==='object' ? '{'+Object.keys(v).sort().filter(k=>v[k]!==undefined).map(k=>JSON.stringify(k)+':'+canon(v[k])).join()+'}' : JSON.stringify(v);
  const print = v => { const t=canon(v); let a=5381,b=52711; for(let i=0;i<t.length;i++){ const c=t.charCodeAt(i); a=(a*33)^c; b=(b*31)^c; } return t.length+'.'+(a>>>0)+'.'+(b>>>0); };
  const core = d => { const o=Object.assign({}, d); delete o.savedAt; delete o.rungNames; return o; };
  function docs(){
    const out={'log/now':{progv:PROGRAM_VERSION, levels, kit, tests, blockStart, kneeMode, kneeGate, plan, coachAck:store.get('coachAck',null)}};
    const put=(k,list)=>list.forEach(e=>{ const p='log/'+e.d.slice(0,7); (out[p]=out[p]||{history:[],pain:[],checks:[]})[k].push(e); });
    put('history',history); put('pain',painLog); put('checks',checks);
    Object.keys(synced).forEach(p=>{ if(p!=='log/now' && !out[p]) out[p]={history:[],pain:[],checks:[]}; }); // a month emptied by Undo
    return JSON.parse(JSON.stringify(out));
  }
  const rungNames = () => Object.fromEntries(Object.keys(LADDERS).map(id=>[id, typeof levels[id]==='number' ? (lvl(id)+1)+' of '+LADDERS[id].levels.length+': '+curDef(id).n : 'not started']));

  /* ---- sending ---- */
  function setState(s){ state=s; paint(); }
  function queue(ms){ clearTimeout(timer); timer=setTimeout(push, ms); }
  async function push(){
    if(!ready) return;
    if(busy){ again=true; return; }
    busy=true;
    try{
      const all=docs();
      for(const p of Object.keys(all)){
        const f=print(all[p]); if(synced[p]===f) continue;
        setState('saving');
        await db.doc(p).set(Object.assign({}, all[p], {savedAt:new Date().toISOString()}, p==='log/now' ? {rungNames:rungNames()} : {}));
        synced[p]=f; store.set('synced', synced);
      }
      tries=0; store.set('sentAt', Date.now()); setState('saved');
    }catch(e){
      const c=e && e.code;
      setState('waiting');
      if(c!=='invalid_argument' && c!=='quota_exceeded' && c!=='not_granted') queue(Math.min(300000, 5000*Math.pow(2, tries++)));
      else setState('failed');
    }
    busy=false;
    if(again){ again=false; queue(300); }
  }
  const watched=new Set([...NOW_KEYS, ...MONTH_KEYS]);
  window.onStore = k => { if(watched.has(k)) queue(700); };
  addEventListener('online', ()=>{ tries=0; ready ? queue(0) : connect(); });
  document.addEventListener('visibilitychange', ()=>{ if(ready) queue(0); });

  /* ---- receiving the log: a new phone, or one that has been away ---- */
  const keyOf = { history:e=>[e.d,e.id,e.mins].join(), pain:e=>e.d, checks:e=>e.d };
  function union(k, mine, theirs){
    const m=new Map(); (theirs||[]).forEach(e=>m.set(keyOf[k](e), e)); mine.forEach(e=>m.set(keyOf[k](e), Object.assign({}, m.get(keyOf[k](e)), e)));
    return [...m.values()].sort((a,b)=>a.d<b.d?-1:a.d>b.d?1:0);
  }
  function takeMonth(p, d, merge){
    const mm=p.slice(4), set=(k,list)=>{ const mine=list.filter(e=>e.d.slice(0,7)===mm), rest=list.filter(e=>e.d.slice(0,7)!==mm);
      return rest.concat(merge ? union(k,mine,d[k]) : (d[k]||[])).sort((a,b)=>a.d<b.d?-1:a.d>b.d?1:0); };
    history=set('history',history); painLog=set('pain',painLog); checks=set('checks',checks);
  }
  function takeNow(d){
    levels=d.levels||{}; kit=d.kit||{}; tests=d.tests||[]; blockStart=d.blockStart||blockStart; kneeMode=d.kneeMode||null;
    kneeGate=d.kneeGate||{passes:0,pending:null,result:null}; plan=d.plan||null; usePlan(plan); store.set('coachAck', d.coachAck||null);
    if((d.progv||1)<PROGRAM_VERSION){ store.set('levels',levels); store.set('progv',d.progv||1); migrate(); }
  }
  function keep(){
    store.set('levels',levels); store.set('kit',kit); store.set('tests',tests); store.set('blockStart',blockStart); store.set('kneeMode',kneeMode); saveGate();
    store.set('plan',plan); store.set('history',history); store.set('pain',painLog); store.set('checks',checks); store.set('synced',synced);
  }
  function reconcile(rows){
    const mine=docs(), fresh=!history.length && !painLog.length;   // a new install already has starter rungs, so they don't count
    rows.forEach(([p,raw])=>{
      const d=JSON.parse(JSON.stringify(core(raw))), f=print(d);
      if(synced[p]===f) return;                                             // unchanged since we last wrote it
      const edited = !fresh && mine[p] && print(mine[p])!==synced[p] && (p==='log/now' || mine[p].history.length || mine[p].pain.length || mine[p].checks.length);
      if(p==='log/now'){ if(!edited) takeNow(d); }                           // this phone's rungs win if they moved here
      else takeMonth(p, d, !!edited);
      synced[p]=f;
    });
    keep(); render();
  }

  /* ---- messages from the trainer ---- */
  function levelsProblem(l){
    if(!l || typeof l!=='object') return 'levels';
    for(const id of Object.keys(l)){
      if(!Object.hasOwn(LADDERS,id)) return 'no ladder called '+id;
      if(!whole(l[id],0,LADDERS[id].levels.length-1)) return id+' has '+LADDERS[id].levels.length+' rungs';
    }
    const knee = 'knee' in l ? l.knee : lvl('knee');
    if('toe' in l && l.toe>=TOE_SPRING && knee<KNEE_SPRING) return 'springy toe rungs wait for the knee';
    return '';
  }
  function offerProblem(o){
    if(!clean(o.note,1500)) return 'note is not plain text';
    return (o.levels!==undefined && levelsProblem(o.levels)) || (o.plan!==undefined && o.plan!==null && planProblem(o.plan)) || '';
  }
  function changes(o){
    const out=[];
    Object.keys(o.levels||{}).forEach(id=>{ if(o.levels[id]!==lvl(id) || typeof levels[id]!=='number') out.push(LADDERS[id].name+': '+rungDef(id,o.levels[id]).n+' (rung '+(o.levels[id]+1)+')'); });
    if(o.plan===null && plan) out.push('Back to Sturdy’s built-in week');
    else if(o.plan){
      const t=id=>((o.plan.sessions||{})[id]||SESSIONS[id]).title;
      if(o.plan.week) o.plan.week.forEach((id,i)=>{ if(id!==WEEK[i] || (o.plan.sessions||{})[id]) out.push(DAYNAMES[i]+': '+t(id)); });
      else Object.keys(o.plan.sessions||{}).forEach(id=>out.push('New session: '+t(id)));
    }
    return out;
  }
  function ack(did, why){ store.set('coachAck', Object.assign({id:offer.id, did, d:todayISO()}, why?{why}:{})); }
  function onCoach(d){
    offer = d && d.id ? d : null;
    const a=store.get('coachAck',null);
    if(offer && !(a && a.id===offer.id)){ const bad=offerProblem(offer); if(bad) ack('problem', bad); } // tell the chat, don't bother James
    paint();
  }
  function apply(){
    const snap=JSON.stringify({levels, plan}), from=store.get('coachAck',null);
    if(offer.levels){ Object.assign(levels, offer.levels); if('knee' in offer.levels){ kneeGate={passes:0,pending:null,result:null}; saveGate(); } store.set('levels',levels); }
    if(offer.plan!==undefined){ plan=offer.plan; usePlan(plan); store.set('plan',plan); }
    ack('used'); render(); paint(); buzz(10);
    toast('Plan updated', {act:'Undo', onAct:()=>{ const o=JSON.parse(snap); levels=o.levels; plan=o.plan; usePlan(plan); store.set('levels',levels); store.set('plan',plan); store.set('coachAck',from); render(); paint(); }});
  }

  /* ---- what James sees ---- */
  function paint(){
    const c=$('#coach-card'), a=store.get('coachAck',null), none=!history.length;
    const when={connecting:'Connecting to your trainer chat…', saving:'Sending to your trainer chat…', saved:'Your trainer chat is up to date.',
      waiting:'Saved on this phone. It goes to your trainer chat when the connection is back.', failed:'Saved on this phone, but it can’t reach your trainer chat. Tell Claude in the chat.'}[state];
    $('#data-note').textContent = when+' Only you and Claude in your own chats can see it.';
    const why=$('#plan-why'); if(why){ if(!why.dataset.base) why.dataset.base=why.innerHTML; if(plan&&plan.why) why.textContent=plan.why; else why.innerHTML=why.dataset.base; }
    if(ready && none){
      c.hidden=false;
      if(c.dataset.k==='first') return;
      c.dataset.k='first';
      c.innerHTML='<div class="eyebrow">First time here</div><p>Bring your log over from the old Sturdy, so nothing is lost.</p>'+
        '<ul><li>In the old Sturdy: Progress, then Save backup.</li><li>Here: choose that file.</li></ul>'+
        '<div class="row-btns"><button class="big-btn" id="cc-file">Choose the backup</button></div>';
      $('#cc-file').addEventListener('click', ()=>$('#btn-import').click());
      return;
    }
    const open = offer && !(a && a.id===offer.id);
    c.hidden=!open; if(!open){ c.dataset.k=''; return; }
    if(c.dataset.k===offer.id) return;
    c.dataset.k=offer.id;
    const list=changes(offer);
    c.innerHTML='<div class="eyebrow">From your trainer</div><p></p>'+(list.length?'<ul>'+list.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>':'')+
      '<div class="row-btns">'+(list.length?'<button class="big-btn" id="cc-yes">Use this</button><button class="ghost-btn" id="cc-no">Not now</button>':'<button class="ghost-btn" id="cc-ok">Got it</button>')+'</div>';
    c.querySelector('p').textContent=offer.note;
    const on=(id,f)=>{ const b=$('#'+id); if(b) b.addEventListener('click', f); };
    on('cc-yes', apply); on('cc-no', ()=>{ ack('skipped'); paint(); }); on('cc-ok', ()=>{ ack('read'); paint(); });
  }
  const base=render; render=function(){ base(); paint(); };

  /* ---- connect ---- */
  let connecting=false;
  async function connect(){
    if(connecting || ready) return; connecting=true;
    try{
      db = db || await window.claude.use('db');
      if(!db){ setState('failed'); return; }
      const snap=await db.collection('log').get();
      if(snap.metadata && snap.metadata.fromCache) throw {code:'unavailable'}; // not confirmed: never treat as "nothing stored"
      // not in the middle of a workout: wait for it to end before touching rungs
      while($('#player').classList.contains('on')) await new Promise(r=>setTimeout(r,2000));
      reconcile(snap.docs.map(d=>['log/'+d.id, d.data()]));
      ready=true; setState('saved');
      if(history.length || snap.docs.length) queue(0);
      db.doc('coach/now').onSnapshot(s=>{ if(s.exists) onCoach(JSON.parse(JSON.stringify(s.data()))); else onCoach(null); }, ()=>{});
    }catch(e){ setState('waiting'); setTimeout(connect, Math.min(300000, 5000*Math.pow(2, tries++))); }
    finally{ connecting=false; }
  }
  paint(); connect();
})();
