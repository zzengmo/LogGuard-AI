// Synthetic data only. Does not start collection or training.
import {writeFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const url=process.env.LOGGUARD_TEST_URL||'http://127.0.0.1:8768';
const debug=process.env.LOGGUARD_DEBUG_URL||'http://127.0.0.1:9224';
const pages=await(await fetch(`${debug}/json`)).json(),page=pages.find(p=>p.url.startsWith(url));
assert.ok(page,'Isolated dashboard tab not found');
const ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
let id=0;const pending=new Map(),errors=[],checks=[];
ws.addEventListener('message',event=>{const item=JSON.parse(event.data);if(item.id){const task=pending.get(item.id);if(task){pending.delete(item.id);clearTimeout(task.timer);item.error?task.reject(Error(JSON.stringify(item.error))):task.resolve(item.result);}}if(item.method==='Runtime.exceptionThrown')errors.push(item.params.exceptionDetails.text);});
function command(method,params={}){return new Promise((resolve,reject)=>{const seq=++id,timer=setTimeout(()=>reject(Error(`CDP timeout ${method}`)),20000);pending.set(seq,{resolve,reject,timer});ws.send(JSON.stringify({id:seq,method,params}));});}
async function evaluate(expression){const result=await command('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(result.exceptionDetails)throw Error(JSON.stringify(result.exceptionDetails));return result.result.value;}
async function wait(expression){for(let i=0;i<160;i++){if(await evaluate(expression))return;await new Promise(resolve=>setTimeout(resolve,250));}throw Error('Wait failed: '+expression);}
await mkdir('work/final_browser',{recursive:true});
async function screenshot(name){await evaluate("document.getElementById('toast').hidden=true");const shot=await command('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile(`work/final_browser/${name}.png`,Buffer.from(shot.data,'base64'));}
try{
 await command('Runtime.enable');await command('Page.enable');
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await command('Page.reload',{ignoreCache:true});await wait("document.getElementById('model-select').value==='v2'");checks.push('default_frozen_v2');
 await evaluate("document.getElementById('demo').click()");await wait("document.getElementById('processed').textContent==='3'");
 assert.equal(await evaluate("document.getElementById('alerts').textContent"),'2');checks.push('unchanged_three_row_inference');
 await evaluate("document.getElementById('tab-windows').click()");await wait("document.querySelector('#results tbody tr')!==null");
 assert.ok((await evaluate("document.getElementById('results').textContent")).includes('경보 이벤트 2개'));checks.push('five_minute_summary_preserves_alerts');
 await evaluate("document.querySelector('#results tbody tr').click()");await wait("document.getElementById('detail').open");
 assert.ok((await evaluate("document.getElementById('detail-body').textContent")).includes('모든 경보'));checks.push('window_event_drilldown');
 await evaluate("document.getElementById('close-detail').click()");
 const events=[['P','',0,'cmd.exe'],['A','P',1,'notepad.exe'],['B','',2,'calc.exe'],['A','P',3,'notepad.exe']].map(([entity,parent,seconds,name],index)=>({'@timestamp':`2026-12-10T00:00:0${seconds}Z`,host:{name:'FINAL-TEST'},winlog:{record_id:100+index,event_id:1,channel:'Test',provider_name:'Test'},process:{name,command_line:name,entity_id:entity,parent:{entity_id:parent}}}));
 await evaluate(`post('/api/import',{jsonl:${JSON.stringify(events.map(x=>JSON.stringify(x)).join('\n'))}})`);
 await wait("document.getElementById('processed').textContent==='7'");await evaluate("document.getElementById('tab-events').click();document.querySelector('#results tbody tr').click()");
 await wait("document.querySelector('.review-evidence')?.textContent.includes('같은 프로세스')&&document.querySelector('.review-evidence')?.textContent.includes('부모 프로세스')");
 const evidence=await evaluate("document.querySelector('.review-evidence').textContent");assert.ok(!evidence.includes('calc.exe'));assert.ok(evidence.includes('모델 점수와 경보 판정은 바꾸지 않습니다'));checks.push('related_process_evidence_without_unrelated_process');await screenshot('process-evidence');
 await evaluate("document.getElementById('close-detail').click()");await wait("!document.getElementById('model-select').disabled");
 await evaluate("document.getElementById('model-select').value='v1';document.getElementById('model-select').dispatchEvent(new Event('change'))");await wait("document.getElementById('processed').textContent==='0'");checks.push('separate_v1_records');
 await evaluate("document.getElementById('model-select').value='v2';document.getElementById('model-select').dispatchEvent(new Event('change'))");await wait("document.getElementById('processed').textContent==='7'");checks.push('v2_records_restored');
 await evaluate("document.getElementById('tab-windows').click()");await screenshot('window-desktop');
 await evaluate("document.querySelector('[data-view=research]').click()");await wait("document.getElementById('external-summary').textContent.includes('27.29%')");
 assert.ok((await evaluate("document.getElementById('external-summary').textContent")).includes('4.24%'));checks.push('external_limits_still_visible');await screenshot('research-desktop');
 await command('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await evaluate("document.querySelector('[data-view=monitor]').click();window.scrollTo(0,0)");assert.ok(await evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile overflow');checks.push('mobile_no_overflow');await screenshot('window-mobile');
 assert.equal(errors.length,0,JSON.stringify(errors));
 await mkdir('outputs/final',{recursive:true});await writeFile('outputs/final/browser_validation.json',JSON.stringify({all_passed:true,checks,javascript_errors:errors,synthetic_data_only:true,live_collection_started:false,training_performed:false},null,2));
 console.log(JSON.stringify({all_passed:true,checks},null,2));
}finally{ws.close();}
