# Demo recording and oral-defense rehearsal

## Before recording

- Only record after the deployment has been intentionally approved against the $40 cap and the current lab credits.
- Never display terminal history, AWS credentials, SSM secret values, Kubernetes Secret objects, `.tfstate`, `.env`, or GitHub Actions secret settings.
- Capture only commands that have actually succeeded. Label expected-but-unrun commands as a planned drill.
- A self-signed TLS certificate encrypts traffic but causes a browser trust warning; state that limitation.

## Temporary AWS deployment cost guard

No temporary deployment has been run. The current model is about $0.74 for exactly four billable hours; allow up to six hours total for provisioning, a four-hour demo, and teardown, with a fixed-resource estimate of about $1.19 after conservative hourly rounding. The hourly DB snapshot schedule can leave up to seven snapshots per 20-GB data volume during six hours; the conservative full-volume 30-day snapshot estimate is $14. The known subtotal is about $15.19 before NAT data, ALB LCUs, S3 backups/logs, ECR storage, transfer and taxes.

- The always-on estimate remains $134.56/month against the fixed $40 cap. The Terraform gate rejects any attempt to lower this estimate or monthly cap. `deployment_mode=ephemeral` is separate and also requires `allow_paid_apply=true`, `ephemeral_run_approved=true`, a verified portal balance of at least $40, a run estimate from $15.19 through $40, and a duration no longer than six hours.
- The Learner Lab balance could not be read by AWS CLI and the lab link redirected to a third-party Vocareum login page without an authenticated course view. No apply is authorized until the operator checks the portal manually immediately before launch. The $40 credit entry is an attestation, not an AWS hard stop; Cost Explorer is delayed and AWS Budgets returned no budgets.
- Run `.\scripts\run_ephemeral_demo.ps1 -LearnerLabCreditRemainingUsd <portal-balance> -ConfirmApply` in an interactive PowerShell window. It checks AWS auth and local Terraform state, displays a plan, requires typing `APPLY`, starts a six-hour timer before apply, allows early teardown with `D`, and attempts destroy in `finally` and at the cutoff.
- Keep that PowerShell process open and monitor the Learner Lab spend panel throughout. If Windows shuts down, the shell is terminated, or the lab credentials expire, its cleanup attempt may fail; this is not an AWS-enforced auto-destroy or hard spending cap. Do not launch unless an operator can remain responsible until destroy is verified.
- Keep the load test modest, avoid large uploads, capture evidence locally, and start teardown early enough to finish before the cutoff.
- Export CloudWatch logs and any evidence before destroy. If an ECR image was pushed, delete it before repository teardown; the Terraform ECR repository does not enable `force_delete`.
- Terraform's S3 cleanup helper refuses a bucket with object versions/delete markers. Preserve required backups/logs for 30 days, expect that bucket to remain after the first destroy, retain local Terraform state, then clear expired versions/markers and rerun destroy. Snapshot cron stops with the DB VMs; record snapshot IDs and arrange manual deletion after their 30-day retention.
- After teardown, verify EC2, NAT, ALB, EIPs, EBS volumes, retained snapshots, S3 versions, ECR and CloudWatch. Recheck billing after the reporting delay.

## 7-minute demo sequence

1. **0:00–0:45 — variant**: show `REPORT.md` variant table and explain prefix, CIDR, steady traffic, MySQL, fixed k3s, 50% HPA, 1 h RPO/RTO, $40 cap.
2. **0:45–1:45 — topology**: show architecture diagram and `terraform/modules/network/main.tf`; identify six subnet CIDRs, SG chaining and the DB NACL.
3. **1:45–2:45 — workload**: show `kubectl get nodes -L topology.kubernetes.io/zone`, `kubectl -n transport-routes get pods -o wide`, `kubectl -n transport-routes get hpa`, `/readyz` via the ALB.
4. **2:45–3:45 — data**: show `SHOW REPLICA STATUS\G`, MySQL password-policy variables, backup object time and a restore data check. Do not claim RPO/RTO until measured.
5. **3:45–4:45 — load**: run the steady test below while showing pod/HPA samples and the generated SVG/CSV.
6. **4:45–5:45 — self-healing**: delete one app pod, show its replacement and readiness; optionally drain one node only if remaining capacity is proven.
7. **5:45–7:00 — monitoring/cost**: show four alarm states, a request-id log query, actual billing/lab spend, and teardown proof.

## Windows desktop recording command

If FFmpeg with gdigrab is installed, start this in PowerShell before the demo; output goes to a local MP4:

```powershell
ffmpeg -f gdigrab -framerate 30 -i desktop -c:v libx264 -preset veryfast -pix_fmt yuv420p -t 600 demo-transport-routes.mp4
```

Alternatively use OBS Studio, select Display Capture, start recording, and stop after the 7-minute demo. Review the recording for credential leaks before sharing.

## Live steady-load run

From a host with network access to the ALB and a working kubeconfig:

```powershell
python scripts\steady_load_test.py --url http://ALB_DNS/readyz --rps 2 --duration 300 --capture-kubernetes --out evidence\steady-load
```

For HTTPS after ACM import:

```powershell
python scripts\steady_load_test.py --url https://ALB_DNS/readyz --rps 2 --duration 300 --capture-kubernetes --out evidence\steady-load
```

The script writes actual request CSV, Kubernetes samples, JSON summary and SVG chart. It does not create sample measurements by itself.

## Automated cloud acceptance run

