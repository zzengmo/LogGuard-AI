// 설치된 Edge의 DevTools Protocol로 실제 DOM·버튼·모바일 레이아웃을 검사한다.
import {writeFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
const pages=await (await fetch('http://127.0.0.1:9222/json')).json();
const page=pages.find(p=>p.url.startsWith('http://127.0.0.1:8765'));
assert.ok(page,'대시보드 브라우저 탭이 없습니다.');
const ws=new WebSocket(page.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true});});
let sequence=0;const pending=new Map(),errors=[];
ws.addEventListener('message',event=>{const data=JSON.parse(event.data);if(data.id){const task=pending.get(data.id);if(task){pending.delete(data.id);clearTimeout(task.timeout);data.error?task.reject(Error(JSON.stringify(data.error))):task.resolve(data.result);}}if(data.method==='Runtime.exceptionThrown')errors.push(data.params.exceptionDetails.text);});
function command(method,params={}){return new Promise((resolve,reject)=>{const id=++sequence;const timeout=setTimeout(()=>{pending.delete(id);reject(Error(`CDP timeout: ${method}`));},15000);pending.set(id,{resolve,reject,timeout});ws.send(JSON.stringify({id,method,params}));});}
async function evaluate(expression){const result=await command('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(result.exceptionDetails)throw Error(JSON.stringify(result.exceptionDetails));return result.result.value;}
async function wait(expression){for(let i=0;i<100;i++){if(await evaluate(expression))return;await new Promise(r=>setTimeout(r,300));}throw Error('DOM 조건을 만족하지 못했습니다: '+expression);}
async function screenshot(name){const result=await command('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile(`work/release/${name}.png`,Buffer.from(result.data,'base64'));}
const checks=[];
try{
 await command('Runtime.enable');await command('Page.enable');
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await command('Page.reload',{ignoreCache:true});
 await wait("document.getElementById('activity').textContent!=='연결 중'");
 await evaluate("document.getElementById('demo').click()");await wait("!document.getElementById('demo').disabled");checks.push('sample_button');
 await evaluate("document.querySelector('[data-view=research]').click()");await wait("document.querySelector('#research-summary .highlight')!==null");
 assert.ok((await evaluate("document.getElementById('research-summary').textContent")).includes('648'));checks.push('research_metrics');
 await evaluate("document.getElementById('replay').click()");await wait("Number(document.getElementById('processed').textContent.replaceAll(',',''))>=160");
 await wait("document.querySelector('#results tbody tr')!==null");
 await evaluate("(document.querySelector('#results .pill.alert')?.closest('tr')||document.querySelector('#results tbody tr')).click()");await wait("document.getElementById('detail').open");
 assert.ok((await evaluate("document.getElementById('detail-body').textContent")).includes('관측된 명령'));checks.push('real_replay_and_case_detail');
 if(await evaluate("document.querySelector('#detail-body button')!==null"))await evaluate("document.querySelector('#detail-body button').click()");
 else await evaluate("document.getElementById('close-detail').click()");
 await wait("!document.getElementById('detail').open");checks.push('case_acknowledgement');
 await evaluate("document.getElementById('tab-events').click()");await wait("document.querySelectorAll('#results tbody tr').length>0");checks.push('event_tab');
 await evaluate("document.getElementById('tab-cases').click();document.getElementById('toast').hidden=true");await screenshot('dashboard-desktop');
 await command('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
 await evaluate('window.scrollTo(0,0)');
 assert.ok(await evaluate('document.documentElement.scrollWidth<=window.innerWidth'),'모바일 가로 overflow');
 await screenshot('dashboard-mobile');checks.push('mobile_layout');
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await evaluate("document.querySelector('[data-view=research]').click()");await wait("document.querySelector('#research-summary .highlight')!==null");await screenshot('dashboard-research');
 await evaluate("document.querySelector('[data-view=guide]').click()");assert.equal(await evaluate("document.getElementById('guide').hidden"),false);checks.push('guide_navigation');
 await evaluate("document.querySelector('[data-view=monitor]').click()");
 assert.deepEqual(errors,[],'브라우저 JavaScript 오류');
 await writeFile('outputs/release/browser_validation.json',JSON.stringify({all_passed:true,checks,javascript_errors:errors,viewport_mobile:[390,844],screenshots:['dashboard-desktop.png','dashboard-mobile.png','dashboard-research.png']},null,2));
 console.log(JSON.stringify({all_passed:true,checks,javascript_errors:errors},null,2));
}finally{ws.close();}
