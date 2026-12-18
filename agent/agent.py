"""Low-overhead cross-platform endpoint agent. Standard library + psutil only."""
import os, time, json, socket, platform, urllib.request, urllib.error, subprocess, shutil, getpass
from pathlib import Path
import psutil
VERSION='2.0.0'
SERVER=os.getenv('MONITOR_SERVER','http://127.0.0.1:8765').rstrip('/')
TOKEN=os.getenv('MONITOR_TOKEN','LghjmjYk1x713UDEDakiBYkw00s5tg5F01TFGk5whpFq0Pw2-e_ivw')
INTERVAL=max(15,int(os.getenv('MONITOR_INTERVAL','30')))
TIMEOUT=8

def command_output(args):
    try: return subprocess.check_output(args,stderr=subprocess.DEVNULL,text=True,timeout=2).strip()
    except Exception: return ''

def primary_ip():
    # UDP connect only discovers the selected route; no packet payload is sent.
    try:
        s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.connect(('192.0.2.1',80)); ip=s.getsockname()[0]; s.close(); return ip
    except Exception: return ''

def hardware():
    system=platform.system(); manufacturer=model=''
    if system=='Windows':
        raw=command_output(['powershell','-NoProfile','-Command','(Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model | ConvertTo-Json -Compress)'])
        try:
            import json as _j; x=_j.loads(raw); manufacturer=x.get('Manufacturer',''); model=x.get('Model','')
        except Exception: pass
    elif system=='Darwin':
        manufacturer='Apple'; model=command_output(['sysctl','-n','hw.model'])
    else:
        for f in ['/sys/devices/virtual/dmi/id/sys_vendor','/sys/devices/virtual/dmi/id/product_name']:
            try:
                v=Path(f).read_text().strip()
                if 'sys_vendor' in f: manufacturer=v
                else: model=v
            except Exception: pass
    return manufacturer,model

def cpu_temperature():
    # Linux commonly exposes thermal sensors through psutil. macOS/Windows require an OS sensor provider.
    try:
        sensors=psutil.sensors_temperatures(fahrenheit=False) or {}
        values=[float(x.current) for group in sensors.values() for x in group if x.current is not None and 0<float(x.current)<125]
        if values: return round(max(values),1)
    except Exception: pass
    if platform.system()=='Darwin':
        out=command_output(['osx-cpu-temp'])
        try: return round(float(out.lower().replace('°c','').replace('c','').strip()),1)
        except Exception: pass
    # Windows: optional LibreHardwareMonitor WMI is intentionally not installed automatically.
    return None

def disk_info():
    candidates=[]
    for p in psutil.disk_partitions(all=False):
        if platform.system()=='Windows' and 'cdrom' in p.opts.lower(): continue
        if platform.system()!='Windows' and (p.mountpoint.startswith(('/dev','/proc','/sys'))): continue
        try:
            u=psutil.disk_usage(p.mountpoint)
            if u.total>0: candidates.append((u.total,u,p.mountpoint))
        except Exception: pass
    if not candidates:
        u=psutil.disk_usage(os.path.abspath(os.sep)); return u,os.path.abspath(os.sep)
    # Report the largest fixed volume to keep payload small and consistent.
    _,u,m=max(candidates,key=lambda x:x[0]); return u,m

def sample():
    vm=psutil.virtual_memory(); du,mount=disk_info(); net=psutil.net_io_counters(); bat=None
    try: bat=psutil.sensors_battery()
    except Exception: pass
    manufacturer,model=hardware()
    return {'hostname':socket.gethostname(),'os':platform.system(),'os_version':platform.platform(), 'os_arch':platform.machine(), 'ip':primary_ip(),'username':getpass.getuser(),'manufacturer':manufacturer,'model':model,
      'cpu_percent':psutil.cpu_percent(interval=0.15),'cpu_count':psutil.cpu_count(logical=True) or 0,'cpu_temp_c':cpu_temperature(),
      'memory_percent':vm.percent,'memory_used_mb':round(vm.used/1048576,1),'memory_total_mb':round(vm.total/1048576,1),
      'disk_percent':du.percent,'disk_used_gb':round(du.used/1073741824,2),'disk_total_gb':round(du.total/1073741824,2),'disk_mount':mount,
      'uptime_seconds':max(0,time.time()-psutil.boot_time()),'network_sent_bytes':net.bytes_sent,'network_recv_bytes':net.bytes_recv,
      'battery_percent':round(bat.percent,1) if bat else None,'battery_plugged':bat.power_plugged if bat else None,'agent_version':VERSION}

def send(data):
    req=urllib.request.Request(SERVER+'/api/report',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+TOKEN},method='POST')
    with urllib.request.urlopen(req,timeout=TIMEOUT) as r: return r.status

if __name__=='__main__':
    print(f'PC Utility Monitor Agent {VERSION} -> {SERVER} | every {INTERVAL}s',flush=True)
    while True:
        start=time.monotonic()
        try: send(sample())
        except urllib.error.HTTPError as e: print(f'HTTP {e.code}: {e.read().decode(errors="replace")}',flush=True)
        except Exception as e: print(f'[{time.strftime("%F %T")}] send failed: {e}',flush=True)
        time.sleep(max(1,INTERVAL-(time.monotonic()-start)))
