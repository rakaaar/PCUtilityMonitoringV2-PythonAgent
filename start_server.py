import os
from pathlib import Path

def load_env(path):
    if not path.exists(): return
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        k,v=line.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
BASE=Path(__file__).resolve().parent
load_env(BASE/'.env')
if os.getenv('MONITOR_TOKEN','CHANGE_ME') in ('','CHANGE_ME','REPLACE_WITH_A_LONG_RANDOM_SECRET'):
    import secrets
    print('ERROR: Set a strong MONITOR_TOKEN in .env before starting. Example token:',secrets.token_urlsafe(32)); raise SystemExit(2)
import uvicorn
uvicorn.run('server.app:app',host=os.getenv('MONITOR_HOST','0.0.0.0'),port=int(os.getenv('MONITOR_PORT','8765')),reload=False,access_log=False)
