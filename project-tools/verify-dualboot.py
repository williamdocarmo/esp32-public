import json,time,urllib.request,urllib.error
from pathlib import Path
root=Path(__file__).resolve().parents[1]
op=urllib.request.build_opener(urllib.request.ProxyHandler({}))
key=(root/'backups/20261106-131014-painel/api-key').read_text().strip()
report={}
def req(path,data=None):
 r=urllib.request.Request('http://192.168.1.50:8088'+path,data=data,headers={'X-Backup-Key':key})
 with op.open(r,timeout=5) as f:return f.read().decode()
def status():return json.loads(req('/console',b'status').removeprefix('@status '))
def wait(fn,check):
 stop=time.monotonic()+50
 while time.monotonic()<stop:
  try:
   value=fn()
   if check(value):return value
  except (OSError,ValueError):pass
  time.sleep(.5)
 raise RuntimeError('Device state did not reach expected condition')
report['hermes_before']=wait(status,lambda s:s.get('paired') and s.get('firmware')=='0.5.0-fnk-dual.1')
assert not report['hermes_before']['microphone_open']
req('/panel',b'')
report['panel_selected']=wait(lambda:json.loads(req('/info')),lambda s:s.get('project')=='Painel')
assert report['panel_selected']['boot_menu'] is False
req('/boot-choice?project=menu',b'')
report['panel_menu']=json.loads(req('/info'))
assert report['panel_menu']['boot_menu'] is True
req('/boot-choice?project=Painel',b'')
report['panel_chosen']=json.loads(req('/info'))
assert report['panel_chosen']['boot_menu'] is False
req('/hermes',b'')
report['hermes_return']=wait(status,lambda s:s.get('paired') and s.get('firmware')=='0.5.0-fnk-dual.1')
assert not report['hermes_return']['microphone_open'] and not report['hermes_return']['call_active']
req('/console',b'project menu')
report['hermes_menu']=wait(status,lambda s:s.get('boot_menu') is True)
try:req('/console',b'call on');raise AssertionError('Call accepted before project choice')
except urllib.error.HTTPError as e:assert e.code==400
start=time.monotonic()
time.sleep(35)
report['menu_still_waiting']=status()
report['wait_seconds']=round(time.monotonic()-start,1)
assert report['menu_still_waiting']['boot_menu'] and not report['menu_still_waiting']['microphone_open']
p=root/'firmwares/dualboot-validation.json';p.write_text(json.dumps(report,indent=2)+'\n');p.chmod(0o600)
print(json.dumps(report,indent=2),flush=True)
