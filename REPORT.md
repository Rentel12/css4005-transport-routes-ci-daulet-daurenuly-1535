# CSS4005 Final Project Report

## 0. Cover

| Field | Value |
|---|---|
| Student Full name | Daurenuly Daulet |
| Student ID | S23068962 |
| Course / stream | CSS4005-ENG-1 / ENG-2 |
| Track | AWS Academy Learner Lab |
| Region / zones | us-east-1; us-east-1a, us-east-1b |
| Repository | https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535 |
| Demo video | To be added after the live AWS drill |
| Submission date | Not submitted |

## Current audit status (read first)

This report distinguishes **implemented configuration**, **local checks**, **historical AWS evidence**, and **not tested in AWS**. No AWS credentials or active Learner Lab session were available for this repeat audit. No AWS apply was run, no paid resources were intentionally created, and no new AWS inventory or current billing check was possible. Consequently, this report does not claim that the current account has zero resources or that a full deployment is working.

The cost estimate is a lower-bound estimate of **$134.56/month** for the always-on topology, before variable charges, and exceeds the personal **$40/month** cap. The Terraform gate therefore blocks apply by default and continues to block when the estimate exceeds the cap. A full apply, live load test, restore/failover drill, alert firing, centralized log delivery, and actual-spend comparison remain unverified. Do not enable paid apply until the design is brought within budget and current lab credits/spend are reviewed.

Gitleaks found no findings in the reachable Git history or current tracked/untracked source files. This scan does not inspect chat history or local ignored Terraform state; any temporary AWS credentials previously disclosed outside the repository must still be rotated.

| Evidence class | Result |
|---|---|
| Current local code checks | 23 tests passed; Python lint/format/compile passed; Kubernetes/workflow YAML and shell syntax checked; cost estimator returned $134.56/month |
| Terraform | Terraform 1.9.8 `fmt -check`, `init -backend=false`, and `validate` passed locally; no AWS plan or apply |
| GitHub Actions | Run #5 passed `verify` (including Gitleaks, Terraform and Trivy IaC) and `container-scan` (Docker build + Trivy image scan); the AWS ECR push/deploy job was skipped intentionally |
| Learner Lab | No current authenticated AWS checks; prior run evidence is preserved below as historical |
| RPO/RTO, k3s, MySQL, TLS, alarms, logs, steady load | Configuration/runbooks exist; live operation and measurements are not verified |

## 1. Variant applied

| Field | My value | Where it is applied |
|---|---|---|
| theme | Transport routes | `APP_NAME=Transport routes`; route items are transport schedules/routes |
| resource_prefix | `ci-daulet-daurenuly-1535` | Terraform tags/names and `terraform/terraform.tfvars` |
| vpc_cidr | `10.184.0.0/16` | `terraform/modules/network/main.tf`: public 10.184.0.0/24, 10.184.1.0/24; app 10.184.16.0/24, 10.184.17.0/24; db 10.184.32.0/24, 10.184.33.0/24 |
| traffic_pattern | steady | fixed three k3s nodes and a constant-RPS load-test tool; no live load run |
| rpo | 1 h | hourly EBS snapshot fallback and logical backup are configured; neither cadence nor data recovery has been live-verified |
| rto | 1 h | restore/failover runbook exists; no timed restore or failover evidence exists |
| monthly_budget_usd | 40 | AWS budget module and `terraform.tfvars` |
| db_engine | MySQL | self-hosted MySQL primary/replica configuration in DB subnets; engine version not verified on a running host |
| clickhouse_required | no | no ClickHouse service or `CLICKHOUSE_URL` |
| cluster | k3s-fixed-3-nodes | one k3s server and two agents in two app subnets |
| hpa_cpu_target | 50% | `deploy/kubernetes/hpa.yaml` |
| password_min_length | 12 | app config, MySQL validate_password and CI test |
| password_require_symbol | no | app policy permits passwords without symbols; MySQL LOW policy |
| alert_cpu_pct | 70% | Terraform CloudWatch CPU alarm |
| alert_5xx_per_min | 20 | Terraform CloudWatch ALB 5xx alarm |
| backup_retention_days | 30 | S3 lifecycle and scheduled EBS snapshot cleanup configuration |

