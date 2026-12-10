"""Real-time product adapter around the unchanged local inference service."""
import hashlib
import json
import threading
import time

from full_service import LocalService
from monitor_collector import NativeCollector
from monitor_details import observed_details,redact


class MonitorService(LocalService):
    def __init__(self,*args,collector_factory=None,**kwargs):
        self.collector_factory=collector_factory or NativeCollector
        self.model_ready=False;self.monitor_error=None;self.started_at=time.time();self.last_batch_rows=0
        self.native={'connected':False,'last_ping':None,'submitted':0,'shown':0,'error':None}
        self.native_enabled=True;self.last_native_claim=0
        super().__init__(*args,**kwargs)
        setting=self.db.execute("SELECT value FROM monitor_settings WHERE name='native_enabled'").fetchone()
        if setting:self.native_enabled=setting[0]=='1'
        self.sync_alerts()

    def _open_database(self):
        super()._open_database()
        self.db.executescript('''CREATE TABLE IF NOT EXISTS monitor_alerts(
          id TEXT PRIMARY KEY, uid TEXT, source TEXT, timestamp TEXT, created REAL, detail TEXT, seen INTEGER DEFAULT 0);
          CREATE TABLE IF NOT EXISTS monitor_notifications(
          id INTEGER PRIMARY KEY AUTOINCREMENT, alert_id TEXT UNIQUE, group_key TEXT, created REAL,
          title TEXT, body TEXT, status TEXT DEFAULT 'pending', lease_until REAL DEFAULT 0, attempts INTEGER DEFAULT 0, error TEXT);
          CREATE INDEX IF NOT EXISTS monitor_notice_group ON monitor_notifications(group_key,created);
          CREATE INDEX IF NOT EXISTS monitor_alert_source ON monitor_alerts(source,created);
          CREATE TABLE IF NOT EXISTS monitor_settings(name TEXT PRIMARY KEY,value TEXT);
        ''')
        self.db.commit()

    def ingest(self,events,source):
        super().ingest(events,source)
        self.sync_alerts()

    def sync_alerts(self):
        with self.lock,self.db:
            pending=self.db.execute('''SELECT e.id,e.payload,e.raw FROM events e
                LEFT JOIN monitor_alerts a ON a.id=e.id WHERE e.alert=1 AND a.id IS NULL ORDER BY e.rowid''').fetchall()
            for item in pending:
                row=json.loads(item['payload']);raw=json.loads(item['raw']);detail=observed_details(raw,row);now=time.time()
                self.db.execute('INSERT OR IGNORE INTO monitor_alerts(id,uid,source,timestamp,created,detail) VALUES(?,?,?,?,?,?)',
                    (item['id'],row['uid'],row['source'],row['timestamp'],now,json.dumps(detail,ensure_ascii=False)))
                # Every model alarm remains stored. Native repeated notifications alone are paced.
                if row['source']!='live':continue
                group=hashlib.sha256(('\0'.join([str(row.get('host','')),detail['process'],detail['category'],str(detail['primary_path'])])).encode()).hexdigest()
                recent=self.db.execute('SELECT 1 FROM monitor_notifications WHERE group_key=? AND created>?',(group,now-120)).fetchone()
                if recent:continue
                path=detail['primary_path'] or '전체 경로가 로그에 기록되지 않음'
                body=redact(f"{detail['process']}\n{detail['category']}\n{path}\n자세한 기록은 LogGuard AI에서 확인하세요.",255)
                self.db.execute('INSERT OR IGNORE INTO monitor_notifications(alert_id,group_key,created,title,body) VALUES(?,?,?,?,?)',
                    (item['id'],group,now,'LogGuard AI · 확인이 필요한 실행',body))

    def _watch(self):
        self.monitor_error=None
        try:
            self.activity='저장 모델 준비 중';self.detector('live');self.model_ready=True
            collector=self.collector_factory(self.folder/'native_collector')
            while not self.watch_stop.is_set() and not self.stop.is_set():
                self.activity='Windows 로그 확인 중'
                events,cursors=collector.poll()
                with self.lock:self.channels=collector.status;self.last_poll=time.time();self.last_batch_rows=len(events)
                if events:
                    done=threading.Event()
                    def commit():collector.commit(cursors);done.set()
                    self.enqueue(events,'live',commit)
                    while not done.wait(.15):
                        if self.watch_stop.is_set() or self.stop.is_set():break
                        if not self.busy and not self.jobs.unfinished_tasks:break
                else:collector.commit(cursors)
                self.activity='감시 중' if any(s.get('available') for s in self.channels) else '읽을 수 있는 로그 채널 없음'
                self.watch_stop.wait(2)
        except Exception as exc:
            self.monitor_error=redact(str(exc),350);self.errors.append(self.monitor_error);self.activity='감시를 시작하지 못했습니다.'

    def monitor_snapshot(self,view='live'):
        source='dataset-replay' if view=='replay' else 'live'
        with self.lock:
            counts=self.db.execute('SELECT count(*) n,coalesce(sum(alert),0) alerts FROM events WHERE source=?',(source,)).fetchone()
            unread=self.db.execute('SELECT count(*) FROM monitor_alerts WHERE source=? AND seen=0',(source,)).fetchone()[0]
            latest=self.db.execute('SELECT timestamp FROM events WHERE source=? ORDER BY rowid DESC LIMIT 1',(source,)).fetchone()
            alerts=[]
            for item in self.db.execute('SELECT * FROM monitor_alerts WHERE source=? ORDER BY rowid DESC LIMIT 100',(source,)):
                row=dict(item);row['detail']=json.loads(row['detail']);alerts.append(row)
            events=[]
            for item in self.db.execute('SELECT id,payload,raw FROM events WHERE source=? ORDER BY rowid DESC LIMIT 80',(source,)):
                prediction=json.loads(item['payload']);raw=json.loads(item['raw'])
                events.append({'id':item['id'],'uid':prediction['uid'],'source':source,'timestamp':prediction['timestamp'],
                    'process':redact(prediction.get('process_name',''),160),'event_code':str(raw.get('winlog',{}).get('event_id','')),
                    'channel':raw.get('winlog',{}).get('channel',''),'alert':bool(prediction['alert']),'score':float(prediction['risk_score'])})
            available=sum(bool(ch.get('available')) for ch in self.channels)
            state='error' if self.monitor_error else 'starting' if self.watching and not self.channels else 'paused' if not self.watching else 'monitoring' if available==len(self.channels) else 'partial' if available else 'blocked'
            native=dict(self.native);native['connected']=bool(native['last_ping'] and time.time()-native['last_ping']<25);native['enabled']=self.native_enabled
            return {'app':'LogGuard AI Realtime','view':view,'source':source,'watching':self.watching,'state':state,'model_ready':self.model_ready,
                'model':'v2 텍스트·문맥 모델','available_channels':available,'total_channels':3,'channels':list(self.channels),
                'last_poll':self.last_poll,'last_event':latest['timestamp'] if latest else None,'last_batch_rows':self.last_batch_rows,
                'processed':int(counts['n']),'alerts':int(counts['alerts']),'unread':unread,'alert_rows':alerts,'events':events,
                'busy':self.busy,'queue':self.jobs.qsize(),'activity':self.activity,'errors':[redact(v,300) for v in self.errors],
                'monitor_error':self.monitor_error,'native':native,'native_interval_seconds':15,'native_repeat_seconds':120,
                'read_only':True,'private_local_storage':True,'started_at':self.started_at,
                'predictive_performance':{'external_recall':.27291956245845167,'external_fpr':.042382946802525474,'unchanged':True}}

    def event_detail(self,event_id):
        with self.lock:
            item=self.db.execute('SELECT id,payload,raw FROM events WHERE id=?',(event_id,)).fetchone()
            if not item:raise ValueError('이벤트를 찾을 수 없습니다.')
            prediction=json.loads(item['payload']);raw=json.loads(item['raw']);detail=observed_details(raw,prediction)
            relation=self.review_event(prediction['source'],prediction['uid'])
            # Keep original bytes in SQLite; return a masked presentation of raw text.
            return {'id':item['id'],'timestamp':prediction['timestamp'],'source':prediction['source'],
                'alert':bool(prediction['alert']),'score':float(prediction['risk_score']),'threshold':float(prediction['threshold']),
                'past_event_count':int(prediction.get('past_event_count',0)),
                'parent_context_available':bool(prediction.get('parent_context_available')),'detail':detail,
                'raw_text':redact(raw.get('message',''),12000),
                'related':[{'relationship':r.get('relationship'),'timestamp':r.get('timestamp'),'process':redact(r.get('process_name',''),160)} for r in relation.get('related_events',[])],
                'changes_prediction':False}

    def mark_seen(self,event_id):
        with self.lock,self.db:self.db.execute('UPDATE monitor_alerts SET seen=1 WHERE id=?',(event_id,))
        return {'seen':True}

    def set_notifications(self,enabled):
        if not isinstance(enabled,bool):raise ValueError('알림 설정은 true/false가 필요합니다.')
        with self.lock,self.db:self.db.execute("INSERT INTO monitor_settings(name,value) VALUES('native_enabled',?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",('1' if enabled else '0',))
        self.native_enabled=enabled;return {'enabled':enabled}

    def test_notification(self):
        with self.lock,self.db:
            token='connectivity-'+str(time.time_ns())
            self.db.execute('INSERT INTO monitor_notifications(alert_id,group_key,created,title,body) VALUES(?,?,?,?,?)',
                (token,'connectivity',time.time(),'LogGuard AI · 알림 연결 테스트','Windows 알림 연결을 확인하는 테스트입니다. 실제 위협 경보가 아닙니다.'))
        return {'queued':True,'is_detection':False}

    def native_ping(self,data):
        with self.lock:
            self.native['last_ping']=time.time();self.native['error']=redact(data.get('error',''),250) or None
        return {'ok':True}

    def claim_notification(self):
        now=time.time()
        if not self.native_enabled or now-self.last_native_claim<15:return {'notification':None}
        with self.lock,self.db:
            # Old pending popups expire; the associated model alerts remain permanently visible.
            self.db.execute("UPDATE monitor_notifications SET status='expired' WHERE status IN ('pending','leased') AND created<?",(now-300,))
            row=self.db.execute("SELECT * FROM monitor_notifications WHERE attempts<3 AND (status='pending' OR (status='leased' AND lease_until<?)) ORDER BY id LIMIT 1",(now,)).fetchone()
            if not row:return {'notification':None}
            self.db.execute("UPDATE monitor_notifications SET status='leased',lease_until=?,attempts=attempts+1 WHERE id=?",(now+25,row['id']))
            self.last_native_claim=now
            return {'notification':{'id':row['id'],'title':row['title'][:63],'body':row['body'][:255]}}

    def notification_receipt(self,data):
        status=data.get('status')
        if status not in {'submitted','shown','failed'}:raise ValueError('알림 상태가 올바르지 않습니다.')
        with self.lock,self.db:
            self.db.execute('UPDATE monitor_notifications SET status=?,error=? WHERE id=?',(status,redact(data.get('error',''),250),int(data['id'])))
            if status in {'submitted','shown'}:self.native[status]+=1
            if status=='failed':self.native['error']=redact(data.get('error',''),250)
        return {'ok':True}
