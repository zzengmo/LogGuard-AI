// Capture public replay only. Never starts live collection, executes log commands, or trains.
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const url=process.env.LOGGUARD_TEST_URL,debug=process.env.LOGGUARD_DEBUG_URL;
const out='work/ppt_talk/demo';await mkdir(out,{recursive:true});
const pages=await(await fetch(debug+'/json')).json(),page=pages.find(p=>p.url.startsWith(url));
assert.ok(page);
const ws=new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
let seq=0;const pending=new Map();
ws.addEventListener('message',event=>{const r=JSON.parse(event.data);if(r.id){const p=pending.get(r.id);if(p){pending.delete(r.id);clearTimeout(p.timer);r.error?p.reject(Error(JSON.stringify(r.error))):p.resolve(r.result);}}});
function call(method,params={}){return new Promise((resolve,reject)=>{const id=++seq,timer=setTimeout(()=>reject(Error('CDP timeout '+method)),25000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}));});}
async function js(expression){const r=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.text);return r.result.value;}
async function wait(expression){for(let i=0;i<180;i++){if(await js(expression))return;await new Promise(r=>setTimeout(r,200));}throw Error('Wait failed');}
async function screenshot(name){await js("document.getElementById('toast').hidden=true");const r=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile(out+'/'+name+'.png',Buffer.from(r.data,'base64'));}
try{
 await call('Runtime.enable');await call('Page.enable');
 await call('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false});
 await call('Page.reload',{ignoreCache:true});await wait("document.getElementById('model-select').value==='v2'");
 await js("document.getElementById('replay').click()");
 await wait("document.getElementById('processed').textContent.replaceAll(',','')==='160'&&!document.getElementById('model-select').disabled");
 await screenshot('public-overview');
 const picked=await js(`(()=>{const forbidden=/password|passwd|p@ss|\\bnet use\\b|secret|token=|cookie|credential/i;const rows=state.case_rows||[];for(let i=0;i<rows.length;i++){const t=rows[i].sample?.text||'';if(!forbidden.test(t)&&t.length<1000&&rows[i].sample?.process_name)return i;}return -1;})()`);
 assert.ok(picked>=0,'No safe public case for presentation');
 await js(`document.getElementById('tab-cases').click();document.querySelectorAll('#results tbody tr')[${picked}].click()`);
 await wait("document.querySelector('.review-evidence')!==null");
 const safe=await js("!(/password|passwd|p@ss|\\bnet use\\b|secret|token=|cookie|credential/i).test(document.getElementById('detail-body').textContent)");
 assert.ok(safe,'Sensitive-looking public sample excluded');
 await screenshot('public-detail');
 await js("document.getElementById('close-detail').click();document.getElementById('tab-windows').click()");await screenshot('public-windows');
 const summary=await js("({processed:state.processed,alerts:state.alert_events,watching:state.watching,model:state.model.selected})");
 assert.equal(summary.processed,160);assert.equal(summary.watching,false);
 await writeFile(out+'/capture_manifest.json',JSON.stringify({source:'outputs/release/demo_replay.jsonl',source_is_reconstructed_public_data:true,model:'v2',processed:summary.processed,alert_events:summary.alerts,live_collection_started:false,commands_executed:false,training_performed:false,performance_evaluation:false,sensitive_looking_sample_filter_applied:true,screenshots:['public-overview.png','public-detail.png','public-windows.png']},null,2));
 console.log(JSON.stringify({captured:3,public_events:160,live_collection_started:false,training_performed:false}));
}finally{ws.close();}
