SELECT job_id,node_id,status,start_min,end_min FROM recommendation ORDER BY job_id;
SELECT status,count(*) FROM recommendation GROUP BY status ORDER BY status;
BEGIN;
UPDATE job SET priority=3 WHERE id='job-01';
SELECT id,priority FROM job WHERE id='job-01';
ROLLBACK;
SELECT id,priority FROM job WHERE id='job-01';
