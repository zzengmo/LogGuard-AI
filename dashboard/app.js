'use strict';
const $=id=>document.getElementById(id);
const fmt=n=>Number(n||0).toLocaleString('ko-KR');
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
let token='',state={},tab='cases',polling=false;
function toast(message){$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,6000);}
async function post(path,data={}){const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-LogGuard-Token':token},body:JSON.stringify(data)});const value=await response.json();if(!response.ok)throw Error(value.error||'요청을 처리하지 못했습니다.');return value;}
async function action(button,run){button.disabled=true;try{await run();await refresh();}catch(error){toast(error.message);}finally{button.disabled=false;}}
function date(value){return new Date(typeof value==='number'?value*1000:value).toLocaleString('ko-KR',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'});}
function render(){
 $('processed').textContent=fmt(state.processed);$('alerts').textContent=fmt(state.alert_events);$('open-cases').textContent=fmt(state.open_cases);$('case-count').textContent=fmt(state.cases);
 $('coverage-rate').textContent=state.processed?`${Math.round(state.process_coverage*100)}%`:'—';$('late').textContent=`늦게 도착한 이벤트 ${fmt(state.late_events)}개`;
 $('activity').textContent=state.busy?'모델 분석 중':state.activity;
 $('coverage').textContent=state.watching?'내 PC의 로그를 수집합니다. 경보가 없어도 수집 채널과 프로세스 정보 포함률을 함께 확인하세요.':state.processed?'분석 기록이 저장되어 있습니다. 사건을 선택해 실행 문맥을 검토하세요.':'샘플을 분석하거나 Windows 로그 수집을 시작하세요.';
 $('watch').textContent=state.watching?'실시간 수집 중지':'실시간 수집 시작';
 $('channels').replaceChildren();
 if(!state.channels?.length)$('channels').append(node('p','실시간 수집을 시작하면 채널을 확인합니다.','muted'));
 for(const channel of state.channels||[]){const row=node('div',undefined,'channel');row.append(node('i',undefined,`status-dot${channel.available?'':' off'}`));const body=node('div');body.append(node('strong',channel.channel.replace('Microsoft-Windows-','')));body.append(node('small',channel.available?`읽기 가능${channel.truncated?' · 남은 기록을 이어 읽는 중':''}`:channel.error));row.append(body);$('channels').append(row);}
 $('errors').textContent=(state.errors||[]).slice(-1).join('');
 const info=state.model||{selected:'v1',name:'v1 합의 모델',available:{v1:true},recommended:'v1'};
 $('model-label').textContent=`${info.selected} 연결됨 · 0.01% 보정 예산`;
 $('model-select').value=info.selected;$('model-select').disabled=Boolean(state.busy||state.watching||state.queue||state.pending_jobs);
 for(const option of $('model-select').options)option.disabled=!info.available[option.value];
 $('alert-explanation').textContent=info.selected==='v2'?'v2 텍스트·문맥 점수가 기준을 넘은 기록':'두 모델이 함께 높은 점수를 준 기록';
 renderTable();timeline();
}
function empty(title,body){const div=node('div',undefined,'empty');div.append(node('div','◇','empty-symbol'),node('strong',title),node('p',body));return div;}
function renderTable(){
 if(tab==='windows'){renderWindows();return;}
 const area=$('results');area.replaceChildren();const rows=tab==='cases'?state.case_rows||[]:state.events||[];
 if(!rows.length){area.append(empty(tab==='cases'?'아직 확인할 사건이 없습니다.':'분석할 로그를 기다리고 있습니다.',state.processed?'수집 상태와 분석한 이벤트를 함께 확인하세요.':'샘플 분석 또는 JSONL 가져오기로 시작하세요.'));return;}
 const wrap=node('div',undefined,'table-scroll'),table=node('table'),head=node('thead'),tr=node('tr');
 const headings=tab==='cases'?['상태','최근 관측','호스트 / 프로세스','묶인 이벤트','입력 출처']:['결과','이벤트 시각','호스트 / 프로세스','과거 문맥','입력 출처'];
 headings.forEach(t=>tr.append(node('th',t)));head.append(tr);table.append(head);const body=node('tbody');
 for(const record of rows){const item=tab==='cases'?record.sample:record;const row=node('tr',undefined,'clickable');row.tabIndex=0;row.setAttribute('aria-label',`${item.process_name||'프로세스 정보 없음'} 실행 문맥 확인`);const status=tab==='cases'?(record.acknowledged?'확인 완료':'검토 필요'):(item.alert?'경보':'기록');const first=node('td');first.append(node('span',status,`pill ${status==='검토 필요'||status==='경보'?'alert':status==='확인 완료'?'ack':''}`));row.append(first,node('td',date(tab==='cases'?record.last_seen:item.timestamp)),node('td',`${item.host} / ${item.process_name||'정보 없음'}`),node('td',tab==='cases'?`${fmt(record.event_count)}개`:`${item.past_event_count}개${item.late_context?' · 지연':''}`),node('td',item.source==='live'?'실시간':item.source==='demo'?'샘플':'가져온 파일'));
 if(item.source==='dataset-replay')row.lastElementChild.textContent='공개자료 재생';row.addEventListener('click',()=>detail(record));row.addEventListener('keydown',event=>{if(event.key==='Enter')detail(record);});body.append(row);}
 table.append(body);wrap.append(table);area.append(wrap);
}
function detail(record){const item=tab==='cases'?record.sample:record;const area=$('detail-body');area.replaceChildren();const fields=[['분석 모델',item.model_version||'v1'],['보정 근거',item.calibration_low_support?'해당 행위군의 보정 표본이 적음':'저장한 보정 기준 사용'],['호스트',item.host],['프로세스',item.process_name||'정보 없음'],['관측 시각',date(item.timestamp)],['모델의 과거 이벤트',`${item.past_event_count}개`],['부모 문맥',item.parent_context_available?'있음':'없음'],['문맥 상태',item.late_context?'지연 도착 · 별도 문맥':'시각 순서대로 분석']];const grid=node('dl',undefined,'detail-grid');for(const [key,value]of fields){const cell=node('div');cell.append(node('dt',key),node('dd',value));grid.append(cell);}area.append(grid,node('h2','관측된 명령·로그 텍스트'),node('pre',item.text||'텍스트가 없습니다.'));area.append(node('p',`모델 점수 ${Number(item.risk_score).toFixed(3)} · 경보 기준 ${Number(item.threshold).toFixed(3)}. 감염 확률을 의미하지 않습니다.`,'muted'));
 if(tab==='cases'&&!record.acknowledged){const button=node('button','확인 완료로 표시','button primary');button.addEventListener('click',()=>action(button,async()=>{await post('/api/ack',{id:record.id});$('detail').close();toast('사건을 확인 완료로 표시했습니다.');}));area.append(button);}$('detail').showModal();appendReview(area,item);}
function timeline(){const box=$('timeline');box.replaceChildren();const events=state.events||[];if(!events.length)return;const stamps=events.map(r=>Date.parse(r.timestamp)),start=Math.min(...stamps),stop=Math.max(...stamps),bins=Array.from({length:36},()=>({all:0,alerts:0}));events.forEach((r,i)=>{const k=Math.min(35,Math.floor(36*(stamps[i]-start)/Math.max(stop-start,1)));bins[k].all++;bins[k].alerts+=r.alert?1:0;});const max=Math.max(...bins.map(b=>b.all),1),svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 720 110');svg.setAttribute('preserveAspectRatio','none');bins.forEach((b,i)=>{for(const [count,color]of [[b.all,'#8fb6ac'],[b.alerts,'#c17b61']]){if(!count)continue;const rect=document.createElementNS(svg.namespaceURI,'rect');rect.setAttribute('x',i*20+4);rect.setAttribute('y',110-100*count/max);rect.setAttribute('width',12);rect.setAttribute('height',100*count/max);rect.setAttribute('rx',2);rect.setAttribute('fill',color);svg.append(rect);}});box.append(svg);$('time-start').textContent=date(start/1000);$('time-end').textContent=date(stop/1000);}
async function refresh(){if(polling)return;polling=true;try{const response=await fetch('/api/status');if(!response.ok)throw Error('대시보드 연결을 확인하세요.');state=await response.json();render();}catch(error){$('activity').textContent='연결 끊김';$('coverage').textContent='대시보드 실행 창을 확인하고 다시 연결하세요.';}finally{polling=false;}}
async function research(){const response=await fetch('/api/research');const data=await response.json(),summary=data['operational_summary.json'],area=$('research-summary');area.replaceChildren();if(summary){area.append(node('h2','기존 v1 합의 경보의 DEDALE 결과'),node('div',`탐지 ${fmt(summary.TP)}개 · 오탐 ${fmt(summary.FP)}개`,'highlight'),node('p',`재현율 ${(100*summary.recall).toFixed(2)}% · 정밀도 ${(100*summary.precision).toFixed(2)}% · 실제 테스트 오탐률 ${(100*summary.FPR).toFixed(4)}%`),node('p',`기존 메인 모델의 1% 보정 예산 설정(${fmt(summary.original_FP)}개 오탐)과 비교하면 오탐은 ${(100*summary.FP_reduction_vs_original_1pct).toFixed(2)}% 감소했고, 추가 누락은 ${summary.additional_missed_events_vs_original}개입니다. 두 설정의 보정 예산이 달라 운영상 절충으로 해석해야 합니다.`));}
 area.append(node('h2','NLP 기여와 일반화'),node('p','텍스트 유무 비교, 미학습 실행 파일·텍스트 진단, 호스트를 통째로 제외한 재학습 결과를 CSV로 제공합니다. 공격 라벨이 없는 평가 구간의 재현율은 미정으로 기록합니다.'),node('p',data['research_complete.json']?'호스트 제외 평가가 완료됐습니다. 두 호스트는 같은 자료에 속하며, 다른 조직이나 새로운 공격 계열의 성능을 보장하지 않습니다.':'호스트 제외 평가 결과를 준비 중입니다.'),node('p','기존 테스트 결과를 확인한 뒤 추가한 탐색적 평가입니다. 새 보정 임계값은 보정 구간의 배경에서만 결정했습니다. 반복 이벤트의 개수와 독립적인 공격 횟수를 구분해야 합니다.'));}
document.querySelectorAll('[data-view]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('.view').forEach(view=>view.hidden=view.id!==button.dataset.view);document.querySelectorAll('.nav').forEach(nav=>nav.classList.toggle('active',nav===button));$('view-title').textContent=button.textContent.trim().slice(2).trim();if(button.dataset.view==='research')Promise.all([research(),externalResearch()]).catch(e=>toast(e.message));}));
$('demo').addEventListener('click',()=>action($('demo'),async()=>{await post('/api/demo');toast('샘플 분석을 시작했습니다. 첫 실행은 모델을 읽는 시간이 필요합니다.');}));
$('replay').addEventListener('click',()=>action($('replay'),async()=>{await post('/api/replay');toast('공개 데이터의 기록을 재생합니다. 기록의 명령은 실행하지 않습니다.');document.querySelector('[data-view="monitor"]').click();}));
$('watch').addEventListener('click',()=>action($('watch'),async()=>{await post(`/api/watch/${state.watching?'stop':'start'}`);toast(state.watching?'실시간 수집을 중지했습니다.':'로그 채널을 확인하고 수집을 시작합니다.');}));
$('upload').addEventListener('change',async event=>{const file=event.target.files[0];if(!file)return;try{if(file.size>19*1024*1024)throw Error('화면에서는 19MB 이하 파일을 선택하세요. 더 큰 파일은 CLI로 분석할 수 있습니다.');const result=await post('/api/import',{jsonl:await file.text()});toast(`${fmt(result.accepted)}개 이벤트를 분석 대기열에 넣었습니다.`);await refresh();}catch(error){toast(error.message);}finally{event.target.value='';}});
for(const name of ['cases','events','windows'])$(`tab-${name}`).addEventListener('click',()=>{tab=name;for(const other of ['cases','events','windows']){$(`tab-${other}`).classList.toggle('active',other===name);$(`tab-${other}`).setAttribute('aria-selected',String(other===name));}renderTable();});
$('close-detail').addEventListener('click',()=>$('detail').close());
async function init(){try{token=(await(await fetch('/api/session')).json()).token;await refresh();setInterval(refresh,2000);}catch(error){toast('실행 중인 로컬 서버에 연결하지 못했습니다.');}}init();

async function externalResearch(){
 const response=await fetch('/api/posttrain');if(!response.ok)throw Error('외부 평가 결과를 읽지 못했습니다.');
 const data=await response.json(),area=$('external-summary');area.replaceChildren();
 area.append(node('h2','미학습 외부 자료에서 v1 · v2 비교'));
 if(!data.summary){area.append(node('p','외부 평가 결과가 아직 없습니다.'));return;}
 area.append(node('p',`Cerberus Trace: 관측 ${fmt(data.data.unique_observed_events)}개 전체 분석, 정답과 유일하게 연결된 ${fmt(data.data.unique_evaluation_events)}개 평가.`));
 const table=node('table'),head=node('tr');for(const label of ['모델','탐지율','탐지 / 악성','오탐','실제 오탐률'])head.append(node('th',label));table.append(head);
 const names={v1_consensus:'기존 v1',v2_nlp_context:'v2 텍스트·문맥',v2_no_text_context:'v2 텍스트 제외'};
 for(const row of data.metrics){const tr=node('tr');for(const value of [names[row.model]||row.model,`${(100*Number(row.recall)).toFixed(2)}%`,`${fmt(row.TP)} / ${fmt(row.positive)}`,fmt(row.FP),`${(100*Number(row.FPR)).toFixed(2)}%`])tr.append(node('td',value));table.append(tr);}
 const wrap=node('div',undefined,'table-scroll');wrap.append(table);area.append(wrap);
 area.append(node('p',`현재 권장 연결: ${data.summary.recommended_app_model}`,'highlight'));
 area.append(node('p','동일한 0.01% 보정 예산을 사용했으며 외부 정답으로 임계값을 조정하지 않았습니다.'));
 area.append(node('p','보정 예산과 실제 외부 오탐률은 다릅니다. 이 자료의 제공 라벨을 사용했고 연결이 모호한 이벤트는 평가에서 제외했습니다. 한 자료의 개선이 새 PC 전체의 성능 보장은 아닙니다. 이전 RulePilot 20.7%와 직접 비교하지 않습니다.'));
 if(data.diagnostics)area.append(node('p',`문맥 오탐 점검: 무해한 시연 ${data.diagnostics.synthetic_probe_rows}건 중 경보 ${data.diagnostics.synthetic_context_alerts}건. 시연 비율을 실제 오탐률로 해석하지 않습니다.`));
}
$('model-select').addEventListener('change',()=>action($('model-select'),async()=>{await post('/api/model',{model:$('model-select').value});toast('모델을 연결했습니다. 모델별 분석 기록을 불러왔습니다.');}));

let reviewRequest=0;
async function appendReview(area,item){
 const request=++reviewRequest,section=node('section',undefined,'review-evidence');
 section.append(node('h2','관련 프로세스 기록'),node('p','같은 출처·호스트의 이전 10분 기록을 확인합니다.','muted'));area.append(section);
 try{
  const data=await post('/api/event-review',{source:item.source,uid:item.uid});
  if(request!==reviewRequest||!section.isConnected)return;
  const labels={command_available:'명령줄',script_available:'스크립트',process_identity_available:'프로세스 식별자',parent_identity_available:'부모 식별자',parent_text_available:'부모 텍스트'};
  section.append(node('p',Object.entries(labels).map(([key,label])=>`${label} ${data.quality[key]?'있음':'없음'}`).join(' · '),'muted'));
  if(!data.related_events.length)section.append(node('p','연결 가능한 과거 기록이 없습니다. 같은 프로그램 이름만으로 다른 프로세스를 연결하지 않습니다.'));
  const relation={same_process:'같은 프로세스',parent_process:'부모 프로세스',child_process:'자식 프로세스'};
  for(const row of data.related_events){const entry=node('article',undefined,'evidence-entry');entry.append(node('strong',`${relation[row.relationship]} · ${date(row.timestamp)} · ${row.process_name||'이름 없음'}`),node('pre',row.text));section.append(entry);}
  section.append(node('p','이 연결은 검토용 근거입니다. 저장한 모델 점수와 경보 판정은 바꾸지 않습니다.','muted'));
 }catch(error){if(section.isConnected)section.append(node('p',error.message,'muted'));}
}
function renderWindows(){
 const area=$('results');area.replaceChildren();const data=state.five_minute_windows||{},rows=data.rows||[];
 if(!rows.length){area.append(empty('아직 5분 구간이 없습니다.','로그를 분석하면 호스트·입력 출처별 UTC 5분 구간을 모읍니다.'));return;}
 area.append(node('p',`경보 이벤트 ${fmt(data.preserved_alert_events)}개를 경보 포함 구간 ${fmt(data.alert_windows)}개에서 검토합니다. 원본 판정은 모두 보존합니다.`,'window-summary'));
 const wrap=node('div',undefined,'table-scroll'),table=node('table'),head=node('tr');
 for(const text of ['UTC 구간 시작','호스트','전체 이벤트','경보 이벤트','입력 출처'])head.append(node('th',text));table.append(head);
 const body=node('tbody');
 for(const row of rows){const tr=node('tr',undefined,'clickable');tr.tabIndex=0;
  for(const value of [row.start_utc.replace('T',' ').replace('+00:00','Z'),row.host,fmt(row.event_count),fmt(row.alert_count),row.source])tr.append(node('td',value));
  tr.addEventListener('click',()=>showWindow(row));tr.addEventListener('keydown',event=>{if(event.key==='Enter')showWindow(row);});body.append(tr);}
 table.append(body);wrap.append(table);area.append(wrap);
}
async function showWindow(row){
 try{
  const data=await post('/api/window-review',{source:row.source,host:row.host,bucket:row.bucket}),area=$('detail-body');area.replaceChildren();++reviewRequest;
  area.append(node('h2','UTC 5분 구간의 저장 기록'),node('p',`${row.host} · ${row.start_utc} · 전체 ${fmt(row.event_count)}개 / 경보 ${fmt(row.alert_count)}개`));
  for(const item of data.events){const entry=node('article',undefined,'evidence-entry');entry.append(node('strong',`${item.alert?'경보':'기록'} · ${date(item.timestamp)} · ${item.process_name||'이름 없음'}`),node('pre',item.text||'텍스트 없음'));area.append(entry);}
  area.append(node('p',data.truncated?'처음 200개를 표시합니다. 모든 원본은 로컬에 보관합니다.':'모든 경보·정상 판정을 보존한 표시용 묶음입니다.','muted'));$('detail').showModal();
 }catch(error){toast(error.message);}
}
