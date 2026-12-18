# CSS4005 Final Project Report

## 0. Cover

| Field | Value |
|---|---|
| Student Full name | Daurenuly Daulet |
| Student ID | S23068962 |
| Course / stream | CSS4005 (stream unconfirmed) |
| Track | AWS Academy Learner Lab |
| Region / zones | us-east-1; us-east-1a, us-east-1b |
| Repository | https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535 |
| Demo video | Local API demonstration supplied separately. AWS drill pending. |
| Verification date | 18 December 2026 |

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

**Verification on 18 December 2026.** The local suite passed 39 tests. Terraform validated the configuration and the AWS plan proposed 67 additions, no changes and no deletions. The lab profile authenticated successfully. The VPC query returned no matching Project tags. The video shows a local SQLite run. AWS recovery and failover times remain unmeasured.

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
  AppA --> K3S3[k3s agent]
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
- Consequences: lower cost and less duplicate routing capacity; NAT-zone loss may affect private egress.

**ADR-2: fixed three-node k3s**
- Context: personal variant requires `k3s-fixed-3-nodes`.
- Decision: one server plus two agents, spread across two AZs.
- Consequences: predictable cost and Terraform replacement; node capacity does not auto-scale.

**ADR-3: self-hosted MySQL**
- Context: variant mandates MySQL and forbids RDS.
- Decision: primary and replica on separate VMs and EBS volumes.
- Consequences: full operational control and lower service cost, with patching and failover effort.

**ADR-4: S3 storage and SSM**
- Context: attachments and secrets must survive restarts.
- Decision: private versioned S3 configured by a boto3 helper that avoids Object Lock APIs, SSM SecureString and the pre-existing lab instance profile.
- Consequences: SSM is cost-friendly and suitable for Learner Lab; rotation scripts and policy must remain explicit.

**ADR-5: ALB, Traefik and optional self-signed HTTPS**
- Context: no owned domain in the Learner Lab.
- Decision: ALB forwards to Traefik NodePort 30080; a script can import a short-lived self-signed ACM certificate for the ALB DNS name and Terraform can then enable port 443/HTTP redirect.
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
| app ingress | LB security group | NodePort 30080 | ALB reaches k3s nodes |
| k3s API | app SG | 6443 | cluster control traffic |
| DB ingress | app SG | 3306 | only app and replication traffic |
| k3s overlay and metrics | app SG | UDP 8472, TCP 10250 | Flannel and kubelet |
| DB replication | DB SG | TCP 3306 | replica connects to primary |
| DB NACL replies | external servers | TCP 32768-65535 | ephemeral Linux client ports, SG still filters |
| Egress | ALB to app, app to DB | 30080, 3306 | Traefik and MySQL |
| Egress | app and DB | TCP 80, 443 | package repositories and AWS APIs via NAT |
| Internal egress | app SG to itself | all | cluster networking |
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
- EC2 launch templates in compute_cluster and database supply bootstrap data and IMDSv2 settings. The instance definitions encrypt all five root disks.
- Fixed 3 EC2 instances: `t3.small`, one server and two agents.
- Separate EBS root volumes encrypted with gp3.
- Automatic security updates via `unattended-upgrades`.
- no public SSH; AWS SSM agent enabled and no private key in Terraform.
- no access keys or passwords in user data.
- deployment: 3 replicas, requests/limits, non-root UID 10001, both probes, topology spread.
- HPA minimum 2, maximum 6, CPU 50%.
- Traefik NodePort 30080, ClusterIP application service; Traefik Ingress; ALB.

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

Steady-load tool: `scripts/steady_load_test.py` writes request CSV, JSON summary, SVG chart and optional 10-second Kubernetes samples. The `--allow-self-signed` option is explicit and only skips certificate validation when selected. The new `scripts/cloud_acceptance.py` harness checks AWS auth, k3s node readiness, Deployment/HPA, ALB targets/endpoints, MySQL replica/password policy via read-only SSM queries, backup/snapshot freshness, ECR image presence, alarm definitions/states and recent CloudWatch log events; `--load-duration 300` adds the steady-load run. It writes results locally and does not create AWS resources. It has not been run against a live environment because no project resources exist; no cloud result is claimed.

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
- `app_rw`: SELECT/INSERT/UPDATE/DELETE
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

