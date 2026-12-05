const API='/api/v1';
/** Send a JSON request and return its decoded body. */
export async function request(path,options={}){const response=await fetch(`${API}${path}`,{...options,headers:{'Content-Type':'application/json',...(options.headers||{})}});if(!response.ok)throw new Error(`${response.status} ${response.statusText}`);const type=response.headers.get('content-type')||'';return type.includes('json')?response.json():response.text();}
export const createRun=(body)=>request('/runs',{method:'POST',body:JSON.stringify(body)});
export const compilePolicy=(text)=>request('/policies/compile',{method:'POST',body:JSON.stringify({text})});
export const getAntibodies=()=>request('/antibodies');
export const vaccinate=(agent)=>request(`/agents/${encodeURIComponent(agent)}/vaccinate`,{method:'POST'});
export const shieldMode=(agent,mode)=>request(`/shield/${encodeURIComponent(agent)}/mode`,{method:'POST',body:JSON.stringify({mode})});
export const shieldCall=(agent,tool,arguments_)=>request(`/shield/${encodeURIComponent(agent)}/tool-call`,{method:'POST',body:JSON.stringify({tool,arguments:arguments_})});
export const shieldAudit=(agent)=>request(`/shield/${encodeURIComponent(agent)}/audit`);
export const killShield=(agent)=>request(`/shield/${encodeURIComponent(agent)}/kill`,{method:'POST'});
/** Stream SSE frames via fetch so reconnects can set Last-Event-ID. */
export async function streamEvents(runId,{delay=.35,onEvent,onState,signal,lastEventId='0'}={}){let last=String(lastEventId),wait=500;while(!signal?.aborted){try{onState?.('LIVE');const response=await fetch(`${API}/runs/${runId}/events?delay=${delay}`,{headers:{'Last-Event-ID':last},signal});if(!response.ok||!response.body)throw new Error('event stream unavailable');const reader=response.body.getReader(),decoder=new TextDecoder();let buffer='';for(;;){const {done,value}=await reader.read();if(done)break;buffer+=decoder.decode(value,{stream:true});const frames=buffer.split('\n\n');buffer=frames.pop()||'';for(const frame of frames){const dataLine=frame.split('\n').find(line=>line.startsWith('data: '));const idLine=frame.split('\n').find(line=>line.startsWith('id: '));if(!dataLine)continue;try{const event=JSON.parse(dataLine.slice(6));last=idLine?.slice(4)||String(event.seq||last);onEvent?.(event);}catch{onState?.('MALFORMED EVENT IGNORED');}}}if(last===String(lastEventId))throw new Error('empty stream');return;}catch(error){if(signal?.aborted)return;onState?.('RECONNECTING');await new Promise(resolve=>setTimeout(resolve,wait));wait=Math.min(wait*2,8000);}}}
