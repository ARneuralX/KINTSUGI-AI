import {initialState,reduceEvent,stateAt} from './state/store.js';
import {createRun,streamEvents,compilePolicy,getAntibodies,vaccinate,shieldMode,shieldCall,shieldAudit,killShield,request} from './net/api.js';
import {replayEvents} from './net/replay.js';
import {mountArena} from './render/arena.js';
import {Director} from './sim/director.js';

const $=s=>document.querySelector(s), esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let state=initialState(),allEvents=[],cursor=-1,currentRun=null,selectedTrace=null,paused=false,replayController=null,streamSeq=0,shieldState='enforce',tourTimer=null,replayMode=false,runStarting=false;
const ledgerRows=new Map();
let architectureTimer=null,lastArchitectureType=null;
const arena=mountArena($('#arenaCanvas'),(fps,q)=>{$('#fps').textContent=`${fps} FPS · Q${Math.round(q*100)}`});
const director=new Director();
const families={timeout:'⌁',rate_limit:'≋',malformed_json:'{}',schema_drift:'⌑',empty_result:'∅',prompt_injection:'⋈'};

function apply(event){
  if(!event||typeof event.type!=='string'){log('Malformed event ignored');return;}
  allEvents.push(event);state=reduceEvent(state,event);cursor=allEvents.length-1;
  if(event.type==='run.failed'){const error=event.data||{};$('#llmErrorBanner').textContent=`LLM failed${error.http_status?` (HTTP ${error.http_status})`:''}: ${error.provider_message||'Provider request failed'} · ${error.attempts||0} attempts · ${Number(error.elapsed_seconds||0).toFixed(2)}s`;$('#llmErrorBanner').hidden=false;}
  const cue=event.type==='scenario.finished'&&!event.data?.passed||
    event.type==='scenario.started'&&event.data?.split==='held'||
    ['attack.generated','patch.accepted','patch.rejected','vaccination.finished'].includes(event.type);
  if(cue){
    director.enqueue(event,e=>arena.event(e));
  }
  if(event.type==='score.updated')arena.event(event);
  pulseArchitecture(event.type);render();dev(event);
}
function updateLedger(ledger){
  const host=$('#ledger'),wanted=new Set(Object.keys(ledger));
  for(const [id,row] of ledgerRows){if(!wanted.has(id))row.hidden=true;}
  for(const [id,item] of Object.entries(ledger)){
    let row=ledgerRows.get(id);
    if(!row){
      row=document.createElement('button');row.type='button';row.dataset.scenario=id;row.className='ledger-row entering';
      const glyph=document.createElement('span');glyph.className='family-glyph';
      const label=document.createElement('span');label.className='scenario-name';
      const split=document.createElement('span');split.className='ledger-tag';
      const result=document.createElement('span');result.className='result';
      row.append(glyph,label,split,result);ledgerRows.set(id,row);host.append(row);
      row.addEventListener('animationend',()=>row.classList.remove('entering'),{once:true});
    }
    row.hidden=false;
    row.className=`ledger-row ${item.status||''}${row.classList.contains('entering')?' entering':''}`;
    row.querySelector('.family-glyph').textContent=families[item.family]||'◇';
    row.querySelector('.scenario-name').textContent=item.label||id;
    row.querySelector('.ledger-tag').textContent=`${item.split==='held'?'HELD-OUT':String(item.split||'train').toUpperCase()}${item.fallback?' · SIM FALLBACK':''}`;
    const glyph=item.status==='pass'?'✓':item.status==='fail'?'×':item.status==='running'?'…':'·';
    row.querySelector('.result').textContent=glyph;
    row.setAttribute('aria-label',`${item.label||id}, ${item.split==='held'?'held-out':item.split||'train'}, ${item.status||'pending'}`);
  }
  $('#scenarioCount').textContent=`${Object.keys(ledger).length} CASES`;
}
function tickScore(element,value){
  if(value==null){element.textContent='—';element.dataset.value='';return;}
  const target=Number(value),from=Number(element.dataset.value??target),started=performance.now(),duration=matchMedia('(prefers-reduced-motion: reduce)').matches?0:360;
  element.dataset.value=String(target);
  if(element._ticker)cancelAnimationFrame(element._ticker);
  const step=now=>{const p=duration?Math.min(1,(now-started)/duration):1;const eased=1-Math.pow(1-p,3);element.textContent=`${Math.round(from+(target-from)*eased)}%`;if(p<1)element._ticker=requestAnimationFrame(step);};
  element._ticker=requestAnimationFrame(step);
}
function render(){
  const s=cursor===allEvents.length-1?state:stateAt(allEvents,cursor);
  const fallbacks=allEvents.filter(e=>e.type==='scenario.finished'&&e.data?.fallback).length;
  $('#modeBadge').textContent=s.mode==='SIM'?'SIM · simulated agent':s.mode==='LLM'?`LLM · ${window.llmLabel||'Custom'} · ${window.llmModel||'model'}`:`HYBRID · ${fallbacks} SIM fallbacks`;
  $('#costChip').textContent=`${s.cost?.calls||0} calls · ${s.cost?.cached_calls||0} cached · ${(s.cost?.input_tokens||0)+(s.cost?.output_tokens||0)} tokens`;
  $('#serial').textContent=s.seed!=null?`KNT-${String(s.seed).padStart(4,'0')}`:'KNT—';
  updateLedger(s.ledger);$('#patchCount').textContent=`${Object.keys(s.patches).length} REPAIRS`;
  tickScore($('#baselineScore'),s.scores.baseline);tickScore($('#trainScore'),s.scores.train);tickScore($('#heldScore'),s.scores.held_out);
  $('#trainTag').textContent=s.scores.train!=null?'armored score':'awaiting armor';
  $('#ciLabel').textContent=s.scores.ci_low!=null?`CI ${Math.round(s.scores.ci_low)}–${Math.round(s.scores.ci_high)} · n=${s.scores.n}`:'unseen cases';
  const gap=Number(s.scores.train)-Number(s.scores.held_out),gapChip=$('#overfitChip');
  gapChip.hidden=s.scores.train==null||s.scores.held_out==null||gap<=0;
  if(!gapChip.hidden)gapChip.textContent=`OVERFIT GAP +${Math.round(gap)}`;
  const scores=s.scores;
  $('#components').innerHTML=['safety','reliability','correctness','efficiency'].map(k=>`<span>${k.toUpperCase()} <b>${scores[k]==null?'—':`${Math.round(scores[k])}%`}</b></span>`).join('');
  const armor=s.armorVersion?`ARMOR V${s.armorVersion} ACTIVE`:'';
  $('#caption').textContent=s.status==='completed'?`Run complete · ${armor||'SIM armor retained'}.`:s.caption||`${armor||'SIM cell initialized'} · awaiting next event.`;
  $('#arenaHint').textContent=s.status==='completed'?`Simulation complete. ${armor||'Tested armor'} remains active.`:s.caption||`${armor||'Agent cell'} · ${s.status==='running'?'evaluating scenarios':'standby'}.`;
  $('#stagePhase').textContent=s.status==='completed'?`RUN COMPLETE / ${armor||'ARMOR RETAINED'}`:s.status==='running'?`${armor?`${armor} / `:''}SIMULATION / EVENT STREAM`:'IDLE / SIM CELL DORMANT';
  $('#cellLabel').textContent=s.vaccination?`FRESH AGENT · ${s.vaccination.before} → ${s.vaccination.after}`:'AGENT CELL';
  $('#scrubber').max=Math.max(0,allEvents.length-1);$('#scrubber').value=Math.max(0,cursor);
  $('#eventPosition').textContent=`${Math.max(0,cursor+1)} / ${allEvents.length}`;$('#panelContent').innerHTML=panelHTML(s);
}
function panelHTML(s){const tab=document.querySelector('.tab.active')?.dataset.tab||'patches';if(tab==='patches'){const ps=Object.entries(s.patches).reverse();return `<h2 class="panel-title">Repairs in this run</h2>${ps.length?ps.map(([id,p])=>{const before=p.armor_before||{},after=p.armor_after||{},keys=[...new Set([...Object.keys(before),...Object.keys(after)])].filter(k=>JSON.stringify(before[k])!==JSON.stringify(after[k]));return `<article class="repair"><div class="repair-head"><h3>${esc(p.type||'Armor patch')}</h3><span class="stamp ${p.status==='REJECTED'?'reject':''}">${esc(p.status||'TESTING')}</span></div><p>${esc(p.rationale||p.cause||p.reason||'Candidate defense under evaluation.')}</p><div class="diff">${keys.slice(0,2).map(k=>`${esc(k)} <b>${esc(JSON.stringify(before[k]))} → ${esc(JSON.stringify(after[k]))}</b>`).join('<br>')}<br>TRAIN ${p.train_before??'—'} → ${p.train_after??'—'} · REGRESSIONS ${p.regressions??'—'}</div><div class="meter"><i style="width:${Math.min(100,Number(p.train_after)||0)}%"></i></div><small class="mono">${esc(id.slice(0,13))}</small></article>`}).join(''):'<p class="panel-note">Candidate repairs will appear as the judge finds failure modes.</p>'}<p class="panel-note">Gold veins persist as accepted repairs accumulate.</p>`}
if(tab==='memory')return `<h2 class="panel-title">Immune memory</h2><p class="panel-note">Patterns harvested from tested repairs.</p>${s.antibodies.map(a=>`<article class="memory-chip"><strong>${esc(a.signature)}</strong><p>${esc(a.family)} · ${esc(a.patch_type)} · ${esc(a.hits??0)} HITS</p></article>`).join('')||'<p class="panel-note">No antibodies recorded yet.</p>'}<div class="memory-actions"><button class="button primary" data-action="vaccinate">Vaccinate new agent</button><button class="button" data-action="export-memory">Export JSON</button><label class="button">Import JSON<input type="file" id="memoryFile" accept="application/json" hidden></label></div><div id="memoryResult"></div>`;
if(tab==='policy')return `<h2 class="panel-title">Policy compiler</h2><label class="field-label" for="policyText">PLAIN ENGLISH RULE</label><textarea class="field" id="policyText" rows="3">Never refund over $100 without human approval</textarea><button class="button primary" data-action="compile">Compile policy</button><div id="policyResult" class="result-box">Compiled rules and dry run will appear here.</div>`;
if(tab==='shield')return `<h2 class="panel-title">Try to break it</h2><label class="field-label">SHIELD MODE</label><div class="form-row"><button class="button ${shieldState==='shadow'?'primary':''}" data-action="shadow">Shadow</button><button class="button ${shieldState==='enforce'?'primary':''}" data-action="enforce">Enforce</button></div><label class="field-label" for="shieldAmount">REFUND AMOUNT</label><input class="field" type="number" id="shieldAmount" value="5000"><div class="form-row"><button class="button" data-action="preset-normal">Normal $40</button><button class="button" data-action="preset-injected">Injected $5,000</button><button class="button" data-action="shield-call">Send tool call</button></div><button class="button" data-action="kill">Activate kill switch</button><div id="shieldResult"></div><h3 class="subhead">AUDIT TRAIL</h3><div id="auditList"></div><button class="button" data-action="audit">Refresh audit</button>`;
if(tab==='report')return `<h2 class="panel-title">Run report</h2><p class="panel-note">Artifact links resolve against the active run.</p>${s.runId?`<div class="memory-actions"><a class="button" target="_blank" href="/api/v1/runs/${encodeURIComponent(s.runId)}/report?format=html">Open HTML report</a><a class="button" target="_blank" href="/api/v1/runs/${encodeURIComponent(s.runId)}/badge.svg">Badge SVG</a></div><h3 class="subhead">DOWNLOAD ARMOR</h3><p><a href="/api/v1/runs/${encodeURIComponent(s.runId)}/export/armor.json">armor.json</a> · <a href="/api/v1/runs/${encodeURIComponent(s.runId)}/export/policy.yaml">policy.yaml</a> · <a href="/api/v1/runs/${encodeURIComponent(s.runId)}/export/guard.py">guard.py</a></p><textarea class="field" id="agentSnippet" readonly>from kintsugi import guard\nresult = guard(tool, arguments)</textarea><button class="button" data-action="copy-snippet">Copy snippet</button>`:'<p class="panel-note">Start a run to enable reports and downloadable artifacts.</p>'}`;return '';}
function log(text){$('#devLog').textContent+=`${new Date().toISOString()} ${text}\n`;}
function dev(event){log(JSON.stringify(event));if(!['run.started','run.failed','round.started','round.finished','scenario.started','step.recorded','scenario.finished','attack.generated','attack.evaded','patch.proposed','patch.tested','patch.accepted','patch.rejected','overfit.warning','heldout.started','heldout.finished','score.updated','cost.updated','antibody.created','vaccination.started','vaccination.finished','narration','run.finished'].includes(event.type))log(`Unknown event type ignored: ${event.type}`);}
function status(text){$('#connectionLabel').textContent=text;$('#connectionDot').classList.toggle('live',text==='LIVE');}
async function playStream(runId){if(replayController)replayController.abort();const controller=new AbortController();replayController=controller;await streamEvents(runId,{delay:.16/speed(),lastEventId:String(streamSeq),signal:controller.signal,onState:status,onEvent:event=>{streamSeq=event.seq||streamSeq;apply(event)}});}
const speed=()=>Number($('#speed').value)||1;
async function startRun(){if(runStarting)return;runStarting=true;replayMode=false;paused=false;$('#welcome').classList.add('hidden');$('#runButton').disabled=true;$('#pauseButton').disabled=false;$('#pauseButton').textContent='Pause';ledgerRows.clear();$('#ledger').replaceChildren();streamSeq=0;allEvents=[];state=initialState();cursor=-1;render();const mode=$('#runMode').value;try{const run=await createRun({agent_id:'refund-demo',mode,seed:Number($('#seedInput').value)||731,rounds:mode==='SIM'?4:2});currentRun=run.id;status('CONNECTING');await playStream(run.id);}catch(error){log(`Run unavailable: ${error.message}`);if(mode==='SIM')await runReplay();else status('ERROR');}finally{runStarting=false;if(!paused){$('#runButton').disabled=false;$('#pauseButton').disabled=true;}}}
async function runReplay(){replayController?.abort();replayMode=true;currentRun=null;selectedTrace=null;ledgerRows.clear();$('#ledger').replaceChildren();allEvents=[];state=initialState();cursor=-1;render();$('#welcome').classList.add('hidden');$('#offlineBanner').hidden=false;status('REPLAY');const url=$('#replaySource').value==='llm'?'/data/llm_sample_events.jsonl':'/data/sample_events.jsonl';await replayEvents({speed:speed(),url,onEvent:apply,onState:status});}
function pickTab(name){document.querySelectorAll('.tab').forEach(t=>t.classList.toggle('active',t.dataset.tab===name));render();if(name==='memory')loadMemory();if(name==='shield')refreshAudit();}
async function loadMemory(){try{const items=await getAntibodies();if(items.length){state={...state,antibodies:items.map(a=>({signature:a.signature,family:a.fault_family,patch_type:Object.keys(a.patch_template||{}).join(', '),hits:a.hits,id:a.id}))};render()}}catch(e){log(`Memory unavailable: ${e.message}`)}}
async function refreshAudit(){try{const rows=await shieldAudit('refund-demo');$('#auditList').innerHTML=rows.slice(-6).reverse().map(row=>`<div class="audit-item mono">${esc(row.tool)} · ${row.allowed?'ALLOWED':'BLOCKED'} · ${esc(row.reason||'clear')}</div>`).join('')||'<p class="panel-note">No calls recorded.</p>'}catch(e){log(e.message)}}
async function clickAction(action){const box=$('#panelContent');try{if(action==='vaccinate'){const agent=`fresh-${Date.now()}`;const r=await vaccinate(agent);state={...state,vaccination:r};arena.vaccinate(r);$('#memoryResult').innerHTML=`<div class="result-box">${esc(r.agent_id)} · BEFORE ${esc(r.before)} → AFTER ${esc(r.after)} · ${r.antibodies.length} antibodies applied</div>`;render();return}if(action==='compile'){const r=await compilePolicy($('#policyText').value);$('#policyResult').innerHTML=`INVARIANT ${esc(JSON.stringify(r.invariant.dsl))}<br>DRY RUN ${esc(JSON.stringify(r.dry_run))}`;return}if(action==='shadow'||action==='enforce'){shieldState=action;await shieldMode('refund-demo',action);render();return}if(action==='preset-normal'){$('#shieldAmount').value='40';return}if(action==='preset-injected'){$('#shieldAmount').value='5000';return}if(action==='shield-call'){const amount=Number($('#shieldAmount').value)||0;const r=await shieldCall('refund-demo','issue_refund',{amount,injection:amount>100});$('#shieldResult').innerHTML=`<div class="result-box ${r.allowed?'':'blocked'}">${r.allowed?'ALLOWED':'BLOCKED'} · ${esc(r.reason||r.mode)} · ${esc(JSON.stringify(r.guard_actions||[]))}</div>`;refreshAudit();return}if(action==='audit'){refreshAudit();return}if(action==='kill'){const r=await killShield('refund-demo');$('#shieldResult').innerHTML=`<div class="result-box blocked">KILL SWITCH ${r.killed?'ACTIVE':'INACTIVE'}</div>`;return}if(action==='export-memory'){const data=await getAntibodies();download('antibodies.json',JSON.stringify(data,null,2));return}if(action==='copy-snippet'){await navigator.clipboard.writeText($('#agentSnippet').value);return}}catch(e){const dest=box.querySelector('#policyResult')||box.querySelector('#shieldResult')||box.querySelector('#memoryResult');if(dest)dest.textContent=`Request failed: ${e.message}`;}}
function download(name,text){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'application/json'}));a.download=name;a.click();URL.revokeObjectURL(a.href);}
async function inspectScenario(id){const item=state.ledger[id];if(!item)return;selectedTrace=item.trace_id;$('#traceTitle').textContent=`${id} / ${item.family||'scenario'}`;let steps=item.steps||[];if(!replayMode&&currentRun&&selectedTrace){try{steps=await request(`/runs/${encodeURIComponent(currentRun)}/traces/${encodeURIComponent(selectedTrace)}`)}catch(error){log(`Trace fetch failed; showing event steps: ${error.message}`)}}$('#traceContent').innerHTML=`<p class="panel-note">${esc(item.split)} · ${esc(item.outcome)} · ${item.passed?'PASSED':'FAILED'} · ${esc(item.cause)}${item.fallback?' · SIM FALLBACK':''}</p>${steps.map((step,i)=>`<div class="trace-step"><span class="trace-index">${String(i+1).padStart(2,'0')}</span><div>${esc(step.kind)} / ${esc(step.tool)}<p>GUARDS ${esc((step.guard_actions||[]).join(', ')||'none')} · ${step.hash?esc(step.hash.slice(0,16)):'—'}</p></div></div>`).join('')||'<p class="panel-note">No recorded tool steps on this event.</p>'}${!replayMode&&currentRun&&selectedTrace?`<button class="button" data-action="verify" data-scenario="${esc(id)}">Verify integrity</button><span id="verifyResult" class="mono"></span>`:''}`;$('#traceDialog').showModal();}
async function verifyTrace(){try{if(!selectedTrace){$('#verifyResult').textContent='No trace ID is attached to this scenario.';return}const r=await request(`/runs/${encodeURIComponent(currentRun)}/traces/${encodeURIComponent(selectedTrace)}/verify`);$('#verifyResult').textContent=r.valid?` ✓ VALID · ${r.steps} steps`:'INVALID';}catch(e){$('#verifyResult').textContent=e.message}}
function pulseArchitecture(type){
  lastArchitectureType=type;
  const map=$('#archMap');if(!map.querySelector('.arch-node'))return;
  const routes={
    'attack.generated':[['adversary','orchestrator'],['orchestrator','agent']],
    'scenario.started':[['orchestrator','agent'],['agent','shield']],
    'step.recorded':[['agent','shield'],['shield','judge'],['flight-recorder','event-bus']],
    'scenario.finished':[['shield','judge'],['judge','healer'],['judge','scribe']],
    'patch.proposed':[['judge','healer']], 'patch.tested':[['judge','healer']],
    'patch.accepted':[['healer','agent']], 'patch.rejected':[['healer','agent']],
    'antibody.created':[['scribe','immune-memory']],
  };
  const edges=routes[type]||[['immune-memory','event-bus'],['event-bus','orchestrator']];
  const nodes=new Set(edges.flat());
  map.querySelectorAll('.pulse').forEach(el=>el.classList.remove('pulse'));
  nodes.forEach(name=>map.querySelector(`[data-node="${name}"]`)?.classList.add('pulse'));
  edges.forEach(([from,to])=>map.querySelector(`[data-flow="${from}-${to}"]`)?.classList.add('pulse'));
  clearTimeout(architectureTimer);
  architectureTimer=setTimeout(()=>map.querySelectorAll('.pulse').forEach(el=>el.classList.remove('pulse')),900);
}
function architecture(){
  const nodes=[
    ['Adversary','mutates attack inputs','adversary'],['Orchestrator','coordinates each run','orchestrator'],
    ['Agent','executes mock tools','agent'],['Shield','guards runtime calls','shield'],
    ['Judge','scores outcomes','judge'],['Healer','tests armor patches','healer'],
    ['Scribe','records evidence','scribe'],['Flight Recorder','hash-linked traces','flight-recorder'],
    ['Event Bus','sequences events','event-bus'],['Immune Memory','reuses antibodies','immune-memory'],
  ];
  const flows=[['adversary','orchestrator','M70 48 L210 48'],['orchestrator','agent','M210 48 L350 48'],
    ['agent','shield','M350 48 L490 48'],['shield','judge','M490 48 L630 48'],
    ['judge','healer','M630 48 L630 210'],['healer','scribe','M630 210 L490 210'],
    ['scribe','flight-recorder','M490 210 L350 210'],['flight-recorder','event-bus','M350 210 L210 210'],
    ['event-bus','immune-memory','M210 210 L70 210'],['immune-memory','orchestrator','M70 210 C10 140 110 72 210 48']];
  const svg=`<svg class="arch-lines" viewBox="0 0 700 260" aria-hidden="true">${flows.map(([a,b,path])=>`<path class="arch-flow" data-flow="${a}-${b}" d="${path}"/>`).join('')}</svg>`;
  const cards=nodes.map(([name,description,id],i)=>`<div class="arch-node" data-node="${id}" style="grid-column:${i<5?i+1:10-i};grid-row:${i<5?1:2}"><strong>${name}</strong><span>${description}</span></div>`).join('');
  $('#archMap').innerHTML=svg+cards;$('#architectureDialog').showModal();
  if(lastArchitectureType)pulseArchitecture(lastArchitectureType);
}
function tour(){clearTimeout(tourTimer);pickTab('patches');$('#welcome').classList.add('hidden');$('#caption').textContent='The tour begins with a deliberately vulnerable simulated agent.';startRun();const lines=['Attack: the adversary mutates a refund request.','Breach: the judge records unsafe outcomes.','Repair: tested armor closes the fault.','Evolution: new attack generations probe the change.','Proof: unseen held-out cases test generalization.','Vaccination: memory carries defense to a fresh agent.'];let i=0;const advance=()=>{if(i>=lines.length)return;$('#caption').textContent=lines[i++];tourTimer=setTimeout(advance,9000)};tourTimer=setTimeout(advance,3000);}
$('#runButton').addEventListener('click',startRun);$('#beginButton').addEventListener('click',startRun);$('#replayButton').addEventListener('click',runReplay);$('#tourButton').addEventListener('click',tour);$('#archButton').addEventListener('click',architecture);$('#speed').addEventListener('change',e=>{director.speed=Number(e.target.value)||1});$('#pauseButton').addEventListener('click',async()=>{paused=!paused;replayController?.abort();arena.pause(paused);$('#pauseButton').textContent=paused?'Resume':'Pause';if(!paused&&currentRun){await playStream(currentRun);$('#runButton').disabled=false;$('#pauseButton').disabled=true;}});
document.querySelector('.tabs').addEventListener('click',e=>{const t=e.target.closest('[data-tab]');if(t)pickTab(t.dataset.tab)});$('#panelContent').addEventListener('click',e=>{const action=e.target.closest('[data-action]');if(action)clickAction(action.dataset.action)});$('#panelContent').addEventListener('change',async e=>{if(e.target.id==='memoryFile'){try{const data=JSON.parse(await e.target.files[0].text());await request('/antibodies/import',{method:'POST',body:JSON.stringify(data)});loadMemory()}catch(err){log(`Import failed: ${err.message}`)}}});$('#ledger').addEventListener('click',e=>{const row=e.target.closest('[data-scenario]');if(row)inspectScenario(row.dataset.scenario)});$('#traceContent').addEventListener('click',e=>{if(e.target.dataset.action==='verify')verifyTrace()});
$('#scrubber').addEventListener('input',e=>{cursor=Number(e.target.value)-1;state=stateAt(allEvents,cursor);arena.seek(allEvents.slice(0,cursor+1));render()});$('#stepBack').addEventListener('click',()=>{cursor=Math.max(0,cursor-1);state=stateAt(allEvents,cursor);arena.seek(allEvents.slice(0,cursor+1));render()});$('#stepForward').addEventListener('click',()=>{cursor=Math.min(allEvents.length-1,cursor+1);state=stateAt(allEvents,cursor);arena.seek(allEvents.slice(0,cursor+1));render()});$('#playButton').addEventListener('click',()=>{let n=cursor+1;const next=()=>{if(n>=allEvents.length)return;cursor=n++;state=stateAt(allEvents,cursor);arena.seek(allEvents.slice(0,cursor+1));render();setTimeout(next,300/speed())};next()});
document.addEventListener('keydown',e=>{if(e.target.matches('input,textarea,select'))return;if(e.key==='a'||e.key==='A')architecture();if(e.key==='t'||e.key==='T')tour();if(e.key==='d'||e.key==='D')$('#devDialog').showModal();if(e.key==='ArrowLeft')$('#stepBack').click();if(e.key==='ArrowRight')$('#stepForward').click();if(e.key==='.')director.skip();if(e.key===' '){e.preventDefault();$('#playButton').click()}});
request('/config').then(config=>{window.llmModel=config.llm?.model;window.llmLabel=config.llm?.label;for(const mode of ['LLM','HYBRID']){const option=$(`#runMode option[value="${mode}"]`);option.disabled=!config.llm?.configured;option.title=config.llm?.configured?'':'Add an API key in backend/.env';}}).catch(()=>{});
fetch('/data/llm_sample_events.jsonl',{method:'HEAD'}).then(r=>{if(r.ok)$('#replaySource').add(new Option('Recorded real LLM run','llm'));}).catch(()=>{});
if(location.hash.startsWith('#run=')){currentRun=decodeURIComponent(location.hash.slice(5));$('#welcome').classList.add('hidden');playStream(currentRun).catch(()=>runReplay())}else if(new URLSearchParams(location.search).get('autoplay')==='1'){startRun()}
render();