After an approved deployment, run the read-only acceptance suite from the repository root:

```powershell
python scripts\cloud_acceptance.py --load-duration 300 --load-rps 2 --evidence-dir evidence\cloud-acceptance
```

For the self-signed HTTPS listener, run:

```powershell
python scripts\cloud_acceptance.py --url-scheme https --allow-self-signed --load-duration 300 --load-rps 2 --evidence-dir evidence\cloud-acceptance
```

The suite checks AWS authentication, three Ready k3s nodes, Deployment readiness, HPA CPU target 50%, ALB target health and endpoints, MySQL replica threads/lag and password policy via read-only SSM queries, one-hour logical-backup/snapshot freshness, ECR image presence, six CloudWatch alarm definitions/states and recent centralized logs. It stores a JSON summary and load evidence locally; it creates no AWS resources. It verifies alarm configuration/state, not alarm firing. Restore/failover remain separate, explicitly approved recovery drills because they change DB writer/data state; use `restore-and-failover-runbook.md` and record UTC timings rather than treating a smoke test as RPO/RTO proof.

## Fast run / demo / teardown commands

Run only after the portal credit check and explicit apply approval:

```powershell
terraform -chdir=terraform fmt -check -recursive
terraform -chdir=terraform plan -input=false
.\scripts\run_ephemeral_demo.ps1 -LearnerLabCreditRemainingUsd <portal-balance> -ConfirmApply
```

The wrapper performs another plan and requires typing `APPLY`. In a second terminal during the window, collect the post-deploy checks:

```powershell
python scripts\cloud_acceptance.py --load-duration 300 --load-rps 2 --evidence-dir evidence\cloud-acceptance
```

If HTTPS is configured with the temporary self-signed certificate, add `--url-scheme https --allow-self-signed`. Press `D` in the wrapper terminal to destroy immediately; otherwise it attempts destroy at six hours. If the wrapper exits unexpectedly or destroy fails, inspect the AWS inventory and run the interactive fallback:

```powershell
terraform -chdir=terraform destroy -input=false
terraform -chdir=terraform state list
```

Keep the local state until all tagged resources, retained snapshots, S3 object versions, ECR images and CloudWatch logs have been reviewed. The wrapper does not automatically delete retained backups/snapshots or guarantee cleanup after machine shutdown/credential expiry.

## Defense questions to rehearse

- Explain every HCL block in `terraform/modules/network/main.tf`, including why the private routes share one NAT and its availability/cost trade-off.
- Explain the difference between an EBS crash-consistent snapshot and a transaction-consistent `mysqldump`.
- Explain GTID-based MySQL async replication and the exact promotion steps; distinguish configured recovery from a measured RTO.
- Explain why the HPA target is 50% for steady traffic and why node count remains fixed at three.
- Explain how app settings build a MySQL URL from secret `DB_PASSWORD` and the private `DB_HOST`.
- Explain the Learner Lab SCP restriction around S3 Object Lock and DLM and how the CLI/Scheduled snapshot fallbacks differ.
- Explain the $134.56 lower-bound always-on estimate and why the $40 budget guard blocks apply until a compliant design and current credit check exist.
- Explain that a self-signed certificate protects the connection but is not publicly trusted.

## Suggested questions and concise answers

**Why does the always-on design exceed the $40 cap?**

The lower-bound estimate is $134.56/month before variable charges. Three `t3.small` k3s nodes, two `t3.micro` MySQL nodes, NAT, ALB, IPv4 and gp3 account for the estimate. The ephemeral estimate is a separate time window, not a claim that the 24/7 design fits.

**What does `ephemeral` change?**

It leaves the $40 monthly cap and $134.56/month estimate unchanged. Apply also requires explicit approvals, a manually checked Learner Lab balance of at least $40, a known-cost estimate no higher than $40 and a six-hour maximum. The PowerShell wrapper shows the plan, requires typing `APPLY`, and attempts teardown on `D` or at timeout.

**Does that guarantee the bill stays under $40?**

No. Learner Lab credit entry is a manual attestation, Cost Explorer is delayed, and there is no verified AWS hard spending stop. The known-cost estimate is about $15.19 including the conservative snapshot allowance; NAT/ALB usage, data, S3/ECR/logs and taxes can add cost. The operator must monitor the Lab panel and verify teardown.

**What is proven about RPO/RTO and failover?**

Nothing live yet. RPO/RTO are one-hour targets; replica/backup freshness can be checked by the acceptance suite, but restore and writer promotion require a separate controlled drill with measured UTC start/end times.

**What does the automated cloud suite do?**

It performs read-only AWS, Kubernetes, ALB, MySQL status, backup freshness, ECR, alarm-definition and recent-log checks. An optional 2-RPS, five-minute run produces measured CSV/JSON/SVG output. It does not create AWS resources or automatically fail over the database.

**Why use snapshots and S3 scripts rather than DLM/Object Lock?**

Learner Lab may block those APIs. The project uses hourly EBS snapshots and versioned, encrypted S3 without Object Lock; permissions and retention still need live verification.

**Why is TLS self-signed?**

There is no owned domain in the variant. A self-signed ACM certificate encrypts traffic but browsers do not trust it; the test harness only bypasses verification when explicitly asked.

**How are secrets protected?**

Terraform generates passwords into SSM SecureString; Kubernetes secrets are resolved at deploy time. Do not show credentials, secret values or Terraform state in a recording.
