"""Observed process evidence and UTC five-minute summaries, separate from prediction."""
import datetime as dt
import json
import math

from v2_input import canonical_event

VERSION = 'observed-review-v1'


def observed(event):
    row = canonical_event(event)
    stamp = dt.datetime.fromisoformat(str(row['timestamp']).replace('Z', '+00:00')).timestamp()
    return {'entity': row['entity'], 'parent_entity': row['parent_entity'],
            'stamp': stamp, 'bucket': math.floor(stamp / 300) * 300,
            'quality': {'command_available': bool(row['command']),
                        'script_available': bool(row['script']),
                        'process_identity_available': bool(row['entity']),
                        'parent_identity_available': bool(row['parent_entity']),
                        'parent_text_available': bool(row['parent_text'])}}


def add_event(db, identity, prediction, raw):
    value = observed(raw)
    cursor = db.execute('INSERT OR IGNORE INTO review_events VALUES(?,?,?,?,?,?,?,?)',
        (identity, prediction['source'], prediction['host'], value['stamp'], value['bucket'],
         value['entity'], value['parent_entity'], json.dumps(value['quality'])))
    if cursor.rowcount:
        db.execute('''INSERT INTO review_windows VALUES(?,?,?,?,?,?)
            ON CONFLICT(source,host,bucket) DO UPDATE SET
              event_count=event_count+excluded.event_count,
              alert_count=alert_count+excluded.alert_count,
              late_count=late_count+excluded.late_count''',
            (prediction['source'], prediction['host'], value['bucket'], 1,
             int(prediction['alert']), int(prediction.get('late_context', False))))


def ensure_index(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS review_events(
          id TEXT PRIMARY KEY, source TEXT, host TEXT, stamp REAL, bucket INTEGER,
          entity TEXT, parent_entity TEXT, quality TEXT);
        CREATE INDEX IF NOT EXISTS review_process ON review_events(source,host,entity,stamp);
        CREATE INDEX IF NOT EXISTS review_parent ON review_events(source,host,parent_entity,stamp);
        CREATE INDEX IF NOT EXISTS review_bucket ON review_events(source,host,bucket,stamp);
        CREATE TABLE IF NOT EXISTS review_windows(
          source TEXT, host TEXT, bucket INTEGER, event_count INTEGER,
          alert_count INTEGER, late_count INTEGER, PRIMARY KEY(source,host,bucket));
    ''')
    # Add a derived index to older local databases, preserving all original records/acknowledgements.
    cursor = db.execute('''SELECT e.id,e.payload,e.raw FROM events e
        LEFT JOIN review_events r ON r.id=e.id WHERE r.id IS NULL ORDER BY e.rowid''')
    with db:
        while rows := cursor.fetchmany(512):
            for row in rows:
                add_event(db, row['id'], json.loads(row['payload']), json.loads(row['raw']))


def window_summary(db):
    counts = db.execute('''SELECT count(*) n,coalesce(sum(alert_count>0),0) alerted,
        coalesce(sum(alert_count),0) alerts FROM review_windows''').fetchone()
    rows = [dict(row) for row in db.execute('''SELECT * FROM review_windows
        ORDER BY bucket DESC,source,host LIMIT 100''')]
    for row in rows:
        row['start_utc'] = dt.datetime.fromtimestamp(row['bucket'], dt.timezone.utc).isoformat()
        row['end_utc'] = dt.datetime.fromtimestamp(row['bucket'] + 300, dt.timezone.utc).isoformat()
    return {'version': VERSION, 'total_windows': counts['n'], 'alert_windows': counts['alerted'],
            'preserved_alert_events': counts['alerts'], 'rows': rows,
            'changes_model_predictions': False, 'unit': 'host/source/UTC five-minute interval'}


def related_events(db, source, uid):
    target = db.execute('''SELECT r.*,e.payload FROM review_events r
        JOIN events e ON e.id=r.id WHERE r.source=? AND json_extract(e.payload,'$.uid')=?''',
        (source, uid)).fetchone()
    if not target:
        raise ValueError('저장된 이벤트를 찾을 수 없습니다.')
    clauses, values = [], []
    if target['entity']:
        clauses.extend(['r.entity=?', 'r.parent_entity=?'])
        values.extend([target['entity'], target['entity']])
    if target['parent_entity']:
        clauses.append('r.entity=?')
        values.append(target['parent_entity'])
    rows = []
    if clauses:
        query = '''SELECT r.entity,r.parent_entity,e.payload FROM review_events r
            JOIN events e ON e.id=r.id WHERE r.source=? AND r.host=?
            AND r.stamp<? AND r.stamp>=? AND (''' + ' OR '.join(clauses) + ''')
            ORDER BY r.stamp DESC,r.id LIMIT 10'''
        for row in db.execute(query, [source, target['host'], target['stamp'], target['stamp'] - 600, *values]):
            item = json.loads(row['payload'])
            relationship = ('same_process' if row['entity'] == target['entity'] else
                            'parent_process' if row['entity'] == target['parent_entity'] else 'child_process')
            rows.append({'uid': item['uid'], 'timestamp': item['timestamp'],
                         'process_name': item['process_name'], 'text': item.get('text', '')[:1200],
                         'alert': bool(item['alert']), 'relationship': relationship})
    return {'review_only': True, 'changes_model_predictions': False,
            'horizon_seconds': 600, 'strictly_past': True, 'same_source_and_host': True,
            'process_identity': target['entity'], 'parent_identity': target['parent_entity'],
            'quality': json.loads(target['quality']), 'related_events': rows,
            'note': '같은 출처·호스트에서 이전 10분의 프로세스 식별자를 연결한 검토 자료입니다. 모델 점수에 다시 반영하지 않습니다.'}


def window_events(db, source, host, bucket):
    if not isinstance(bucket, int) or bucket % 300:
        raise ValueError('UTC 5분 구간의 시작 시각이 필요합니다.')
    row = db.execute('SELECT * FROM review_windows WHERE source=? AND host=? AND bucket=?',
                     (source, host, bucket)).fetchone()
    if not row:
        raise ValueError('저장된 구간을 찾을 수 없습니다.')
    events = [json.loads(item[0]) for item in db.execute('''SELECT e.payload FROM review_events r
        JOIN events e ON e.id=r.id WHERE r.source=? AND r.host=? AND r.bucket=?
        ORDER BY r.stamp,r.id LIMIT 200''', (source, host, bucket))]
    return {'summary': dict(row), 'events': events, 'limit': 200,
            'truncated': row['event_count'] > len(events), 'changes_model_predictions': False}
