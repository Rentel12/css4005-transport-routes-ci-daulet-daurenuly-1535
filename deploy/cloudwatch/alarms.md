# CloudWatch alarm definitions

- CPU utilization on fixed k3s nodes: alarm above 70 percent for 10 minutes.
- ALB HTTP 5xx count: alarm above 20 requests in 1 minute.
- Unhealthy target hosts: AWS/ApplicationELB `UnHealthyHostCount` greater than 0.
- DB disk usage: custom `DiskUsedPercent` greater than 85 percent.
- DB replication lag: custom `Seconds_Behind_Master` greater than 60 seconds.
