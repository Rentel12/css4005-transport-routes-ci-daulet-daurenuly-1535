# Transport routes

Public repository: https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535

CSS4005 cloud infrastructure final project for Daurenuly Daulet (`S23068962`).

- Resource prefix: `ci-daulet-daurenuly-1535`
- Track: AWS, prepared for AWS Academy Learner Lab
- Region: `us-east-1`
- VPC CIDR: `10.184.0.0/16`
- Database: self-hosted MySQL primary + replica
- Kubernetes: fixed 3-node k3s cluster across two zones
- HPA CPU target: 50%
- Budget: USD 40/month
- ClickHouse: not required

## Audit status

This repository contains the intended infrastructure and operational runbooks; it is not evidence of a current running AWS environment. The earlier audit passed 23 tests. Current focused checks passed 27 tests, Ruff check/format, Terraform 1.9.8 `fmt`, `init -backend=false`, `validate`, and read-only plans for both deployment modes (62 to add, 0 to change, 0 to destroy). On 2026-12-18, AWS CLI authentication succeeded in `us-east-1`; current read-only inventory found no prefix-matched project EC2, NAT, ALB, EBS volumes/snapshots, S3, ECR, or CloudWatch log groups; no apply was run. Latest Actions run #9 passed Python tests and Gitleaks but failed `terraform fmt`; `main.tf` was formatted and validated locally. A new CI run will verify the corrected commit.

The lower-bound always-on estimate is USD 134.56/month, above the fixed USD 40 variant cap. A four-hour temporary run models at about $0.74 for fixed resources, or about $15.19 including a six-hour window and a conservative 30-day snapshot allowance, before variable charges. Cost Explorer returned near-zero amounts for the current period and the Budgets API returned no budgets. The Learner Lab portal balance could not be read, so actual spend under $40 is not guaranteed. The separate `ephemeral` Terraform mode preserves the $134.56/month estimate, requires the full $40 cap to be available as manually verified credit, and rejects windows over six hours. `scripts/run_ephemeral_demo.ps1` adds an operator-held timer and teardown attempt; neither is an AWS-enforced spend stop, and the runner must remain open with valid credentials through destroy. RPO/RTO, k3s, ALB, HPA, database replication/restore, HTTPS, alarms and centralized logs are targets/configuration, not live-tested results.

## Architecture

Planned topology (cloud deployment not currently verified):

```mermaid
flowchart LR
  U[Internet] --> ALB[ALB in 2 public subnets]
  ALB --> K3S[k3s fixed 3 nodes in app subnets]
  K3S --> DB1[(MySQL primary)]
  DB1 --> DB2[(MySQL replica)]
  K3S --> S3[(S3 data bucket)]
  K3S --> SSM[SSM SecureString]
  GH[GitHub Actions] --> ECR[ECR immutable image]
  GH --> K3S
  CW[CloudWatch] --> ALB
  CW --> K3S
```

## Repository layout

- `app/`: FastAPI application, MySQL support, S3/S3 presigned URLs and password checker
- `terraform/`: AWS networking, compute, database, storage, security, LB and monitoring modules
- `deploy/kubernetes/`: Deployment, probes, topology spread, HPA, Service and Ingress
- `deploy/local/`: local Prometheus/Grafana
- `scripts/`: k3s bootstrap, MySQL initialization, backup and drill runbooks
- `.github/workflows/ci.yml`: lint, test, secret scan, Terraform validation, image scan and deploy
- `REPORT.md`: graded report and evidence map
- `scripts/demo-defense.md`: safe recording steps and oral-defense rehearsal

## Deploy locally

```bash
cp .env.example .env
docker compose --profile mysql up --build
curl http://localhost:8000/readyz
```

## Validate

```bash
make venv
make test
make lint
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform init -backend=false
terraform -chdir=terraform validate
kubectl apply --dry-run=client -k deploy/kubernetes
```

## Deploy AWS

**Do not use the `always_on` mode with the current estimate:** it exceeds the $40 cap and the safety gate will block apply. A separate temporary mode is available only after confirming at least $40 of current Learner Lab credit in the portal and explicitly approving the six-hour run. The portal balance was not accessible during this audit; no apply is approved. Never paste temporary credentials into source code, command history, logs, or chat; use the approved AWS credential/session mechanism.

```bash
terraform -chdir=terraform init
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform validate
```

The supplied Terraform uses `LabInstanceProfile` and SSM SecureString because IAM role creation may be disabled in the Learner Lab. S3 bucket setup avoids Object Lock APIs; scheduled EBS snapshots are the DLM alternative. These fallbacks still require permission checks in the active lab.

For a time-boxed run, review the plan then use the interactive wrapper from PowerShell:

```powershell
.\scripts\run_ephemeral_demo.ps1 -LearnerLabCreditRemainingUsd <portal-balance> -ConfirmApply
```

Keep the wrapper running, monitor the Learner Lab spend panel, press `D` to destroy early, and keep the AWS session valid through teardown. If the process or machine stops, or credentials expire, automatic cleanup is not guaranteed. The wrapper refuses a non-empty local Terraform state and attempts `terraform destroy` on normal exit/deadline; it is not an AWS-side hard spending cap.

## Security and operations

- Password policy: minimum 12 characters; symbol is not required
- MySQL policy: `validate_password.length=12`, `validate_password.policy=LOW`
- No SSH ingress in Terraform; use AWS Systems Manager Session Manager
- No access keys in user data, startup scripts, Docker images or git
- S3 bucket blocks public access, is versioned, encrypted and lifecycle-managed
- EBS disks are encrypted; snapshot retention is 30 days
- DB logical backups are uploaded to S3 on a schedule
- RPO target: 1 hour; RTO target: 1 hour; neither has been measured in a live restore/failover drill
- GitHub Actions run #7 passed verify and Docker build/Trivy image scan; ECR push/deploy was intentionally skipped. Run #9's format failure is fixed locally; CI for the next commit is pending
- `python scripts/cloud_acceptance.py` runs read-only post-deployment checks for AWS auth, k3s, Deployment/HPA, ALB, MySQL replication/password policy, S3 backup RPO, snapshots, ECR, alarms and centralized logs; `--load-duration 300` adds the steady-load evidence run
- `python scripts/cloud_acceptance.py --url-scheme https --allow-self-signed --load-duration 300 --load-rps 2` also checks the explicitly self-signed HTTPS listener and produces steady-load evidence
- Restore and failover are intentionally separate recovery drills because they alter data/writer state; follow `scripts/restore-and-failover-runbook.md` only after explicit approval
- Gitleaks history/current-file scan: zero findings locally

## Evidence commands

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n transport-routes get pods -o wide
kubectl -n transport-routes get hpa
kubectl -n transport-routes rollout history deployment/transport-routes
kubectl -n transport-routes get deploy,pods,svc,hpa
ss -tulpn
curl -I http://ALB_DNS/readyz
```
