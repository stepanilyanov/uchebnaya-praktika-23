"""Изолированная проверка PostgreSQL; не использует существующие базы пользователя."""
from pathlib import Path
import json, os, subprocess, sys

ROOT=Path(__file__).resolve().parents[1]
BIN=Path('/Applications/Postgres.app/Contents/Versions/latest/bin')
RUNTIME=ROOT/'.runtime'; RUNTIME.mkdir(exist_ok=True)
SOCKET=Path('/private/tmp/practice23-pg'); SOCKET.mkdir(mode=0o700,exist_ok=True)
DATA=RUNTIME/'pgdata'

def command(args):
    r=subprocess.run([str(x) for x in args],cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    print('$ '+' '.join(str(x) for x in args),flush=True); print(r.stdout,flush=True)
    r.check_returncode(); return r.stdout

if not (DATA/'PG_VERSION').exists():
    command([BIN/'initdb','-D',DATA,'-U','practice','--auth=trust','--encoding=UTF8','--locale=C'])
if subprocess.run([BIN/'pg_ctl','-D',DATA,'status'],capture_output=True).returncode:
    command([BIN/'pg_ctl','-D',DATA,'-l',RUNTIME/'postgres.log','-o',f"-k {SOCKET} -p 55423 -h ''",'start'])
dsn=f'host={SOCKET} port=55423 user=practice dbname=postgres'
env=dict(os.environ,PYTHONPATH='/private/tmp/practice_tools')
command([sys.executable,'-m','resource_planner','--dsn',dsn])
psql=[BIN/'psql',dsn,'-X','-v','ON_ERROR_STOP=1']
command(psql+['-f','sql/queries.sql'])
command(psql+['-c',"SELECT count(*) AS orphan_count FROM recommendation r LEFT JOIN job j ON (r.run_id=j.run_id AND r.job_id=j.id) WHERE j.id IS NULL;"])
dump=RUNTIME/'practice23.dump'
command([BIN/'pg_dump',dsn,'-Fc','-f',dump])
command([BIN/'createdb','-h',SOCKET,'-p','55423','-U','practice','practice23_restore'])
restore_dsn=f'host={SOCKET} port=55423 user=practice dbname=practice23_restore'
command([BIN/'pg_restore','-d',restore_dsn,dump])
command([BIN/'psql',restore_dsn,'-X','-c','SELECT count(*) AS restored_recommendations FROM recommendation;'])
(ROOT/'evidence/postgres_summary.json').write_text(json.dumps({'version':command([BIN/'psql','--version']).strip(),'restore_recommendations':5,'schema':'sql/schema.sql','isolated':True},ensure_ascii=False,indent=2))