The proposed application policy is in deploy/iam/app-policy.json. Replace ACCOUNT_ID before use. LabInstanceProfile can grant additional rights. The application needs neither snapshot creation nor database administration. Rotate app_rw with MySQL dual passwords, update SSM and the Kubernetes Secret, restart pods gradually, test a fresh connection and discard the previous password only after all old sessions drain.

## 9. Containers and CI/CD

The Dockerfile uses a multi-stage build, UID 10001, upgraded packages and a healthcheck. GitHub Actions uses `aquasecurity/trivy-action@v0.36.0`. [CI run for 57b1ebf](https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535/actions/runs/50235544002) passed lint, 39 tests, Gitleaks, Terraform fmt/init/validate, Trivy IaC, Docker build and Trivy image scan. `build-push` was skipped because `AWS_DEPLOY_ENABLED` is not set; no ECR push, cluster deployment or rollback was performed. Earlier failed runs remain available in the Actions history. No successful cloud deployment is claimed.

The deployment script renders Kustomize once, injects the actual image and DB host, and refreshes a registry pull secret. A failed update requests rollout undo when a previous deployment exists. The runner needs private routing to the Kubernetes API. A hosted runner with kubeconfig alone cannot reach it. Renew the pull secret before token expiry for long runs.

Learner Lab credentials are temporary and supplied through GitHub Secrets/AWS CLI. The long-term design is GitHub OIDC to a least-privilege AWS role.

## 10. Security findings and scan status

| Check | Tool | Result | Risk/limitation | Status |
|---|---|---|---|---|
| secret scan | Gitleaks | local reachable-history/current-file scans: 0 findings; CI Gitleaks job passed | Only Git-tracked/current source scanned; rotate credentials disclosed elsewhere | Pass for scanned scope |
| image scan | Trivy | CI Docker build and CRITICAL-severity image scan passed | No ECR push or deployment | CI pass |
| IaC scan | Trivy config | CI scan passed after targeted exceptions described below | Public ALB, temporary HTTP bootstrap, outbound TCP 80/443 | Pass with documented exceptions |
| AWS-0131 | Trivy | High severity. Trivy could not detect encryption inherited from launch templates. | Explicit encrypted root disks on both instance resources | Fixed in 57b1ebf |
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

State must be protected with an S3/GCS-compatible remote backend outside git. Learner Lab state is not committed. GitHub Actions verified Terraform `fmt -check`, `init -backend=false`, `validate` and Trivy config. In the authenticated session, Terraform 1.9.8 `init -backend=false`, `validate` and a read-only `plan` also passed. The final plan was 67 to add, 0 to change, 0 to destroy. An earlier plan exposed a self-referential security-group egress rule; it was corrected to use `self = true`. No apply was run.

To reproduce the safe local and read-only checks (they do not create infrastructure):

```bash
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform validate
terraform -chdir=terraform plan -input=false
```

Do not run `apply` with the current $134.56/month estimate. Record future apply/teardown timings only if an approved compliant deployment is actually performed.

## 12. Monitoring and logging (configured, not live-verified)

The current CloudWatch dashboard configuration contains ALB request/5xx and target-latency widgets. It does not yet include Kubernetes pod/HPA metrics or MySQL replication/disk widgets. The app exposes `/metrics`, but it is not scraped by a deployed Prometheus agent in this configuration.