## 2. Architecture

### 2.1 Diagram

```mermaid
flowchart TD
  Internet -->|80/443| ALB
  subgraph AZA[us-east-1a]
    PublicA[Public subnet 10.184.0.0/24]
    AppA[App subnet 10.184.16.0/24]
    DBA[DB subnet 10.184.32.0/24]
  end
  subgraph AZB[us-east-1b]
    PublicB[Public subnet 10.184.1.0/24]
    AppB[App subnet 10.184.17.0/24]
    DBB[DB subnet 10.184.33.0/24]
  end
  ALB[ALB] --> AppA
  ALB --> AppB
  AppA --> K3S1[k3s server]
  AppB --> K3S2[k3s agent]
  AppB --> K3S3[k3s agent]
  K3S1 --> Primary[(MySQL primary)]
  K3S2 --> Primary
  K3S1 --> Replica[(MySQL replica)]
  DBA --> Primary
  DBB --> Replica
  Primary -. async replication .-> Replica
  K3S1 --> S3[S3 versioned private bucket]
  K3S1 --> SSM[SSM SecureString]
  GitHub[GitHub Actions + OIDC/Secrets] --> ECR[ECR immutable images]
  ECR --> K3S1
  Prometheus[Prometheus/Grafana/CloudWatch] --> K3S1
```

### 2.2 Shared responsibility

AWS operates physical infrastructure, availability-zone hardware and managed LB primitives. The project owner operates AMI patching, k3s, MySQL primary/replica, app configuration, secrets, backups, monitoring and incident response. Self-hosting MySQL moves OS patching, replication, snapshot integrity, restore testing and failover onto the project.

### 2.3 Architecture Decision Records

**ADR-1: single NAT**
- Context: three-tier private networking and a 40 USD cap.
- Decision: one NAT Gateway in public subnet 10.184.0.0/24 for app and db egress.
- Alternatives: two NAT gateways or no NAT.
- Consequences: lower cost and less duplicate routing capacity; NAT-zone loss may affect private egress.

**ADR-2: fixed three-node k3s**
- Context: personal variant requires `k3s-fixed-3-nodes`.
- Decision: one server plus two agents, spread across two AZs.
- Alternatives: autoscaled k3s, managed EKS.
- Consequences: predictable cost and Terraform replacement; node capacity does not auto-scale.

**ADR-3: self-hosted MySQL**
- Context: variant mandates MySQL and forbids RDS.
- Decision: primary and replica on separate VMs and EBS volumes.
- Alternatives: PostgreSQL or managed RDS.
- Consequences: full operational control and lower service cost, with patching and failover effort.

**ADR-4: S3 storage and SSM**
- Context: attachments and secrets must survive restarts.
- Decision: private versioned S3 configured by a boto3 helper that avoids Object Lock APIs, SSM SecureString and the pre-existing lab instance profile.
- Alternatives: local volumes, Secrets Manager.
- Consequences: SSM is cost-friendly and suitable for Learner Lab; rotation scripts and policy must remain explicit.

**ADR-5: ALB, Traefik and optional self-signed HTTPS**
- Context: no owned domain in the Learner Lab.
- Decision: ALB forwards to Traefik NodePort 30080; a script can import a short-lived self-signed ACM certificate for the ALB DNS name and Terraform can then enable port 443/HTTP redirect.
- Alternatives: public-trust certificate on a domain, or HTTP-only lab mode.
- Consequences: self-signed TLS encrypts traffic but browsers will warn; the script and listener are not deployed or live-verified.

## 3. Networking

