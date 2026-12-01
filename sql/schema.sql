CREATE TABLE IF NOT EXISTS planning_run (
    id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT current_timestamp,
    horizon_minutes integer NOT NULL CHECK(horizon_minutes > 0),
    source jsonb NOT NULL,
    result jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS node (
    run_id uuid NOT NULL REFERENCES planning_run(id) ON DELETE CASCADE,
    id text NOT NULL,
    cpu integer NOT NULL CHECK(cpu > 0),
    ram_gb numeric NOT NULL CHECK(ram_gb > 0),
    disk_gb numeric NOT NULL CHECK(disk_gb > 0),
    idle_w numeric NOT NULL CHECK(idle_w >= 0),
    peak_w numeric NOT NULL CHECK(peak_w >= idle_w),
    enabled boolean NOT NULL,
    PRIMARY KEY(run_id, id)
);
CREATE TABLE IF NOT EXISTS job (
    run_id uuid NOT NULL REFERENCES planning_run(id) ON DELETE CASCADE,
    id text NOT NULL,
    cpu integer NOT NULL CHECK(cpu > 0),
    ram_gb numeric NOT NULL CHECK(ram_gb > 0),
    disk_gb numeric NOT NULL CHECK(disk_gb > 0),
    duration_minutes integer NOT NULL CHECK(duration_minutes > 0),
    release_minutes integer NOT NULL CHECK(release_minutes >= 0),
    deadline_minutes integer NOT NULL CHECK(deadline_minutes > release_minutes),
    priority integer NOT NULL CHECK(priority BETWEEN 1 AND 3),
    PRIMARY KEY(run_id,id)
);
CREATE TABLE IF NOT EXISTS recommendation (
    run_id uuid NOT NULL,
    job_id text NOT NULL,
    node_id text,
    status text NOT NULL CHECK(status IN ('proposed','no_capacity')),
    start_min integer,
    end_min integer,
    reason text NOT NULL,
    requires_approval boolean NOT NULL DEFAULT true,
    PRIMARY KEY(run_id,job_id),
    FOREIGN KEY(run_id,job_id) REFERENCES job(run_id,id) ON DELETE CASCADE,
    FOREIGN KEY(run_id,node_id) REFERENCES node(run_id,id),
    CHECK((status='proposed' AND node_id IS NOT NULL AND start_min IS NOT NULL AND end_min IS NOT NULL AND start_min >= 0 AND end_min > start_min)
       OR (status='no_capacity' AND node_id IS NULL AND start_min IS NULL AND end_min IS NULL))
);
CREATE TABLE IF NOT EXISTS auxiliary_device (
    run_id uuid NOT NULL REFERENCES planning_run(id) ON DELETE CASCADE,
    id text NOT NULL,
    count integer NOT NULL CHECK(count > 0),
    power_w numeric NOT NULL CHECK(power_w >= 0),
    hours numeric NOT NULL CHECK(hours >= 0),
    PRIMARY KEY(run_id,id)
);
