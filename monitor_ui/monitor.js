'use strict';
const $=id=>document.getElementById(id);let token='',view='live',state=null,stopped=false,refreshing=false,firstLive=true;const known=new Set();
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n}
function formatTime(v,short=false){if(!v)return '-';const d=new Date(typeof v==='number'?v*1000:v);return Number.isNaN(d.valueOf())?String(v):d.toLocaleString('ko-KR',short?{hour:'2-digit',minute:'2-digit',second:'2-digit'}:{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'})}
function number(n){return Number(n||0).toLocaleString('ko-KR')}
function toast(text){$('toast').textContent=text;$('toast').hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>$('toast').hidden=true,6000)}
async function post(path,data={}){const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-LogGuard-Token':token},body:JSON.stringify(data)});const result=await response.json();if(!response.ok)throw Error(result.error||'요청을 처리하지 못했습니다.');return result}
function pair(grid,name,value){const d=el('div');d.append(el('dt',name),el('dd',value));grid.append(d)}
function health(s){
  const titles={starting:'감시 준비 중',monitoring:'실시간 감시 중',partial:'일부 로그만 감시 중',
    blocked:'감시할 수 없음',paused:'감시 일시정지',error:'감시 오류'};
  $('health-title').textContent=titles[s.state]||s.activity;
  $('health-body').textContent=s.monitor_error||(s.busy?'새 기록 분석 중':{
    starting:'모델과 로그 채널을 확인하고 있습니다.',blocked:'설정 및 진단에서 원인을 확인하세요.',
    partial:'일부 기록을 읽지 못하고 있습니다. 설정 및 진단에서 원인을 확인하세요.'}[s.state]||'');
  $('pulse').className='pulse '+(s.state==='monitoring'?'ready':s.state==='partial'?'partial':['error','blocked'].includes(s.state)?'error':'');
  $('last-poll').textContent=formatTime(s.last_poll,true);
  $('toggle-watch').textContent=s.watching?'감시 일시정지':'감시 시작';
}
function channels(s){const names={'Microsoft-Windows-Sysmon/Operational':'Sysmon','Security':'Security','Microsoft-Windows-PowerShell/Operational':'PowerShell'};const descriptions={ready:'읽기 정상',denied:'권한 부족',missing:'미설치',disabled:'꺼짐',error:'읽기 오류',parse_error:'변환 오류'};const nodes=[];for(const name of Object.keys(names)){const ch=s.channels.find(x=>x.channel===name);const n=el('div',undefined,'channel');const top=el('div',undefined,'channel-title');top.append(el('b',names[name]),el('span',ch?(descriptions[ch.state]||'확인 중'):'확인 중','status-dot '+(ch?.available?'ok':ch?'bad':'pending')));n.append(top);if(ch?.error||ch?.truncated)n.append(el('p',ch.error||'이전 로그를 불러오는 중'));nodes.push(n)}$('channels').replaceChildren(...nodes)}
let alertFilter='unread', alertFingerprint='', eventFingerprint='';
function renderAlerts(s){
  const rows=s.alert_rows;
  const next=rows.find(row=>!row.seen);
  $('open-next').disabled=!next;
  if(s.view==='live'){
    for(const row of rows){
      if(!firstLive&&!known.has(row.id))toast('새 경보 · '+row.detail.process);
      known.add(row.id);
    }
    firstLive=false;
  }
  const visible=alertFilter==='all'?rows:rows.filter(row=>!row.seen);
  const fingerprint=JSON.stringify([s.view,alertFilter,s.processed>0,visible]);
  if(fingerprint===alertFingerprint)return;
  alertFingerprint=fingerprint;
  const focused=$('alert-list').contains(document.activeElement)?document.activeElement.dataset.id:null;
  const nodes=visible.map(row=>{
    const {detail}=row;
    const button=el('button',undefined,'alert-row'+(row.seen?' seen':''));
    button.dataset.id=row.id;
    const body=el('div');
    body.append(el('h3',detail.process||'프로그램 정보 없음'),
      el('span',detail.category,'alert-kind'));
    if(detail.primary_path)body.append(el('p',detail.primary_path,'alert-path'));
    const facts=el('div',undefined,'alert-facts');
    facts.append(el('span',row.seen?'확인 완료':'미확인','chip'+(row.seen?' normal':'')),
      el('span',formatTime(row.timestamp),'alert-time'));
    button.append(el('span',undefined,'alert-mark'),body,facts);
    button.addEventListener('click',()=>openDetail(row.id));
    return button;
  });
  if(!nodes.length){
    const empty=el('div',undefined,'empty');
    empty.append(el('strong',rows.length?'미확인 경보가 없습니다.':s.processed?'기록된 경보가 없습니다.':'아직 분석한 로그가 없습니다.'));
    if(rows.length){
      const show=el('button','전체 경보 보기','quiet');
      show.addEventListener('click',()=>setAlertFilter('all'));
      empty.append(show);
    }
    nodes.push(empty);
  }
  $('alert-list').replaceChildren(...nodes);
  if(focused)(nodes.find(node=>node.dataset.id===focused)||$('alerts-unread')).focus({preventScroll:true});
}
function setAlertFilter(filter){
  alertFilter=filter;
  $('alerts-unread').setAttribute('aria-pressed',String(filter==='unread'));
  $('alerts-all').setAttribute('aria-pressed',String(filter==='all'));
  if(state)renderAlerts(state);
}
$('alerts-unread').addEventListener('click',()=>setAlertFilter('unread'));
$('alerts-all').addEventListener('click',()=>setAlertFilter('all'));
$('open-next').addEventListener('click',()=>{
  const next=state?.alert_rows.find(row=>!row.seen);
  if(next)openDetail(next.id);
});
function renderActivity(events){
  const list=$('latest-activity');
  const focused=list.contains(document.activeElement)?document.activeElement.dataset.id:null;
  const rows=events.slice(0,4).map(event=>{
    const row=el('button',undefined,'activity-row');
    row.type='button';
    row.dataset.id=event.id;
    const copy=el('span',undefined,'activity-copy');
    copy.append(el('strong',event.process||'프로그램 정보 없음'),
      el('span',formatTime(event.timestamp),'activity-time'));
    row.append(copy,el('span',event.alert?'확인 필요':'경보 없음','chip'+(event.alert?'':' normal')));
    row.addEventListener('click',()=>openDetail(event.id));
    return row;
  });
  if(rows.length===0){
    const empty=el('div',undefined,'activity-empty');
    empty.append(el('strong','아직 새 기록이 없습니다.'),
      el('p',view==='replay'?'공개 기록을 재생하면 이곳에 표시됩니다.':'감시 중 들어오는 최근 기록을 이곳에서 볼 수 있습니다.'));
    rows.push(empty);
  }
  list.replaceChildren(...rows);
  if(focused)(rows.find(row=>row.dataset.id===focused)||$('open-history')).focus({preventScroll:true});
}
$('open-history').addEventListener('click',()=>{
  const history=$('recent-logs');
  history.open=true;
  history.querySelector('summary').focus({preventScroll:true});
  history.scrollIntoView({block:'nearest'});
});
function renderEvents(s){const key=JSON.stringify([s.view,s.events]);if(key===eventFingerprint)return;eventFingerprint=key;renderActivity(s.events);const nodes=[];for(const e of s.events){const tr=el('tr');tr.tabIndex=0;tr.dataset.id=e.id;tr.append(el('td',formatTime(e.timestamp)),el('td',e.process||'프로그램 정보 없음'),el('td',(e.channel.includes('Sysmon')?'Sysmon':e.channel.includes('PowerShell')?'PowerShell':e.channel||'-')+' · '+e.event_code));const td=el('td');td.append(el('span',e.alert?'추가 확인':'기준 이내','chip'+(e.alert?'':' normal')));tr.append(td);tr.addEventListener('click',()=>openDetail(e.id));tr.addEventListener('keydown',ev=>{if(ev.key==='Enter')openDetail(e.id)});nodes.push(tr)}if(!nodes.length){const tr=el('tr');const td=el('td','수집한 이벤트가 여기에 표시됩니다.');td.colSpan=4;tr.append(td);nodes.push(tr)}$('events').replaceChildren(...nodes);$('event-count').textContent='최근 '+s.events.length+'개'}
function fitGauge(id){const node=$(id);node.parentElement.classList.toggle('compact',node.textContent.length>5);}
function render(s){state=s;window.monitorState=s;health(s);channels(s);$('processed').textContent=number(s.processed);$('alert-count').textContent=number(s.alerts);$('unread').textContent=number(s.unread);['unread','alert-count','processed'].forEach(fitGauge);$('unread').parentElement.classList.toggle('has-unread',Number(s.unread)>0);$('coverage').replaceChildren(document.createTextNode(s.available_channels+' '),el('em','/ 3'));$('replay-banner').hidden=view!=='replay';$('notifications').checked=s.native.enabled;$('native-state').textContent=s.native.error?'Windows 알림 오류 · 화면 경보는 유지됩니다.':s.native.connected?'Windows 알림 도우미 연결됨':'화면 경보 사용 중 · Windows 알림 연결 대기';$('errors').replaceChildren(...s.errors.slice(-3).map(x=>el('p',x)));renderAlerts(s);renderEvents(s)}
async function refresh(){if(refreshing||stopped)return;refreshing=true;try{const requestedView=view;const response=await fetch('/api/monitor?view='+requestedView,{signal:AbortSignal.timeout(7000)});if(!response.ok)throw Error('서버 연결을 확인할 수 없습니다.');const s=await response.json();if(requestedView!==view)return;$('connection-error').hidden=true;render(s)}catch(e){$('connection-error').textContent='감시 서비스와 연결이 끊겼습니다.';$('connection-error').hidden=false;$('health-title').textContent='감시 상태를 확인할 수 없습니다.';$('pulse').className='pulse error'}finally{refreshing=false}}
async function openDetail(id){try{const r=await post('/api/monitor/event',{id});const d=r.detail;$('detail-title').textContent=(r.alert?'확인이 필요한 실행 · ':'이벤트 · ')+d.process;const root=el('div');root.append(el('p',r.alert?d.description:'이 기록의 모델 점수는 경보 기준 이내입니다.'));const grid=el('dl',undefined,'detail-grid');pair(grid,'관측 시각',formatTime(r.timestamp));pair(grid,'입력 출처',r.source==='live'?'이 PC 실시간 로그':'공개 데이터 재생');pair(grid,'채널 · 이벤트 ID',d.channel+' · '+d.event_code);pair(grid,'모델 점수 / 고정 경보 기준',r.score.toFixed(3)+' / '+r.threshold.toFixed(3));pair(grid,'사용한 과거 이력',r.past_event_count+'개');pair(grid,'모델의 부모 문맥',r.parent_context_available?'관측 정보 있음':'관측 정보 없음');root.append(grid,el('h3','로그에 기록된 경로','evidence-title'));
for(const p of d.paths){const row=el('div',undefined,'recorded-path');const value=el('div');value.append(el('span',p.role+' · '+p.source),el('code',p.path));const copy=el('button','복사');copy.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(p.path);toast('관측된 경로를 복사했습니다.')}catch{toast('복사 권한을 확인하거나 경로를 직접 선택해 복사하세요.')}});row.append(value,copy);root.append(row)}if(!d.paths.length)root.append(el('p','전체 경로가 이 로그에 기록되지 않았습니다. 파일 위치를 추측해 표시하지 않습니다.','detail-note'));root.append(el('p','관측된 경로는 해당 파일의 악성을 확정하는 표시가 아닙니다.','detail-note'));
if(d.command){root.append(el('h3','관측된 명령','evidence-title'),el('pre',d.command))}if(d.script){root.append(el('h3','관측된 스크립트','evidence-title'),el('pre',d.script))}for(const ev of d.evidence)root.append(el('p',ev.label+' · '+ev.value,'detail-note'));root.append(el('h3','관련 과거 프로세스 기록','evidence-title'));if(r.related.length){for(const x of r.related)root.append(el('div',({same_process:'같은 프로세스',parent_process:'부모 프로세스',child_process:'자식 프로세스'}[x.relationship]||'관련 관측')+' · '+formatTime(x.timestamp)+' · '+(x.process||'프로그램 정보 없음'),'related'))}else root.append(el('p','같은 출처·호스트의 엄격한 과거 범위에서 연결할 관측 기록이 없습니다.','detail-note'));root.append(el('p','관련 기록은 검토용 근거이며 원래 모델 점수와 경보 판정을 바꾸지 않습니다.','detail-note'));const disclosure=el('details');disclosure.append(el('summary','마스킹한 로그 원문 보기'),el('pre',r.raw_text||'원문 메시지가 비어 있습니다.'));root.append(disclosure,el('p',r.alert?d.meaning:'모델 점수는 감염 확률이 아닙니다.','detail-note'));if(r.alert){const actions=el('div',undefined,'detail-actions');const seen=el('button','확인 완료로 표시','primary');seen.addEventListener('click',async()=>{await post('/api/monitor/seen',{id});$('detail').close();await refresh();toast('확인 완료')});actions.append(seen);root.append(actions)}$('detail-body').replaceChildren(root);$('detail').showModal()}catch(e){toast(e.message)}}
async function chooseView(next){if(view!==next){state=null;alertFingerprint='';eventFingerprint='';$('open-next').disabled=true;$('alert-list').replaceChildren();$('events').replaceChildren();$('latest-activity').replaceChildren();}view=next;for(const [id,v] of [['view-live','live'],['view-replay','replay']]){$(id).classList.toggle('active',view===v);$(id).setAttribute('aria-selected',String(view===v))}await refresh()}
$('toggle-watch').addEventListener('click',async()=>{const b=$('toggle-watch');b.disabled=true;try{await post(state?.watching?'/api/watch/stop':'/api/watch/start');await refresh()}catch(e){toast(e.message)}finally{b.disabled=false}});
$('view-live').addEventListener('click',()=>chooseView('live'));$('view-replay').addEventListener('click',()=>chooseView('replay'));
$('replay').addEventListener('click',async()=>{const b=$('replay');b.disabled=true;try{const r=await post('/api/replay');toast('공개 기록 '+number(r.accepted)+'개를 분석합니다. 실제 명령은 실행하지 않습니다.')}catch(e){toast(e.message)}finally{b.disabled=false}});
$('notifications').addEventListener('change',async e=>{try{await post('/api/monitor/notifications',{enabled:e.target.checked})}catch(error){toast(error.message)}await refresh()});
$('test-notification').addEventListener('click',async()=>{try{await post('/api/monitor/test-notification');toast('알림 연결 테스트를 요청했습니다. 실제 위협 경보가 아닙니다.')}catch(e){toast(e.message)}});
$('close-detail').addEventListener('click',()=>$('detail').close());$('research').addEventListener('click',()=>$('research-dialog').showModal());$('close-research').addEventListener('click',()=>$('research-dialog').close());
$('shutdown').addEventListener('click',async()=>{try{await post('/api/shutdown');stopped=true;$('health-title').textContent='프로그램을 종료했습니다.';$('health-body').textContent='저장한 원본과 경보는 다음 실행에서도 확인할 수 있습니다.';$('pulse').className='pulse';$('toggle-watch').disabled=true;$('shutdown').disabled=true;toast('실시간 감시를 종료했습니다. 이 창을 닫아도 됩니다.')}catch(e){toast(e.message)}});
(async()=>{try{const r=await fetch('/api/session');token=(await r.json()).token;await refresh();setInterval(refresh,2000)}catch(e){$('connection-error').textContent='프로그램을 연결하지 못했습니다. 실행 상태를 확인하세요.';$('connection-error').hidden=false}})();
