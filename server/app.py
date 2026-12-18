import os, json, time, sqlite3, threading, urllib.request, urllib.parse
from pathlib import Path
from datetime import datetime, timezone
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

BASE = Path(__file__).resolve().parent.parent
DB = Path(os.getenv('MONITOR_DB', str(BASE/'data'/'monitor.db')))
DB.parent.mkdir(parents=True, exist_ok=True)
TOKEN = os.getenv('MONITOR_TOKEN', 'CHANGE_ME')
OFFLINE = int(os.getenv('MONITOR_OFFLINE_SECONDS', '120'))
RETENTION = int(os.getenv('MONITOR_RETENTION_DAYS', '30'))
TEMP_LIMIT = float(os.getenv('MONITOR_CPU_TEMP_LIMIT', '85'))
BOT = os.getenv('TELEGRAM_BOT_TOKEN', '')
CHAT = os.getenv('TELEGRAM_CHAT_ID', '')
app = FastAPI(title='PC Utility Monitor', version='2.0.0', docs_url=None, redoc_url=None, openapi_url=None)

class Report(BaseModel):
    hostname: str = Field(min_length=1, max_length=255)
    os: str = ''; os_version: str = ''; os_arch: str = ''; ip: str = ''
    username: str = ''; manufacturer: str = ''; model: str = ''
    cpu_percent: float = 0; cpu_count: int = 0; cpu_temp_c: float | None = None
    memory_percent: float = 0; memory_used_mb: float = 0; memory_total_mb: float = 0
    disk_percent: float = 0; disk_used_gb: float = 0; disk_total_gb: float = 0; disk_mount: str = ''
    uptime_seconds: float = 0; network_sent_bytes: int = 0; network_recv_bytes: int = 0
    battery_percent: float | None = None; battery_plugged: bool | None = None
    agent_version: str = '2.0.0'

def db():
    c=sqlite3.connect(DB, timeout=20); c.row_factory=sqlite3.Row; return c

def init_db():
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('''CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, hostname TEXT NOT NULL, ts REAL NOT NULL, payload TEXT NOT NULL, sent_rate REAL DEFAULT 0, recv_rate REAL DEFAULT 0)''')
        c.execute('CREATE INDEX IF NOT EXISTS idx_reports_host_ts ON reports(hostname,ts)')
        c.execute('''CREATE TABLE IF NOT EXISTS alert_state(hostname TEXT, kind TEXT, active INTEGER DEFAULT 0, last_sent REAL DEFAULT 0, PRIMARY KEY(hostname,kind))''')
init_db()

def telegram(message):
    if not BOT or not CHAT: return False
    try:
        data=urllib.parse.urlencode({'chat_id':CHAT,'text':message}).encode()
        req=urllib.request.Request(f'https://api.telegram.org/bot{BOT}/sendMessage',data=data,method='POST')
        urllib.request.urlopen(req,timeout=8).read(); return True
    except Exception as e:
        print('Telegram notification failed:',e,flush=True); return False

def set_alert(host,kind,active,message):
    now=time.time()
    with db() as c:
        row=c.execute('SELECT active,last_sent FROM alert_state WHERE hostname=? AND kind=?',(host,kind)).fetchone()
        was=bool(row['active']) if row else False
        last=float(row['last_sent']) if row else 0
        c.execute('INSERT INTO alert_state(hostname,kind,active,last_sent) VALUES(?,?,?,?) ON CONFLICT(hostname,kind) DO UPDATE SET active=excluded.active,last_sent=CASE WHEN excluded.active=1 AND (alert_state.active=0 OR excluded.last_sent>0) THEN excluded.last_sent ELSE alert_state.last_sent END',(host,kind,int(active),now if active and (not was or now-last>3600) else 0))
    if active and (not was or now-last>3600): telegram(message)
    if was and not active: telegram(f'🟢 RECOVERED: {host} - {kind} normal kembali.')

def local_only(request: Request):
    ip=request.client.host if request.client else ''
    if ip not in ('127.0.0.1','::1','localhost'):
        raise HTTPException(403,'Dashboard hanya dapat diakses dari localhost server.')

@app.get('/api/health')
def health(): return {'ok':True,'service':'PC Utility Monitor','version':'2.0.0'}

