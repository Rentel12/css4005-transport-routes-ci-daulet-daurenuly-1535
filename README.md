# Transport routes

[![CI](https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535/actions/workflows/ci.yml/badge.svg)](https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535/actions/workflows/ci.yml)

A route directory for transport schedules and timetable attachments. The FastAPI service runs locally with Compose. Terraform defines a two-zone AWS Academy deployment with three fixed k3s nodes, a MySQL primary and replica, and private S3 storage.

[Report](REPORT.pdf) · [Slides](PRESENTATION.pptx) · [Variant](terraform/terraform.tfvars) · [Recovery procedure](scripts/restore-and-failover-runbook.md)

**Verification, 18 December 2026.** All 39 local tests passed. [GitHub Actions](https://github.com/Rentel12/css4005-transport-routes-ci-daulet-daurenuly-1535/actions/runs/50235544002) passed verification and the image scan. The deployment job was disabled. The authenticated Terraform plan proposed 67 additions, zero changes and zero deletions. AWS deployment and recovery measurements remain outstanding. The always-on estimate of $134.56 per month exceeds the $40 cap. Keep paid provisioning disabled until the cost and credit checks in the deployment section are satisfied.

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
  GH -. private runner .-> K3S
  ALB --> CW[CloudWatch]
  K3S --> CW
```

## Repository layout

- `app/`: FastAPI application, MySQL support, S3 presigned URLs and password checker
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
- See the CI badge for live results. Deployment requires explicit configuration and a runner with private access to the cluster API.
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
