// Read-only local browser QA except synthetic sample analysis and model selection.
import {writeFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const url=process.env.LOGGUARD_TEST_URL||'http://127.0.0.1:8767';
const debug=process.env.LOGGUARD_DEBUG_URL||'http://127.0.0.1:9223';
const pages=await(await fetch(`${debug}/json`)).json(),page=pages.find(p=>p.url.startsWith(url));
assert.ok(page,'Headless dashboard tab not found');
const ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((r,j)=>{ws.addEventListener('open',r,{once:true});ws.addEventListener('error',j,{once:true});});
let id=0;const pending=new Map(),errors=[],checks=[];
ws.addEventListener('message',e=>{const x=JSON.parse(e.data);if(x.id){const task=pending.get(x.id);if(task){pending.delete(x.id);clearTimeout(task.timer);x.error?task.reject(Error(JSON.stringify(x.error))):task.resolve(x.result);}}if(x.method==='Runtime.exceptionThrown')errors.push(x.params.exceptionDetails.text);});
function command(method,params={}){return new Promise((resolve,reject)=>{const seq=++id;const timer=setTimeout(()=>{pending.delete(seq);reject(Error(`CDP timeout: ${method}`));},15000);pending.set(seq,{resolve,reject,timer});ws.send(JSON.stringify({id:seq,method,params}));});}
async function evaluate(expression){const r=await command('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value;}
async function wait(expression){for(let i=0;i<160;i++){if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,250));}throw Error('Browser wait failed: '+expression);}
await mkdir('work/posttrain_browser',{recursive:true});
async function screenshot(name){await evaluate("document.getElementById('toast').hidden=true");const r=await command('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile(`work/posttrain_browser/${name}.png`,Buffer.from(r.data,'base64'));}
try{
 await command('Runtime.enable');await command('Page.enable');await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});await command('Page.reload',{ignoreCache:true});
 await wait("document.getElementById('model-select').value==='v2'");checks.push('recommended_v2_connected');
 await evaluate("document.getElementById('demo').click()");await wait("Number(document.getElementById('processed').textContent.replaceAll(',',''))===3");checks.push('real_saved_v2_sample_inference');
 await wait("fetch('/api/status').then(r=>r.json()).then(s=>!s.busy&&s.pending_jobs===0)");
 await wait("!document.getElementById('model-select').disabled");
 await evaluate("document.getElementById('model-select').value='v1';document.getElementById('model-select').dispatchEvent(new Event('change'))");
 await wait("document.getElementById('model-label').textContent.includes('v1')&&document.getElementById('processed').textContent==='0'");checks.push('v1_records_separated');
 await wait("!document.getElementById('model-select').disabled");
 await evaluate("document.getElementById('model-select').value='v2';document.getElementById('model-select').dispatchEvent(new Event('change'))");
 await wait("document.getElementById('model-label').textContent.includes('v2')&&document.getElementById('processed').textContent==='3'");checks.push('v2_records_restored_after_switch');
 await evaluate("document.getElementById('tab-events').click()");await wait("document.querySelector('#results tbody tr')!==null");
 await evaluate("document.querySelector('#results tbody tr').click()");await wait("document.getElementById('detail').open");
 assert.ok((await evaluate("document.getElementById('detail-body').textContent")).includes('v2'));checks.push('per_event_model_evidence');
 await evaluate("document.getElementById('close-detail').click();document.querySelector('[data-view=research]').click()");
 await wait("document.getElementById('external-summary').textContent.includes('27.29%')");
 const text=await evaluate("document.getElementById('external-summary').textContent");assert.ok(text.includes('2,034')&&text.includes('7,285')&&text.includes('4.24%'));checks.push('actual_external_results_and_FPR_visible');
 await screenshot('external-desktop');
 await command('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await evaluate('window.scrollTo(0,0)');assert.ok(await evaluate('document.documentElement.scrollWidth<=window.innerWidth'),'Mobile overflow');await screenshot('external-mobile');checks.push('mobile_no_overflow');
 await evaluate("document.querySelector('[data-view=monitor]').click()");await screenshot('monitor-mobile');
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});await screenshot('monitor-desktop');
 assert.equal(errors.length,0,JSON.stringify(errors));
 await writeFile('outputs/posttrain/browser_validation.json',JSON.stringify({checks,all_passed:true,javascript_errors:errors,used_personal_live_logs:false,training_performed:false},null,2));
 console.log(JSON.stringify({checks,all_passed:true},null,2));
}finally{ws.close();}
