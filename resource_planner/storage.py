from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb


def save(dsn, data, result):
    """Один запуск — одна транзакция и отдельная версия учебного плана."""
    run_id = str(uuid4())
    with psycopg.connect(dsn) as conn:
        conn.execute((Path(__file__).parent.parent / "sql/schema.sql").read_text())
        conn.execute("INSERT INTO planning_run(id,horizon_minutes,source,result) VALUES(%s,%s,%s,%s)",
                     (run_id, data["horizon_minutes"], Jsonb(data), Jsonb(result)))
        for n in data["nodes"]:
            conn.execute("INSERT INTO node VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                         (run_id, n["id"], n["cpu"], n["ram_gb"], n["disk_gb"], n["idle_w"], n["peak_w"], n["enabled"]))
        for j in data["jobs"]:
            conn.execute("INSERT INTO job VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                         (run_id, j["id"], j["cpu"], j["ram_gb"], j["disk_gb"], j["duration_minutes"], j["release_minutes"], j["deadline_minutes"], j["priority"]))
        for r in result["recommendations"]:
            conn.execute("INSERT INTO recommendation VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                         (run_id, r["job_id"], r["node_id"], r["status"], r["start"], r["end"], r["reason"], True))
        for d in data["devices"]:
            conn.execute("INSERT INTO auxiliary_device VALUES(%s,%s,%s,%s,%s)",
                         (run_id,d["id"],d["count"],d["power_w"],d["hours"]))
    return run_id
