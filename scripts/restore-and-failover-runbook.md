# MySQL restore and failover runbook

## Restore
1. Start a fresh MySQL VM in the db tier.
2. Attach an empty encrypted EBS data volume.
3. Restore: `gunzip -c backup.sql.gz | mysql -uroot campus`.
4. Run `SELECT COUNT(*) FROM campus.items;`.
5. Record start/end timestamps and duration.

## Failover
1. Stop MySQL on the primary.
2. Promote the replica: `STOP REPLICA; RESET REPLICA ALL; SET GLOBAL read_only=OFF`.
3. Update the app DB endpoint or DNS.
4. Run readiness and CRUD checks.
5. Record downtime and maximum replication lag.