Terraform defines three node CPU alarms (>70%), an ALB 5xx alarm (>20 in a 60-second period), an unhealthy-target alarm, and a target p95 latency alarm. Fluent Bit is configured as a Kubernetes DaemonSet to ship container logs to the CloudWatch log group; the existing LabInstanceProfile must authorize CloudWatch Logs, and that access has not been checked. App logs include `request_id`, `method`, `path`, `status` and `duration_ms`. The acceptance harness validates alarm definitions/states and recent log events, but does not intentionally trigger alarms. No alarm was forced into ALARM/OK state and no live log delivery/query was observed.

Saved query example:

```text
fields @timestamp, request_id, method, path, status, duration_ms
| filter request_id = "<REQUEST_ID>"
| sort @timestamp asc
```

## 13. Availability, Well-Architected and cost

Zone drill: planned only; it has not been run. In a budget-approved deployment, drain the nodes in one AZ and verify pod rescheduling plus LB-ready traffic.

Well-Architected review
- Operational excellence. The CI workflow checks Python, Terraform and images. The acceptance script separates deployment checks from the destructive promotion drill.
- Security: private DB, NACL, SG chaining, SSM, non-root app and encrypted disks.
- Reliability. Loss of zone B leaves the server and one agent in A. Loss of A also removes the control plane, primary and NAT. Existing pods may serve cached traffic, but rescheduling and writes require recovery.
- Performance efficiency. Six pods request 1.5 vCPU and 1.5 GiB in total. One surge pod adds 250 millicores and 256 MiB. Check allocatable resources after k3s overhead before draining nodes.
- Cost optimization: one NAT, fixed nodes, lifecycle to STANDARD_IA and 30-day retention.
- Sustainability. Scaling back to two pods frees capacity for other workloads. Stopping the lab after evidence collection removes the idle VM hours that pod scaling alone cannot save.

The measured-by-script lower-bound estimate is **$134.56/month** for 730 hours: 3 t3.small k3s nodes, 2 t3.micro MySQL nodes, one NAT Gateway, one ALB, three public IPv4 addresses and 170 GB gp3. This excludes ALB LCU, NAT data, snapshots, transfer and taxes. It exceeds the variant cap by $94.56 before variable charges. Current Cost Explorer data was near zero net and the read-only inventory found no project resources; neither result establishes future deployed cost or available Learner Lab credit. The Learner Lab credit counter was unavailable and the Budgets API returned no budgets. The always-on design is not budget-compliant as configured; Terraform apply remains blocked. 

### Temporary classroom deployment estimate and teardown

The estimate script's hourly components are $0.1657/hour for five EC2 instances, NAT, ALB and three public IPv4 addresses. The 170 GB of gp3 is $13.60 per 30-day month, or about $0.01889/hour. This gives $0.74 for exactly four billable hours. AWS bills each partial NAT Gateway-hour and each partial ALB-hour as a full hour, so a four-hour wall-clock run with staggered creation/deletion is budgeted at approximately $0.82 for the fixed services. If the four-hour demo is allowed two additional hours for provisioning and teardown, budget about $1.19 for the fixed services, allowing one extra rounded hour for NAT/ALB/IP billing. EC2 and gp3 billing are time-prorated subject to AWS minimums.

