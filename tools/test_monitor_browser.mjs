// Public replay and injected display fixtures only; no personal live screenshots.
import {writeFile,mkdir} from 'node:fs/promises';
import assert from 'node:assert/strict';
const url=process.env.LOGGUARD_TEST_URL,debug=process.env.LOGGUARD_DEBUG_URL;
const pages=await(await fetch(debug+'/json')).json(),page=pages.find(p=>p.url.startsWith(url));
assert.ok(page,'Isolated monitor tab not found');
const ws=new WebSocket(page.webSocketDebuggerUrl);await new Promise((resolve,reject)=>{ws.addEventListener('open',resolve,{once:true});ws.addEventListener('error',reject,{once:true})});
let seq=0;const pending=new Map(),errors=[],checks=[];
ws.addEventListener('message',e=>{const x=JSON.parse(e.data);if(x.id){const t=pending.get(x.id);if(t){pending.delete(x.id);clearTimeout(t.timer);x.error?t.reject(Error(JSON.stringify(x.error))):t.resolve(x.result)}}if(x.method==='Runtime.exceptionThrown')errors.push(x.params.exceptionDetails.text)});
function command(method,params={}){return new Promise((resolve,reject)=>{const id=++seq,timer=setTimeout(()=>reject(Error('CDP timeout '+method)),20000);pending.set(id,{resolve,reject,timer});ws.send(JSON.stringify({id,method,params}))})}
async function evaluate(expression){const r=await command('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result.value}
async function wait(expr){for(let i=0;i<160;i++){if(await evaluate(expr))return;await new Promise(r=>setTimeout(r,250))}throw Error('Wait failed: '+expr)}
await mkdir('work/realtime_browser',{recursive:true});
async function shot(name){await evaluate("document.getElementById('toast').hidden=true");const r=await command('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});await writeFile('work/realtime_browser/'+name+'.png',Buffer.from(r.data,'base64'))}
try{
 await command('Runtime.enable');await command('Page.enable');
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await command('Page.reload',{ignoreCache:true});await wait("window.monitorState?.state==='paused'");
 assert.equal(await evaluate('window.monitorState.processed'),0);checks.push('honest_paused_state');
 assert.equal(await evaluate("getComputedStyle(document.body).fontFamily.includes('Pretendard')"),true);await evaluate('document.fonts.ready');
 assert.equal(await evaluate("document.fonts.check('14px Pretendard')"),true);checks.push('local_pretendard_loaded');await shot('initial-desktop');
 await evaluate("document.getElementById('view-replay').click()");await wait("window.monitorState?.view==='replay'");
 await evaluate("document.getElementById('replay').click()");await wait("window.monitorState?.processed===160&&!window.monitorState.busy");
 const replay={rows:await evaluate('window.monitorState.processed'),alarms:await evaluate('window.monitorState.alerts')};
 assert.ok(replay.alarms>0);checks.push('public_replay_real_saved_v2');
 await shot('replay-desktop');
 await evaluate("document.querySelector('#alert-list .alert-row').click()");await wait("document.getElementById('detail').open");
 const body=await evaluate("document.getElementById('detail-body').textContent");
 assert.ok(body.includes('고정 경보 기준')&&body.includes('로그에 기록된 경로')&&body.includes('관련 과거 프로세스'));
 assert.ok(await evaluate("document.querySelectorAll('.recorded-path code').length>0"));checks.push('observed_paths_scores_and_context');await shot('alert-detail');
 await evaluate("document.querySelector('#detail-body .detail-actions button').click()");await wait("!document.getElementById('detail').open");
 assert.equal(await evaluate('window.monitorState.alerts'),replay.alarms);assert.equal(await evaluate('window.monitorState.unread'),replay.alarms-1);checks.push('ack_preserves_original_alarm_count');
 await evaluate("document.getElementById('view-live').click()");await wait("window.monitorState?.view==='live'");assert.equal(await evaluate('window.monitorState.processed'),0);checks.push('replay_not_live_attack');
 await evaluate("document.getElementById('test-notification').click()");await wait("document.getElementById('toast').textContent.includes('테스트')");assert.equal(await evaluate('window.monitorState.alerts'),0);checks.push('connectivity_test_not_detection');
 await evaluate("document.getElementById('notifications').click()");await wait('!window.monitorState.native.enabled');checks.push('native_toggle_persisted');
 await evaluate("document.getElementById('research').click()");assert.ok((await evaluate("document.getElementById('research-dialog').textContent")).includes('27.29%'));assert.ok((await evaluate("document.getElementById('research-dialog').textContent")).includes('4.24%'));checks.push('unchanged_external_limits_visible');await evaluate("document.getElementById('close-research').click()");
 // Only call the presentation renderer with hostile text. No input is executed or stored.
 await evaluate(`renderAlerts({...window.monitorState,alert_rows:[{id:'display-only',timestamp:'2026-12-10T00:00:00Z',seen:0,detail:{category:'<img src=x onerror="window.logguardXss=1">',process:'<script>window.logguardXss=1</script>',primary_path:'C:\\demo\\test.exe'}}]})`);
 assert.equal(await evaluate("document.querySelector('#alert-list img,#alert-list script')===null&&!window.logguardXss"),true);checks.push('untrusted_log_text_rendered_as_text');await evaluate('refresh()');
 await command('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await evaluate('window.scrollTo(0,0)');
 assert.ok(await evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile overflow');checks.push('mobile_no_overflow');await shot('mobile');
 await command('Emulation.setDeviceMetricsOverride',{width:1440,height:1100,deviceScaleFactor:1,mobile:false});
 await evaluate("document.getElementById('view-replay').click()");await wait("window.monitorState?.view==='replay'");assert.equal(await evaluate('window.monitorState.processed'),replay.rows);checks.push('records_retained_across_views');
 assert.equal(errors.length,0,JSON.stringify(errors));
 const result={all_passed:true,checks,replay,javascript_errors:errors,public_or_display_fixtures_only:true,private_log_screenshots:false,training_performed:false};
 await mkdir('outputs/realtime',{recursive:true});await writeFile('outputs/realtime/browser_validation.json',JSON.stringify(result,null,2));console.log(JSON.stringify(result,null,2));
}finally{ws.close()}