| Tier | Zone | CIDR | Route |
|---|---|---|---|
| public | us-east-1a | 10.184.0.0/24 | IGW; NAT |
| public | us-east-1b | 10.184.1.0/24 | IGW |
| app | us-east-1a | 10.184.16.0/24 | private RT to NAT |
| app | us-east-1b | 10.184.17.0/24 | private RT to NAT |
| db | us-east-1a | 10.184.32.0/24 | private RT to NAT |
| db | us-east-1b | 10.184.33.0/24 | private RT to NAT |

| Rule | Source | Port | Reason |
|---|---|---|---|
| LB ingress | 0.0.0.0/0 | 80/443 | public web entry point |
| app ingress | LB security group | NodePort 30000-32767 | ALB reaches k3s nodes |
| k3s API | app SG | 6443 | cluster control traffic |
| DB ingress | app SG | 3306 | only app and replication traffic |
| DB NACL | app/db CIDRs | 3306 | second-layer DB isolation |
| SSH | none | 22 | excluded; SSM Session Manager used |

DB internet reachability test:

```bash
nc -vz PUBLIC_IP 3306
# expected: connection refused or timeout
nc -vz PRIMARY_PRIVATE_IP 3306
# from app node expected: open
```

Exact implementation: `terraform/modules/network/main.tf` and `terraform/modules/security/main.tf`.

## 4. Compute, Linux and Kubernetes (configured, not live-verified)

- Ubuntu 24.04 AMI from the Canonical SSM parameter.
- Fixed 3 EC2 instances: `t3.small`, one server and two agents.
- Separate EBS root volumes encrypted with gp3.
- Automatic security updates via `unattended-upgrades`.
- no public SSH; AWS SSM agent enabled and no private key in Terraform.
- no access keys or passwords in user data.
- deployment: 3 replicas, requests/limits, non-root UID 10001, both probes, topology spread.
- HPA minimum 2, maximum 6, CPU 50%.
- Service NodePort 30080; Traefik Ingress; ALB.

