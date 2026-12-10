"""로컬 수집/분석 서비스. 모든 원본·예측은 로컬 SQLite에 보존한다."""
import collections
import datetime as dt
import hashlib
import json
import queue
import sqlite3
import threading
import time
from pathlib import Path

from full_extract import ROOT, event_key
from full_windows import WindowsCollector


def timestamp(value):
    return dt.datetime.fromisoformat(str(value).replace('Z','+00:00')).timestamp()


def validate_event(event):
    if not isinstance(event,dict): raise ValueError('각 줄은 JSON 객체여야 합니다.')
    if '@timestamp' not in event: raise ValueError('@timestamp가 없습니다.')
    stamp=dt.datetime.fromisoformat(str(event['@timestamp']).replace('Z','+00:00'))
    if stamp.tzinfo is None: raise ValueError('시각에 Z 또는 UTC offset을 포함하세요.')
    if not isinstance(event.get('host'),dict) or not event['host'].get('name'):
        raise ValueError('host.name이 없습니다.')
    if not isinstance(event.get('winlog'),dict): raise ValueError('winlog 객체가 없습니다.')
    for field in ['process','event','log']:
        if field in event and not isinstance(event[field],dict): raise ValueError(f'{field}는 객체여야 합니다.')
    return event


class LocalService:
    def __init__(self,folder=None,detector_factory=None,model_version='auto'):
        from app_models import recommended_model,available_models
        self.base_folder=Path(folder or ROOT/'work/live')
        self.model_version=recommended_model() if model_version=='auto' else model_version
        if model_version=='auto' and not available_models().get(self.model_version) and available_models().get('v1'):
            self.model_version='v1'
        if self.model_version not in {'v1','v2'}:raise ValueError('지원하지 않는 모델입니다.')
        self.folder=self.base_folder if self.model_version=='v1' else self.base_folder.with_name(self.base_folder.name+'_v2')
        self._open_database()
        self.lock=threading.RLock(); self.jobs=queue.Queue(maxsize=4)
        self.stop=threading.Event(); self.watch_stop=threading.Event(); self.watch_thread=None
        self.detectors={}; self.detector_factory=detector_factory
        self.budget=.0001; self.channels=[]; self.errors=collections.deque(maxlen=12)
        self.activity='준비'; self.last_poll=None; self.last_job=None; self.busy=False
        self.worker=threading.Thread(target=self._worker,daemon=True); self.worker.start()

    def _open_database(self):
        self.folder.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.folder/'logguard.sqlite3',check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.db.executescript('''PRAGMA journal_mode=WAL;
          CREATE TABLE IF NOT EXISTS events(
            id TEXT PRIMARY KEY, source TEXT, timestamp TEXT, host TEXT,
            process TEXT, alert INTEGER, late INTEGER, payload TEXT, raw TEXT);
          CREATE TABLE IF NOT EXISTS cases(
            id TEXT PRIMARY KEY, signature TEXT, source TEXT, host TEXT, process TEXT,
            first_seen REAL, last_seen REAL, event_count INTEGER,
            max_score REAL, acknowledged INTEGER DEFAULT 0, sample TEXT);
          CREATE INDEX IF NOT EXISTS case_signature ON cases(signature,last_seen);
          CREATE INDEX IF NOT EXISTS event_time ON events(timestamp);
        ''')
        from full_review import ensure_index
        ensure_index(self.db)

    def switch_model(self,version):
        from app_models import available_models,model_info
        if version not in {'v1','v2'}:raise ValueError('지원하지 않는 모델입니다.')
        with self.lock:
            if self.watching or self.busy or self.jobs.unfinished_tasks:
                raise ValueError('현재 분석과 실시간 수집을 마친 뒤 모델을 바꾸세요.')
            if not available_models().get(version):raise ValueError('선택한 모델 파일을 먼저 복원하세요.')
            if version!=self.model_version:
                old_db,old_folder,old_version=self.db,self.folder,self.model_version
                self.model_version=version
                self.folder=self.base_folder if version=='v1' else self.base_folder.with_name(self.base_folder.name+'_v2')
                try:self._open_database()
                except Exception:
                    self.db,self.folder,self.model_version=old_db,old_folder,old_version
                    raise
                old_db.close();self.detectors={};self.channels=[];self.last_poll=None;self.last_job=None
                self.activity='준비';self.errors.clear()
            return model_info(version)

    def detector(self,source):
        if source not in self.detectors:
            if self.detector_factory: detector=self.detector_factory(self.budget)
            else:
                from app_models import make_detector
                detector=make_detector(self.model_version,self.budget)
            self.detectors[source]=detector
        return self.detectors[source]

    def enqueue(self,events,source,commit=None):
        # 전체 입력 검증을 마친 뒤 큐에 넣어 부분 입력의 조용한 실패를 막는다.
        events=[validate_event(event) for event in events]
        events.sort(key=lambda event:(timestamp(event['@timestamp']),event_key(event)))
        with self.lock:
            try: self.jobs.put_nowait((events,source,commit))
            except queue.Full: raise ValueError('분석 대기열이 가득 찼습니다. 완료 후 다시 시도하세요.')
        return {'accepted':len(events),'source':source}

    def _worker(self):
        while not self.stop.is_set():
            try: events,source,commit=self.jobs.get(timeout=.2)
            except queue.Empty: continue
            self.busy=True
            try:
                self.activity='모델 분석 중'
                for start in range(0,len(events),256):
                    if self.stop.is_set(): break
                    self.ingest(events[start:start+256],source)
                else:
                    if commit: commit()
                    self.last_job={'source':source,'input_rows':len(events),'finished_at':time.time()}
            except Exception as exc:
                self.errors.append(str(exc)[:500])
            finally:
                self.busy=False; self.activity='수집 중' if self.watching else '대기'
                self.jobs.task_done()

    def ingest(self,events,source):
        detector=self.detector(source)
        unseen=[]
        with self.lock:
            for event in events:
                uid=hashlib.sha256((source+event_key(event)).encode()).hexdigest()
                if not self.db.execute('SELECT 1 FROM events WHERE id=?',(uid,)).fetchone(): unseen.append(event)
        if not unseen: return
        # 늦게 도착한 원본도 보존한다. 과거 문맥을 오염시키지 않도록 별도 인스턴스로 분석한다.
        late=[]; current=[]
        boundary=timestamp(detector.last_timestamp) if getattr(detector,'last_timestamp',None) is not None else None
        for event in unseen:
            (late if boundary is not None and timestamp(event['@timestamp'])<boundary else current).append(event)
        results=[]
        if current: results.extend((row,False) for row in detector.score_events(current).to_dict('records'))
        if late:
            isolated=self.detector_factory(self.budget) if self.detector_factory else self._fresh_detector()
            results.extend((row,True) for row in isolated.score_events(late).to_dict('records'))
        raw={event_key(event):event for event in unseen}
        with self.lock, self.db:
            for row,is_late in results:
                original=raw[row['uid']]
                uid=hashlib.sha256((source+row['uid']).encode()).hexdigest()
                row={k:(v.item() if hasattr(v,'item') else str(v) if k=='timestamp' else v) for k,v in row.items()}
                row['source']=source; row['late_context']=is_late
                row['model_version']=self.model_version
                payload=json.dumps(row,ensure_ascii=False)
                cursor=self.db.execute('INSERT OR IGNORE INTO events VALUES(?,?,?,?,?,?,?,?,?)',
                    (uid,source,str(row['timestamp']),row['host'],row['process_name'],int(row['alert']),int(is_late),payload,json.dumps(original,ensure_ascii=False)))
                if cursor.rowcount:
                    from full_review import add_event
                    add_event(self.db,uid,row,original)
                    if row['alert']: self._case(row,payload)

    def _fresh_detector(self):
        from app_models import make_detector
        return make_detector(self.model_version,self.budget)

    def _case(self,row,payload):
        stamp=timestamp(row['timestamp'])
        key='\0'.join([row['source'],row['host'],row['process_name'],row['text']])
        signature=hashlib.sha256(key.encode()).hexdigest()
        case=self.db.execute('SELECT * FROM cases WHERE signature=? AND last_seen>=? AND first_seen<=? ORDER BY last_seen DESC LIMIT 1',
                             (signature,stamp-300,stamp+300)).fetchone()
        if case:
            self.db.execute('UPDATE cases SET event_count=event_count+1,first_seen=min(first_seen,?),last_seen=max(last_seen,?),max_score=max(max_score,?) WHERE id=?',
                            (stamp,stamp,float(row['risk_score']),case['id']))
        else:
            uid=hashlib.sha256((signature+str(row['uid'])).encode()).hexdigest()[:24]
            self.db.execute('INSERT INTO cases(id,signature,source,host,process,first_seen,last_seen,event_count,max_score,sample) VALUES(?,?,?,?,?,?,?,?,?,?)',
                (uid,signature,row['source'],row['host'],row['process_name'],stamp,stamp,1,float(row['risk_score']),payload))

    @property
    def watching(self):
        return self.watch_thread is not None and self.watch_thread.is_alive()

    def start_watch(self):
        with self.lock:
            if self.watching: return {'watching':True}
            self.watch_stop.clear()
            self.watch_thread=threading.Thread(target=self._watch,daemon=True)
            self.watch_thread.start()
        return {'watching':True}

    def stop_watch(self):
        self.watch_stop.set()
        if self.watch_thread: self.watch_thread.join(timeout=48)
        if not self.watching: self.activity='모델 분석 중' if self.busy else '대기'
        return {'watching':self.watching}

    def _watch(self):
        collector=WindowsCollector(self.folder/'collector')
        self.activity='로그 채널 확인 중'
        while not self.watch_stop.is_set() and not self.stop.is_set():
            try:
                events,cursors=collector.poll()
                self.channels=collector.status; self.last_poll=time.time()
                if events:
                    done=threading.Event(); success=[]
                    def commit():
                        collector.commit(cursors); success.append(True); done.set()
                    self.enqueue(events,'live',commit)
                    # 큐 작업이 성공했을 때만 cursor를 진행. 실패 시 다음 poll에서 재시도.
                    while not done.wait(.2):
                        if self.watch_stop.is_set() or self.stop.is_set() or (not self.busy and self.jobs.empty()): break
                self.activity='수집 중' if any(x['available'] for x in self.channels) else '읽을 수 있는 채널 없음'
            except Exception as exc:
                self.errors.append(str(exc)[:500])
            self.watch_stop.wait(5)

    def snapshot(self):
        from app_models import model_info
        from full_review import window_summary
        with self.lock:
            counts=self.db.execute('SELECT count(*) n,coalesce(sum(alert),0) alerts,coalesce(sum(late),0) late FROM events').fetchone()
            cases=self.db.execute('SELECT count(*) n,coalesce(sum(acknowledged=0),0) open FROM cases').fetchone()
            coverage=self.db.execute("SELECT count(*) FROM events WHERE json_extract(payload,'$.process_name')!=''").fetchone()[0]
            recent=[json.loads(row[0]) for row in self.db.execute('SELECT payload FROM events ORDER BY rowid DESC LIMIT 100')]
            case_rows=[dict(row) for row in self.db.execute('SELECT * FROM cases ORDER BY last_seen DESC LIMIT 100')]
            for row in case_rows: row['sample']=json.loads(row['sample'])
            version=self.model_version
            windows=window_summary(self.db)
        return {'processed':counts['n'],'alert_events':counts['alerts'],'late_events':counts['late'],
            'cases':cases['n'],'open_cases':cases['open'],'process_coverage':coverage/max(counts['n'],1),
            'events':recent,'case_rows':case_rows,'watching':self.watching,'busy':self.busy,
            'queue':self.jobs.qsize(),'pending_jobs':self.jobs.unfinished_tasks,'activity':self.activity,'channels':self.channels,'last_poll':self.last_poll,
            'errors':list(self.errors),'budget':self.budget,'mode':'consensus' if version=='v1' else 'nlp_context',
            'model':model_info(version),'last_job':self.last_job,'five_minute_windows':windows}

    def review_event(self,source,uid):
        from full_review import related_events
        with self.lock:return related_events(self.db,source,uid)

    def review_window(self,source,host,bucket):
        from full_review import window_events
        with self.lock:return window_events(self.db,source,host,bucket)

    def acknowledge(self,case_id):
        with self.lock,self.db:
            cursor=self.db.execute('UPDATE cases SET acknowledged=1 WHERE id=?',(case_id,))
        if not cursor.rowcount: raise ValueError('사건을 찾을 수 없습니다.')

    def close(self):
        self.stop.set(); self.stop_watch(); self.worker.join(timeout=60)
        if not self.worker.is_alive():
            with self.lock: self.db.close()
