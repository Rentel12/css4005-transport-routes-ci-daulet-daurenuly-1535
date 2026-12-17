# Demo recording and oral-defense rehearsal

## Before recording

- Only record after the deployment has been intentionally approved against the $40 cap and the current lab credits.
- Never display terminal history, AWS credentials, SSM secret values, Kubernetes Secret objects, `.tfstate`, `.env`, or GitHub Actions secret settings.
- Capture only commands that have actually succeeded. Label expected-but-unrun commands as a planned drill.
- A self-signed TLS certificate encrypts traffic but causes a browser trust warning; state that limitation.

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

## Defense questions to rehearse

- Explain every HCL block in `terraform/modules/network/main.tf`, including why the private routes share one NAT and its availability/cost trade-off.
- Explain the difference between an EBS crash-consistent snapshot and a transaction-consistent `mysqldump`.
- Explain GTID-based MySQL async replication and the exact promotion steps; distinguish configured recovery from a measured RTO.
- Explain why the HPA target is 50% for steady traffic and why node count remains fixed at three.
- Explain how app settings build a MySQL URL from secret `DB_PASSWORD` and the private `DB_HOST`.
- Explain the Learner Lab SCP restriction around S3 Object Lock and DLM and how the CLI/Scheduled snapshot fallbacks differ.
- Explain the $134.56 lower-bound always-on estimate and why the $40 budget guard blocks apply until a compliant design and current credit check exist.
- Explain that a self-signed certificate protects the connection but is not publicly trusted.