Collect live evidence after an approved deployment:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n transport-routes get pods -o wide
kubectl -n transport-routes get hpa
kubectl -n transport-routes rollout history deployment/transport-routes
systemctl status k3s k3s-agent
ss -tulpn
```

## 5. Load balancing, TLS and auto scaling

The configured ALB spans both public subnets, targets Traefik NodePort 30080 on the three nodes, and checks `/readyz`. The app Service is ClusterIP; Traefik routes the Ingress to it. Pod HPA target is 50%. The fixed cluster does not autoscale nodes. None of the ALB, targets, routing, HPA behavior, or endpoint checks have been exercised in the current audit.

HTTPS support is implemented but opt-in: after obtaining ALB DNS, run `python scripts/import_self_signed_acm.py ALB_DNS_NAME us-east-1`, then set `tls_certificate_arn` and apply only after budget approval. This imports a self-signed 90-day certificate whose key is held in memory; TLS/browser trust was not tested. With no certificate ARN, the configured listener remains HTTP-only.

Steady-load tool: `scripts/steady_load_test.py` writes request CSV, JSON summary, SVG chart and optional 10-second Kubernetes samples. It has not been run against a live endpoint; no load graph or performance result is claimed.

Drill:

```bash
kubectl -n transport-routes delete pod -l app=transport-routes
kubectl cordon NODE && kubectl drain NODE --ignore-daemonsets --delete-emptydir-data
```

## 6. Storage (configuration only)

The `terraform_data` local provisioner calls `scripts/manage_s3_bucket.py` to configure the bucket without Object Lock API calls. The following settings are intended; S3 permissions and resulting bucket configuration have not been verified in Learner Lab:
- Block Public Access
- versioning enabled
- AES256 encryption
- STANDARD_IA transition after 30 days
- noncurrent version expiration at 30 days; logical MySQL backup expiration at 30 days
- ECR image repository with immutable tags and scan-on-push

Attachment presigned endpoint (not live-tested):

`GET /api/items/{id}/attachment-url`

It returns an S3 URL with `ExpiresIn=300`. DB disks are separate gp3 volumes; a cron fallback requests hourly snapshots and deletes completed snapshots older than 30 days. Snapshot IAM permissions, cron execution, snapshot consistency and restore have not been verified.

## 7. Self-hosted database (bootstrap configured, not live-verified)

Two MySQL VMs are configured for DB subnets across two zones. The primary and replica use separate encrypted EBS volumes. User data is intended to configure GTID async replication and a dedicated replication account; the replica is configured read-only. User-data completion, `SHOW REPLICA STATUS`, lag, read-only status and application DB writes were not verified.

Roles:
- `admin`: schema owner
- `app_rw`: SELECT/INSERT/UPDATE/DELETE/CREATE/ALTER/INDEX
- `app_ro`: SELECT only
- `repl`: replication only

`validate_password.length=12` and `policy=LOW` are configured to match the variant: no symbol requirement. The app password policy has a local test; the MySQL component and policy have not been run against an engine.

The app `/api/admin/check-password` accepts 12-character passwords without symbols and rejects common passwords.

Logical backups are configured to run hourly with `mysqldump --single-transaction`, gzip and upload to S3. EBS snapshots are also configured hourly. These are intended recovery mechanisms, not measured RPO guarantees. Restore and failover steps are in `scripts/restore-and-failover-runbook.md`; no restore/failover test was performed.

| Item | Managed RDS/Cloud SQL | Self-hosted |
|---|---|---|
| patching | provider-managed | project responsibility |
| backups | automated managed | scripts + DLM |
| failover | one feature/API | manual replication promotion |
| cost | higher predictable service cost | VM and disk cost |
| control | less engine/control-plane access | full access |

## 8. Identity and secrets

Learner Lab limitation: IAM role creation is unavailable. Terraform therefore uses the existing `LabInstanceProfile`. In a real account, the ideal policy would allow only ECR pull, S3 operations on `${PREFIX}-data/items/*`, SSM reads for `/ci-daulet-daurenuly-1535/*`, and CloudWatch log writes.

Secrets generated by Terraform (therefore also present in Terraform state; state must be protected):
- `SECRET_KEY`
- MySQL admin, app_rw, app_ro and replication passwords

They are stored in SSM SecureString and fetched at boot/deploy. Kubernetes Secret creation uses `scripts/deploy_kubernetes.py` or `scripts/create_kubernetes_secret.py`; secret values are sent through stdin rather than process arguments. Neither SSM IAM access nor Kubernetes secret delivery was verified in a live environment.

## 9. Containers and CI/CD

The Dockerfile uses a multi-stage build, UID 10001, upgraded packages and a healthcheck. GitHub Actions uses `aquasecurity/trivy-action@v0.36.0`. Run [#5](https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535/actions/runs/50172232396) passed lint, 23 tests, Gitleaks, Terraform fmt/init/validate, Trivy IaC, Docker build and Trivy image scan. `build-push` was skipped because `AWS_DEPLOY_ENABLED` is not set; no ECR push, cluster deployment or rollback was performed. Earlier failed runs remain available in the Actions history. No successful cloud deployment is claimed.

Learner Lab credentials are temporary and supplied through GitHub Secrets/AWS CLI. The long-term design is GitHub OIDC to a least-privilege AWS role.

## 10. Security findings and scan status

| Check | Tool | Result | Risk/limitation | Status |
|---|---|---|---|---|
| secret scan | Gitleaks | local reachable-history/current-file scans: 0 findings; CI Gitleaks job passed | Only Git-tracked/current source scanned; rotate credentials disclosed elsewhere | Pass for scanned scope |
| image scan | Trivy | CI Docker build and CRITICAL-severity image scan passed | No ECR push or deployment | CI pass |
| IaC scan | Trivy config | CI scan passed after targeted exceptions described below | Public ALB, temporary HTTP bootstrap, outbound TCP 80/443 | Pass with documented exceptions |
| password | app tests | 12-character/minimum/no-symbol app policy tested locally; MySQL not tested | MySQL component remains unverified | Partial |
| network | Terraform | private DB, SG/NACL and no SSH configured; no AWS reachability test | Public ALB and NAT egress exceptions | Not live-verified |
| storage | Python helper | private access, encryption, versioning and lifecycle configured; Lab permissions unverified | S3 API permissions unknown | Not live-verified |
| IAM | AWS IAM | uses existing LabInstanceProfile; actual permissions unavailable | Least-privilege policy not inspected in this audit | Pending |
| TLS | ALB/ACM | self-signed import/listener path implemented; not deployed | Temporary HTTP bootstrap; browser trust warning | Pending |

The Trivy exceptions are intentional and narrow, but are not zero-risk findings: `AVD-AWS-0053` accepts the public ALB required as the internet entry point; `AVD-AWS-0054` accepts the temporary HTTP listener needed for the first ALB-DNS/self-signed-ACM bootstrap; `AVD-AWS-0104` accepts app/DB outbound TCP 80/443 through NAT for OS bootstrap and AWS service APIs. The ALB drops invalid headers, emits S3 access logs, and its security group only allows web ingress; app/DB groups do not have unrestricted all-port egress. To remove the egress exception, use budget-approved private service endpoints and a pre-baked image; do not broaden the current rules.

## 11. Infrastructure as Code

Terraform modules:

```text
terraform/
  providers.tf
  variables.tf
  terraform.tfvars
  main.tf
  modules/
    network/
    security/
    storage/
    compute_cluster/
    database/
    loadbalancer/
    monitoring/
    budget/
```

State must be protected with an S3/GCS-compatible remote backend outside git. Learner Lab state is not committed. The passing Actions run verified Terraform `fmt -check`, `init -backend=false`, `validate` and Trivy config; no AWS plan/apply was run.

After checking the budget, current lab credit and explicit approval (the present estimate exceeds the cap, so the gate will fail), validation-only commands are:

```bash
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform validate
```

Do not run `apply` with the current $134.56/month estimate. Record future apply/teardown timings only if an approved compliant deployment is actually performed.

## 12. Monitoring and logging (configured, not live-verified)

The current CloudWatch dashboard configuration contains ALB request/5xx and target-latency widgets. It does not yet include Kubernetes pod/HPA metrics or MySQL replication/disk widgets. The app exposes `/metrics`, but it is not scraped by a deployed Prometheus agent in this configuration.

Terraform defines three node CPU alarms (>70%), an ALB 5xx alarm (>20 in a 60-second period), an unhealthy-target alarm, and a target p95 latency alarm. Fluent Bit is configured as a Kubernetes DaemonSet to ship container logs to the CloudWatch log group; the existing LabInstanceProfile must authorize CloudWatch Logs, and that access has not been checked. App logs include `request_id`, `method`, `path`, `status` and `duration_ms`. No alarm was forced into ALARM/OK state and no log delivery/query was observed.

Saved query example:

```text
fields @timestamp, request_id, method, path, status, duration_ms
| filter request_id = "<REQUEST_ID>"
| sort @timestamp asc
```

## 13. Availability, Well-Architected and cost

Zone drill: planned only; it has not been run. In a budget-approved deployment, drain the nodes in one AZ and verify pod rescheduling plus LB-ready traffic.

Well-Architected:
- Operational excellence: scripts, CI, runbooks and IaC.
- Security: private DB, NACL, SG chaining, SSM, non-root app and encrypted disks.
- Reliability: replicas, HPA, backups, replication and drills.
- Performance efficiency: steady-capacity fixed nodes and HPA target 50.
- Cost optimization: one NAT, fixed nodes, lifecycle to STANDARD_IA and 30-day retention.
- Sustainability: small EC2 classes and minimum necessary fixed capacity.

The measured-by-script lower-bound estimate is **$134.56/month** for 730 hours: 3 t3.small k3s nodes, 2 t3.micro MySQL nodes, one NAT Gateway, one ALB, three public IPv4 addresses and 170 GB gp3. This excludes ALB LCU, NAT data, snapshots, transfer and taxes. It exceeds the variant cap by $94.56 before variable charges. No actual spend/billing view was available; actual monthly cost is **unknown**. Therefore the design is not budget-compliant as configured and Terraform apply is blocked. Do not claim a cost cap pass.

Cost optimizations:
1. one NAT instead of two
2. fixed 3-node k3s instead of managed EKS
3. single private app tier with no extra bastion
4. S3 lifecycle and snapshots retained 30 days
5. teardown after grading

## 14. Reflection and further work

The repeat audit uncovered that passing Terraform validation was not evidence of an operational platform. The k3s bootstrap used IMDSv1 despite requiring IMDSv2; this was corrected in the repository. The audit also found gaps between planned services and live proof: S3 Object Lock and DLM were blocked in the prior Lab run; storage/snapshot fallbacks and MySQL replication are now configured but remain untested. Budget constraints prevent a safe apply.

Next steps: obtain a compliant sub-$40 architecture or an explicit budget exception; check current Learner Lab credits and inventory; run CI; verify IAM/S3/snapshot permissions; deploy only with authorization; execute the k3s, database, restore/failover, load, alarm and log drills; and update evidence with timestamps and measured results. Remote state with locking and real-domain/trusted TLS also remain.

Sources:
- Course assignment and rubric PDFs
- AWS Learner Lab and free-tier guide
- AWS EC2, S3, ALB, SSM and CloudWatch documentation
- k3s, Kubernetes HPA and Traefik documentation
- MySQL validate_password documentation
- GitHub Actions, gitleaks and Trivy documentation
- AI assistants: Copilot SDK in VS Code for repository implementation and report drafting; all infrastructure values and submission details were reviewed against the personal variant.

## 15. Historical Learner Lab evidence from an earlier run

The following is retained from the earlier deployment attempt and is **not a fresh result from this audit**:

| Check | Result |
|---|---|
| AWS region/account | `us-east-1`; account identifier withheld from this report |
| Terraform formatting/initialization | passed |
| Terraform validation | passed |
| Terraform plan | passed: 46 resources planned |
| S3 | bucket creation blocked by Learner Lab explicit deny on `s3:GetBucketObjectLockConfiguration` |
| DLM | blocked by `dlm:TagResource` deny |
| Budget | Learner Lab budget resource created but notifications require a subscriber; report uses lab spend counter |
| Partial apply | Earlier notes recorded VPC, subnets, NAT, ALB, k3s/DB instances and alarms created before policy failures |
| Teardown | Earlier notes recorded `terraform destroy -refresh=false -auto-approve` completed |
| Terraform state | Earlier notes recorded `terraform state list` returned no resources; not rechecked now |

The earlier result motivated the boto3 S3 helper (no Object Lock API) and scheduled snapshot fallback (no DLM). Neither fallback has been verified against current Learner Lab permissions. Current resource inventory, current state, current lab credit/spend, full apply, deletion status, RPO/RTO, cluster health, backups, HTTPS, alarms, and centralized log delivery are all **not verified**.

## 16. Audit evidence to collect before submission

Do not fill this table with expected values. Add captured output and timestamps after the corresponding approved checks:

| Requirement | Evidence required | Current result |
|---|---|---|
| CI | [GitHub Actions run #5](https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535/actions/runs/50172232396) | verify + container-scan passed; ECR/deploy skipped |
| Terraform apply | full apply log and resource inventory | not run; blocked by cost gate |
| 3-node k3s / ALB / HPA | `kubectl get nodes`, pods, HPA; ALB target health and `/readyz` | not tested |
| MySQL | primary/replica status, password policy and test write/read | not tested |
| Backup/restore | S3 object times, snapshot IDs, restored DB content and durations | not tested |
| RPO / RTO | backup age and timed recovery/failover log | not measured |
| HTTPS | certificate ARN, listener config, HTTPS response/browser warning | not tested |
| Steady load | tool-generated CSV/JSON/SVG and pod/HPA samples | not run |
| Alerts/logs | four alarm transitions and CloudWatch log query output | not tested |
| Budget | Learner Lab spend/credit and post-deploy billing estimate | unavailable |
| Git history | Gitleaks history and current tracked/untracked-file scans | clean (0 findings); CI Gitleaks passed |
| Cleanup | AWS inventory after teardown and Terraform state list | not rechecked |

Recording instructions and oral-defense prompts are in `scripts/demo-defense.md`. Restore/failover commands are in `scripts/restore-and-failover-runbook.md`. The self-signed certificate and load-test scripts are operational tools, not evidence that their corresponding cloud tests have passed.

## 17. Official rubric cross-check

The public course rubric assigns 20 points to the report (R1–R12), 8 to presentation/demo, and 12 to oral defense. No grade is predicted here: rubric levels require evidence, and several required cloud demonstrations have not been performed.

| Rubric area | Current implementation/evidence | Audit status |
|---|---|---|
| R1 Variant + architecture (2) | Variant table, diagram, shared responsibility and 5 ADRs; deployment evidence absent | Documented; live evidence missing |
| R2 Networking (2) | 3 tiers × 2 zones, SG references and DB NACL configured | DB unreachable test not run |
| R3 Compute/Linux (1) | Startup scripts, non-root app, SSM path, no public SSH | VM hardening not live-verified |
| R4 Kubernetes (3) | Fixed three-node plan, manifests, HPA 50%, probes, spread and rolling update | Cluster/node/zone drills not run |
| R5 Load balancing/scaling (2) | ALB→Traefik NodePort→Ingress→ClusterIP path and steady-load tool configured | ALB/HPA/load graph/HTTPS/self-healing not tested |
| R6 Storage (1) | S3 helper, lifecycle/versioning/encryption, signed URLs, DB disks and snapshot fallback configured | Learner Lab permissions and backup evidence missing |
| R7 Self-hosted DB (3) | MySQL primary/replica bootstrap, three application/replication roles, password policy and backups configured | Role denial tests, replication, restore, failover, RPO/RTO not demonstrated |
| R8 IAM/secrets (2) | Existing LabInstanceProfile and SSM design documented; no secrets in application manifests | IAM permissions not checked; remote/locked Terraform state not configured |
| R9 Containers/CI/CD (1) | GitHub run #5 built/scanned the image; ECR push/deploy is opt-in and readiness-gated | CI verified; no push/deploy/rollback evidence |
| R10 Security (1) | GitHub run #5 Gitleaks, Trivy IaC/image and password tests passed; local history/current-file scans clean | Pass with the documented Trivy exceptions |
| R11 IaC (1) | Terraform modules and fmt/validate; apply is budget-gated | No protected remote state or timed destroy/apply |
| R12 Monitoring/HA/cost (1) | CPU/5xx/unhealthy/p95 alarms, ALB dashboard, log shipper and cost estimator configured | Alarm transitions, log query, zone drill, actual spend, budget alert and teardown proof unavailable |
| Presentation/demo (8) | Updated slides and a ≤10-minute recording/runbook outline | No cloud demo/video; presentation should disclose unverified items |
| Oral defense (12) | Demo-defense prompts and file/decision explanations provided | Must be rehearsed by student; no defense result can be claimed |

Rubric source: [official CSS4005 RUBRIC.md](https://github.com/weeebdev-edu/css4005/blob/main/final-project/RUBRIC.md), cross-checked with the [official assignment PDF](https://weeebdev-edu.github.io/css4005/pdfs/final-project.pdf).