@app.post('/api/report')
def report(data: Report, authorization: str = Header(default='')):
    if not TOKEN or TOKEN=='CHANGE_ME' or authorization != f'Bearer {TOKEN}': raise HTTPException(401,'Invalid agent token; configure MONITOR_TOKEN.')
    now=time.time(); payload=data.model_dump()
    with db() as c:
        prev=c.execute('SELECT ts,payload FROM reports WHERE hostname=? ORDER BY ts DESC LIMIT 1',(data.hostname,)).fetchone()
        sent=recv=0.0
        if prev:
            old=json.loads(prev['payload']); dt=max(1,now-float(prev['ts']))
            sent=max(0,(data.network_sent_bytes-int(old.get('network_sent_bytes',0)))*8/dt/1_000_000)
            recv=max(0,(data.network_recv_bytes-int(old.get('network_recv_bytes',0)))*8/dt/1_000_000)
        c.execute('INSERT INTO reports(hostname,ts,payload,sent_rate,recv_rate) VALUES(?,?,?,?,?)',(data.hostname,now,json.dumps(payload),sent,recv))
        c.execute('DELETE FROM reports WHERE ts < ?',(now-RETENTION*86400,))
    temp_message=(f'🌡️ HIGH CPU TEMPERATURE\nDevice: {data.hostname}\nTemperature: {data.cpu_temp_c:.1f}°C\nLimit: {TEMP_LIMIT:.0f}°C' if data.cpu_temp_c is not None else '')
    set_alert(data.hostname,'cpu_temperature',data.cpu_temp_c is not None and data.cpu_temp_c>=TEMP_LIMIT,temp_message)
    return {'ok':True,'received_at':now}

def latest_devices():
    with db() as c:
        rows=c.execute('''SELECT r.* FROM reports r JOIN (SELECT hostname,MAX(ts) ts FROM reports GROUP BY hostname) x ON r.hostname=x.hostname AND r.ts=x.ts ORDER BY r.hostname''').fetchall()
    now=time.time(); out=[]
    for r in rows:
        d=json.loads(r['payload']); age=max(0,int(now-r['ts']))
        d.update(last_seen=datetime.fromtimestamp(r['ts']).astimezone().isoformat(timespec='seconds'),age_seconds=age,online=age<OFFLINE,upload_mbps=round(r['sent_rate'],3),download_mbps=round(r['recv_rate'],3))
        out.append(d)
    return out

@app.get('/api/ui/summary')
def summary(request: Request):
    local_only(request); ds=latest_devices(); online=sum(1 for d in ds if d['online'])
    vals=lambda k:[float(d.get(k) or 0) for d in ds if d['online']]
    return {'total':len(ds),'online':online,'offline':len(ds)-online,'avg_cpu':round(sum(vals('cpu_percent'))/max(1,len(vals('cpu_percent'))),1),'avg_ram':round(sum(vals('memory_percent'))/max(1,len(vals('memory_percent'))),1),'devices':ds}

@app.get('/api/ui/history/{hostname}')
def history(hostname: str, request: Request, hours: int=24):
    local_only(request); hours=max(1,min(168,hours))
    with db() as c: rows=c.execute('SELECT ts,payload,sent_rate,recv_rate FROM reports WHERE hostname=? AND ts>? ORDER BY ts',(hostname,time.time()-hours*3600)).fetchall()
    return [{'ts':r['ts'],'cpu':json.loads(r['payload']).get('cpu_percent',0),'ram':json.loads(r['payload']).get('memory_percent',0),'disk':json.loads(r['payload']).get('disk_percent',0),'temp':json.loads(r['payload']).get('cpu_temp_c'),'upload':r['sent_rate'],'download':r['recv_rate']} for r in rows]

@app.get('/api/ui/inventory')
def inventory(request: Request):
    local_only(request); return latest_devices()

@app.get('/',response_class=HTMLResponse)
def dashboard(request: Request):
    local_only(request)
    return (BASE/'server'/'static'/'index.html').read_text(encoding='utf-8')

@app.get('/favicon.ico')
def favicon(): return JSONResponse({},status_code=204)

# Background checker: offline transitions are detected even if no new report arrives.
def offline_watcher():
    while True:
        try:
            ds=latest_devices()
            for d in ds:
                set_alert(d['hostname'],'offline',not d['online'],f"🔴 DEVICE OFFLINE\nDevice: {d['hostname']}\nLast IP: {d.get('ip') or '-'}\nLast seen: {d.get('last_seen')}")
        except Exception as e: print('Offline watcher error:',e,flush=True)
        time.sleep(15)
threading.Thread(target=offline_watcher,daemon=True).start()
