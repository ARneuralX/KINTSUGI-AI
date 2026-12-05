/** Apply one event without mutating the prior snapshot. */
export function reduceEvent(state, event) {
  if (!event || typeof event !== 'object' || typeof event.type !== 'string') return state;
  const next = {...state, events:[...state.events, event], mode:event.mode || state.mode};
  const d = event.data && typeof event.data === 'object' ? event.data : {};
  switch(event.type) {
    case 'run.started': return {...next, runId:event.run_id || state.runId, seed:d.seed ?? state.seed, status:'running'};
    case 'scenario.started': return {...next, ledger:{...state.ledger,[d.scenario_id]:{...d,status:'running',steps:[]}}};
    case 'step.recorded': {
      const item = state.ledger[d.scenario_id] || {scenario_id:d.scenario_id,status:'running',steps:[]};
      return {...next, ledger:{...state.ledger,[d.scenario_id]:{...item,steps:[...(item.steps||[]),d]}}};
    }
    case 'scenario.finished': return {...next, ledger:{...state.ledger,[d.scenario_id]:{...(state.ledger[d.scenario_id]||{}),...d,status:d.passed?'pass':'fail'}}};
    case 'patch.proposed': return {...next, patches:{...state.patches,[d.patch_id]:{...d,status:'TESTING'}}};
    case 'patch.tested': return {...next, patches:{...state.patches,[d.patch_id]:{...(state.patches[d.patch_id]||{}),...d}}};
    case 'patch.accepted': case 'patch.rejected': {
      const patch={...(state.patches[d.patch_id]||{}),status:event.type==='patch.accepted'?'ACCEPTED':'REJECTED',reason:d.reason};
      return {...next,armorVersion:event.type==='patch.accepted'?(patch.armor_after?.version??state.armorVersion):state.armorVersion,patches:{...state.patches,[d.patch_id]:patch}};
    }
    case 'antibody.created': return {...next, antibodies:[...state.antibodies,d]};
    case 'score.updated': return {...next, scores:{...state.scores,...d}};
    case 'cost.updated': return {...next, cost:{...state.cost,...d}};
    case 'overfit.warning': return {...next, overfit:d};
    case 'heldout.finished': return {...next, scores:{...state.scores,held_out:d.score,ci_low:d.ci_low,ci_high:d.ci_high,n:d.n}};
    case 'narration': return {...next, caption:String(d.text||'')};
    case 'vaccination.finished': return {...next, vaccination:d};
    case 'run.finished': return {...next,status:d.status||'completed'};
    default: return next;
  }
}
/** Empty immutable state used for every replay rebuild. */
export function initialState(){return {events:[],ledger:{},patches:{},antibodies:[],scores:{},cost:{},mode:'SIM',runId:null,seed:null,status:'idle',caption:'',vaccination:null,armorVersion:null,overfit:null};}
/** Rebuild state deterministically through event index inclusive. */
export function stateAt(events,index){return events.slice(0,Math.max(0,index+1)).reduce(reduceEvent,initialState());}
