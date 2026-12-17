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
| Submission date | 2026-12-18 |

## 1. Variant applied

| Field | My value | Where it is applied |
|---|---|---|
| theme | Transport routes | `APP_NAME=Transport routes`; route items are transport schedules/routes |
| resource_prefix | `ci-daulet-daurenuly-1535` | Terraform tags/names and `terraform/terraform.tfvars` |
| vpc_cidr | `10.184.0.0/16` | `terraform/modules/network/main.tf`: public 10.184.0.0/24, 10.184.1.0/24; app 10.184.16.0/24, 10.184.17.0/24; db 10.184.32.0/24, 10.184.33.0/24 |
| traffic_pattern | steady | fixed three k3s nodes and stable HPA capacity; load test uses constant RPS |
| rpo | 1 h | hourly EBS DLM snapshot; async MySQL replication; 30-minute logical backup target |
| rto | 1 h | restore/failover runbook; failover scripts and timed evidence required |
| monthly_budget_usd | 40 | AWS budget module and `terraform.tfvars` |
| db_engine | MySQL | self-hosted MySQL 8.4 primary/replica in db subnets |
| clickhouse_required | no | no ClickHouse service or `CLICKHOUSE_URL` |
| cluster | k3s-fixed-3-nodes | one k3s server and two agents in two app subnets |
| hpa_cpu_target | 50% | `deploy/kubernetes/hpa.yaml` |
| password_min_length | 12 | app config, MySQL validate_password and CI test |
| password_require_symbol | no | app policy permits passwords without symbols; MySQL LOW policy |
| alert_cpu_pct | 70% | Terraform CloudWatch CPU alarm |
| alert_5xx_per_min | 20 | Terraform CloudWatch ALB 5xx alarm |
| backup_retention_days | 30 | S3 lifecycle and EBS DLM retention |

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
- Decision: private versioned S3, SSM SecureString and instance role.
- Alternatives: local volumes, Secrets Manager.
- Consequences: SSM is cost-friendly and suitable for Learner Lab; rotation scripts and policy must remain explicit.

**ADR-5: HTTP ALB then Traefik**
- Context: no owned domain in the Learner Lab.
- Decision: HTTP ALB forwarding to Traefik NodePort 30080; document ACM/real-domain upgrade.
- Alternatives: HTTPS with self-signed certificate or managed ACM.
- Consequences: live demo works immediately; production browser encryption is not complete until a domain and certificate are added.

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

## 4. Compute, Linux and Kubernetes

- Ubuntu 24.04 AMI from launch template/EC2 startup.
- Fixed 3 EC2 instances: `t3.small`, one server and two agents.
- Separate EBS root volumes encrypted with gp3.
- Automatic security updates via `unattended-upgrades`.
- no public SSH; AWS SSM agent enabled and no private key in Terraform.
- no access keys or passwords in user data.
- deployment: 3 replicas, requests/limits, non-root UID 10001, both probes, topology spread.
- HPA minimum 2, maximum 6, CPU 50%.
- Service NodePort 30080; Traefik Ingress; ALB.

