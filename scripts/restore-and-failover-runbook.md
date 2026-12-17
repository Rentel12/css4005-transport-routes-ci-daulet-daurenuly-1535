# MySQL restore and failover runbook

These are execution steps, not completed evidence. Record UTC timestamps and command output before claiming RPO/RTO.

## Logical restore drill

1. Select the most recent S3 object and record its `LastModified` timestamp:
   `aws s3api list-objects-v2 --bucket ci-daulet-daurenuly-1535-data --prefix logical/mysql/ --query 'sort_by(Contents,&LastModified)[-1]'`
2. Record `start=$(date -u +%FT%TZ)` and download to a new, empty restore VM:
   `aws s3 cp s3://ci-daulet-daurenuly-1535-data/logical/mysql/OBJECT.sql.gz /tmp/restore.sql.gz`
3. Create a test database and restore:
   `mysql --defaults-extra-file=/root/.my.cnf -e 'CREATE DATABASE restore_check'`
   `gzip -dc /tmp/restore.sql.gz | mysql --defaults-extra-file=/root/.my.cnf restore_check`
4. Verify data:
   `mysql --defaults-extra-file=/root/.my.cnf -NBe 'SHOW TABLES FROM restore_check'`
5. Record end time and duration. Compare against RTO <= 60 minutes and dump age <= 60 minutes (RPO).
6. Preserve command output, dump object timestamp and data-check output under `evidence/restore/`.

## Replica health check

On the replica via Session Manager:

```sql
SHOW REPLICA STATUS\G
SELECT @@read_only, @@super_read_only;
```

Record `Seconds_Behind_Source`, `Replica_IO_Running`, `Replica_SQL_Running` and GTID executed sets. A zero lag at one instant does not prove a one-hour RPO; retain timestamped samples.

## Controlled failover drill

1. Stop app write traffic or use a planned maintenance window; record UTC start.
2. Capture replica status and verify both replica threads are running and lag is below 60 seconds.
3. Stop MySQL on the primary through Session Manager.
4. On replica, remove persistent read-only settings with `sudo sed -i '/^read_only=ON$/d; /^super_read_only=ON$/d' /etc/mysql/mysql.conf.d/99-transport-routes.cnf`, then promote with `STOP REPLICA; RESET REPLICA ALL; SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;`.
5. Update `/ci-daulet-daurenuly-1535/mysql/primary-private-ip` in SSM to the promoted node address.
6. Update the app ConfigMap `DB_HOST`, roll out the Deployment and wait for every readiness probe.
7. Test `GET /readyz`, create/read a route item, and record first successful write time.
8. Record downtime and compare to RTO <= 60 minutes. Compare the last pre-failure committed item with replica data and the last backup for RPO.
9. Keep old-primary fencing and re-seeding instructions in the evidence. Never start the old primary as a writer before re-seeding.

## Restore and failover result

Not executed in the current audited environment: the authenticated read-only inventory found no project cluster, and no apply was run. Do not substitute estimates for measured durations.