The database bootstrap schedules snapshots hourly at minute 15 for two 20-GB data volumes. A six-hour resource window can cross up to seven snapshot times per volume. EBS snapshots store used blocks and subsequent snapshots are incremental, but a conservative full-volume calculation is 7 × 2 × 20 GB × $0.05/GB-month = **$14 per 30 days**. The fixed-resource plus snapshot planning subtotal is therefore **about $15.19**, before variable charges and S3/ECR/CloudWatch storage. AWS pricing references: [VPC/NAT and public IPv4](https://aws.amazon.com/vpc/pricing/), [Application Load Balancer](https://aws.amazon.com/elasticloadbalancing/pricing/), and [EBS volumes and snapshots](https://aws.amazon.com/ebs/pricing/). This is an estimate, not an actual bill or a hard AWS spending limit.

The Terraform gate now has distinct `always_on` and `ephemeral` modes. The always-on estimate remains $134.56/month and the variant cap remains $40; the gate rejects lowering either value to make apply pass. The ephemeral mode requires explicit `allow_paid_apply` and `ephemeral_run_approved` confirmations, a manually verified Learner Lab credit balance of at least $40, a known-cost estimate between $15.19 and $40, and a maximum six-hour duration. A local PowerShell runner displays the plan, requires typing `APPLY`, keeps a six-hour timer, supports early teardown, and attempts `terraform destroy` on exit/deadline. This is operator control, not an AWS-enforced spending limit: if the shell/host stops or Learner Lab credentials expire, cleanup can fail. The runner refuses to proceed when local Terraform state already contains managed resources. The current Learner Lab balance could not be read: AWS CLI does not expose it and the lab link redirected to a third-party Vocareum login without an authenticated course view. AWS Budgets returned no configured budgets, and Cost Explorer is delayed, so no hard AWS-side spend stop is verified. No apply was performed.

Teardown is not automatically complete for retention data. The snapshot cron is on the DB VMs, so it stops when Terraform destroys them; snapshots are not Terraform-managed and must be recorded, retained for 30 days, then deleted manually. The versioned S3 bucket's `destroy-if-empty` helper deliberately refuses deletion while object versions/delete markers exist; first save evidence locally, retain required backups/logs for 30 days, then clear expired versions/markers and rerun destroy. If an ECR image was pushed, delete that image before destroying the repository (the repository does not enable `force_delete`). Export any CloudWatch evidence before destroying its log group. Verify EC2, NAT, ALB, EIP, EBS, snapshots, S3 versions, ECR images and CloudWatch resources after teardown, and recheck billing after its reporting delay.



## 14. Reflection and further work

### Verification record

```text
ci-daulet-daurenuly-1535   /   18 December 2026   /   us-east-1
python -m pytest -q                 39 passed, 2 warnings in 2.07s
terraform -chdir=terraform validate  Success! The configuration is valid.
terraform -chdir=terraform plan      Plan: 67 to add, 0 to change, 0 to destroy.
GitHub Actions 50235544002          verify SUCCESS, container-scan SUCCESS, build-push SKIPPED
```

The local demonstration created Route 12 (HTTP 201), changed it to Route 12 Express, uploaded and retrieved times.txt, then deleted the route (204). The next GET returned 404. The password endpoint rejected a short input and accepted a 12-character mixed-case input with a digit and no symbol. The local database and filesystem isolate these tests from AWS.

### Lessons from the build

The repeat audit uncovered that passing Terraform validation was not evidence of an operational platform. The k3s bootstrap used IMDSv1 despite requiring IMDSv2; this was corrected in the repository. The authenticated plan caught a separate self-referential security-group egress rule, also corrected. S3 Object Lock and DLM were blocked in the prior Lab run; storage/snapshot fallbacks and MySQL replication are configured but remain untested. The current inventory is empty of project resources, and the always-on estimate exceeds the cap, so no apply was run.

Next steps: the separate ephemeral gate and local run wrapper are implemented, but remain closed until the Learner Lab portal shows at least $40 remaining credit and a responsible operator can monitor through teardown. Keep the $134.56/month estimate and $40 cap unchanged. If the run cannot be bounded and monitored, keep apply disabled and seek course-owner clarification. After explicit approval, verify IAM/S3/snapshot permissions and run the k3s, database, restore/failover, load, alarm and log drills. Remote state with locking and real-domain/trusted TLS also remain.

Sources:
- Course assignment and rubric PDFs
- AWS Learner Lab and free-tier guide
- AWS EC2, S3, ALB, SSM and CloudWatch documentation
- k3s, Kubernetes HPA and Traefik documentation
- MySQL validate_password documentation
- GitHub Actions, gitleaks and Trivy documentation
- AI assistants: OpenAI Codex for code review, fixes, local tests, the AWS plan, report and demo. Prior tools included Copilot SDK in VS Code for repository implementation and report drafting; all infrastructure values and submission details were reviewed against the personal variant.