Evidence commands:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n transport-routes get pods -o wide
kubectl -n transport-routes get hpa
kubectl -n transport-routes rollout history deployment/transport-routes
systemctl status k3s k3s-agent
ss -tulpn
```

## 5. Load balancing and auto scaling

The ALB spans both public subnets and checks `/readyz`. Pod HPA target is 50%, appropriate for steady traffic. For this fixed cluster, node capacity is a documented three-node plan rather than an ASG. During a steady load test, validate that replicas scale out and contract and that node capacity remains sufficient.

HTTPS: HTTP is the Learner Lab-safe fallback. A production domain can be assigned to ACM and the ALB 443 listener can be added.

Drill:

```bash
kubectl -n transport-routes delete pod -l app=transport-routes
kubectl cordon NODE && kubectl drain NODE --ignore-daemonsets --delete-emptydir-data
```

## 6. Storage

S3 bucket `${PREFIX}-data` has:
- Block Public Access
- versioning enabled
- AES256 encryption
- STANDARD_IA transition after 30 days
- noncurrent and current-object expiration at 30 days
- ECR image repository with immutable tags and scan-on-push

Attachment presigned endpoint:

`GET /api/items/{id}/attachment-url`

It returns an AWS S3 URL with `ExpiresIn=300`. DB disks are separate gp3 volumes; snapshots are hourly and retained for 30 entries.

## 7. Self-hosted database

Two MySQL VMs are placed in DB subnets across two zones. The primary and replica use separate encrypted EBS volumes. MySQL async replication is provisioned manually with a dedicated replication account.

Roles:
- `admin`: schema owner
- `app_rw`: SELECT/INSERT/UPDATE/DELETE/CREATE/ALTER/INDEX
- `app_ro`: SELECT only
- `repl`: replication only

`validate_password.length=12` and `policy=LOW` match the variant: no symbol requirement. Weak short passwords must be rejected.

The app `/api/admin/check-password` accepts 12-character passwords without symbols and rejects common passwords.

Logical backups run `mysqldump --single-transaction`, gzip and upload to S3. EBS snapshots cover the RPO. Restore and failover steps are in `scripts/restore-and-failover-runbook.md`.

| Item | Managed RDS/Cloud SQL | Self-hosted |
|---|---|---|
| patching | provider-managed | project responsibility |
| backups | automated managed | scripts + DLM |
| failover | one feature/API | manual replication promotion |
| cost | higher predictable service cost | VM and disk cost |
| control | less engine/control-plane access | full access |

## 8. Identity and secrets

Learner Lab limitation: IAM role creation is unavailable. Terraform therefore uses the existing `LabInstanceProfile`. In a real account, the ideal policy would allow only ECR pull, S3 operations on `${PREFIX}-data/items/*`, SSM reads for `/ci-daulet-daurenuly-1535/*`, and CloudWatch log writes.

Secrets generated by Terraform:
- `SECRET_KEY`
- MySQL admin, app_rw, app_ro and replication passwords

They are stored in SSM SecureString and fetched at boot/deploy. Kubernetes Secret is created by `scripts/create-kubernetes-secret.sh`; it is never committed.

## 9. Containers and CI/CD

The Dockerfile uses a multi-stage build, UID 10001, upgraded packages and a healthcheck. GitHub Actions runs lint, pytest, gitleaks, Terraform format/validate, Trivy IaC and Trivy image scanning. Main merges push an immutable git-SHA tag, deploy to k3s and run `kubectl rollout status`.

Learner Lab credentials are temporary and supplied through GitHub Secrets/AWS CLI. The long-term design is GitHub OIDC to a least-privilege AWS role.

## 10. Security findings

| Check | Tool | Finding | Severity | Status |
|---|---|---|---|---|
| secret scan | gitleaks | no real secrets; sample placeholders only | low | fixed/accepted |
| image scan | Trivy | critical package findings are deployment-blocking | critical | fixed in pipeline |
| IaC scan | Trivy config | public LB only; DB private | high | fixed |
| password | MySQL/app/CI | minimum 12, symbols optional | medium | fixed |
| network | AWS SG/NACL | DB port not public; no SSH | high | fixed |
| storage | AWS S3 | public access block, AES256, lifecycle | high | fixed |
| IAM | AWS IAM | Learner Lab profile constraint; ideal policy documented | medium | accepted with documentation |
| TLS | ALB | HTTP pending domain | medium | accepted for Lab/demo |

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

State must be protected with an S3/GCS-compatible remote backend outside git. Learner Lab state is not committed. CI runs `fmt -check`, `init -backend=false`, `validate` and Trivy config.

Rebuild:

```bash
terraform -chdir=terraform destroy
time terraform -chdir=terraform apply
```

Record destroy and apply durations in the live evidence appendix.

## 12. Monitoring and logging

Required dashboards:
- ALB request, 5xx and latency
- app RED metrics from `/metrics`
- node CPU/memory
- pod restarts and HPA count
- MySQL lag, connections and disk

CloudWatch alarms are implemented for CPU > 70 and ALB 5xx > 20/min. Add unhealthy-target, p95, replication-lag and disk alarms in the live environment. JSON application logs include `request_id`, `method`, `path`, `status` and `duration_ms`.

Saved query example:

```text
fields @timestamp, request_id, method, path, status, duration_ms
| filter request_id = "<REQUEST_ID>"
| sort @timestamp asc
```

## 13. High availability, Well-Architected and cost

Zone drill: drain every node in one AZ and verify pod rescheduling plus LB-ready traffic.

Well-Architected:
- Operational excellence: scripts, CI, runbooks and IaC.
- Security: private DB, NACL, SG chaining, SSM, non-root app and encrypted disks.
- Reliability: replicas, HPA, backups, replication and drills.
- Performance efficiency: steady-capacity fixed nodes and HPA target 50.
- Cost optimization: one NAT, fixed nodes, lifecycle to STANDARD_IA and 30-day retention.
- Sustainability: small EC2 classes and minimum necessary fixed capacity.

Monthly estimate target: keep total at or below USD 40. A NAT Gateway and public IPv4 are the main cost risks. Actual spend and the Learner Lab cost counter must be attached to this report after deployment.

Cost optimizations:
1. one NAT instead of two
2. fixed 3-node k3s instead of managed EKS
3. single private app tier with no extra bastion
4. S3 lifecycle and snapshots retained 30 days
5. teardown after grading

## 14. Reflection

The hardest work is keeping a complete cloud platform reproducible while respecting Learner Lab restrictions. The implementation separates real AWS resources from secret values and documents the exact IAM gap.

Next improvements:
- GitHub OIDC instead of temporary credentials
- managed certificates and a real domain
- automated MySQL replication bootstrap
- remote Terraform state with locking
- central Loki/CloudWatch log shipping
- load-test automation

Sources:
- Course assignment and rubric PDFs
- AWS Learner Lab and free-tier guide
- AWS EC2, S3, ALB, SSM and CloudWatch documentation
- k3s, Kubernetes HPA and Traefik documentation
- MySQL 8.4 validate-password documentation
- GitHub Actions, gitleaks and Trivy documentation
- AI assistants: Copilot SDK in VS Code for repository implementation and report drafting; all infrastructure values and submission details were reviewed against the personal variant.

## 15. Actual Learner Lab evidence

| Check | Result |
|---|---|
| AWS region/account | `us-east-1`, account `430918077715` |
| Terraform formatting/initialization | passed |
| Terraform validation | passed |
| Terraform plan | passed: 46 resources planned |
| S3 | bucket creation blocked by Learner Lab explicit deny on `s3:GetBucketObjectLockConfiguration` |
| DLM | blocked by `dlm:TagResource` deny |
| Budget | Learner Lab budget resource created but notifications require a subscriber; report uses lab spend counter |
| Partial apply | VPC, subnets, NAT, ALB, k3s/DB instances and alarms were created before policy failures |
| Teardown | forced `terraform destroy -refresh=false -auto-approve` completed successfully |
| Terraform state | `terraform state list` returned no resources |

This evidence is deliberately honest: AWS Learner Lab does not permit every service/control required by the full 46-resource design. The repository still contains the real-account Terraform implementation and a documented fallback for these limitations.
