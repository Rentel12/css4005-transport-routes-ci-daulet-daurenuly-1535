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

## Architecture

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

Learner Lab temporary credentials must be exported in the shell where Terraform runs.

```bash
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_SESSION_TOKEN=...
terraform -chdir=terraform init
terraform -chdir=terraform apply
```

The supplied Terraform uses `LabInstanceProfile` and SSM SecureString fallback because IAM role creation is disabled in the Learner Lab.

## Security and operations

- Password policy: minimum 12 characters; symbol is not required
- MySQL policy: `validate_password.length=12`, `validate_password.policy=LOW`
- No SSH ingress in Terraform; use AWS Systems Manager Session Manager
- No access keys in user data, startup scripts, Docker images or git
- S3 bucket blocks public access, is versioned, encrypted and lifecycle-managed
- EBS disks are encrypted; snapshot retention is 30 days
- DB logical backups are uploaded to S3 on a schedule
- RPO: 1 hour; RTO: 1 hour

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
