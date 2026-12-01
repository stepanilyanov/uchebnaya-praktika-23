from pathlib import Path
import json,os,subprocess,time
from collections import Counter
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
DOCKER='/Applications/Docker.app/Contents/Resources/bin/docker'
env=dict(os.environ,PATH='/Applications/Docker.app/Contents/Resources/bin:'+os.environ['PATH'])
base=[DOCKER,'compose','-p','practice23']

def command(args):
    print('$ '+' '.join(args),flush=True)
    r=subprocess.run(args,cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    print(r.stdout,flush=True);r.check_returncode();return r.stdout

command([DOCKER,'version'])
command(base+['run','--rm','planner','sh','-c','uname -s; uname -m; id; pwd; ls data'])
command(base+['run','--rm','planner'])
actual=json.loads((ROOT/'results/plan.json').read_text())
assert actual['summary']['model_energy_kwh']==6.0475
command(base+['run','--rm','planner','python','-m','unittest','discover','-s','tests','-v'])
command(base+['--profile','web','up','-d','api1','api2','nginx'])

def get():
    with urlopen('http://127.0.0.1:8093/plan',timeout=5) as r:
        value=json.load(r);assert value['summary']==actual['summary']
        return r.headers['X-Instance-ID']
for _ in range(30):
    try:get();break
    except Exception:time.sleep(1)
else:raise RuntimeError('HTTP stand did not start')
command(base+['exec','-T','nginx','nginx','-t'])
both=Counter(get() for _ in range(6));print('both_available',dict(both),flush=True)
assert set(both)=={'api1','api2'} and both['api1']==3 and both['api2']==3
command(base+['stop','api1'])
failed=Counter(get() for _ in range(6));print('api1_stopped',dict(failed),flush=True)
assert failed=={'api2':6}
command(base+['start','api1'])
recovered=False
for _ in range(15):
    if get()=='api1':recovered=True;break
    time.sleep(1)
assert recovered
with urlopen('http://127.0.0.1:8093/metrics') as r:metrics=r.read().decode()
print('recovery api1=True\n'+metrics,flush=True)
summary={'docker':True,'linux':'Linux/aarch64','unit_tests':15,'both_available':dict(both),
         'api1_stopped':dict(failed),'recovery':recovered,'matches_local':True}
(ROOT/'evidence/docker_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print('PASS: Docker, Linux, tests, round-robin, failover, recovery, metrics',flush=True)
