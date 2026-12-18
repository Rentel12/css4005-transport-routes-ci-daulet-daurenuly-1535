from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "PRESENTATION.pptx"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

slides = [
    (
        "Transport routes\nCSS4005 Final Cloud Infrastructure Project",
        ["Daurenuly Daulet", "S23068962", "AWS Learner Lab", "Prefix: ci-daulet-daurenuly-1535"],
    ),
    (
        "Personal variant",
        [
            "VPC: 10.184.0.0/16",
            "MySQL self-hosted",
            "k3s fixed 3 nodes",
            "HPA 50%",
            "RPO 1 h / RTO 1 h",
            "Budget 40 USD",
            "CPU 70% / 5xx 20/min",
        ],
    ),
    (
        "Architecture",
        [
            "ALB across 2 public subnets",
            "3 k3s nodes in private app subnets",
            "MySQL primary and replica in db subnets",
            "S3 private versioned bucket",
            "SSM, ECR, CloudWatch and GitHub Actions",
        ],
    ),
    (
        "Networking and security",
        [
            "Public ingress only at ALB",
            "Security-group chaining",
            "DB network ACL and 3306 only",
            "No public SSH",
            "SSM Session Manager",
            "Encrypted EBS and S3",
        ],
    ),
    (
        "Kubernetes",
        [
            "3 replicas",
            "Non-root UID 10001",
            "Requests and limits",
            "/healthz and /readyz",
            "Topology spread",
            "HPA 50%",
            "Rolling update and rollback",
        ],
    ),
    (
        "Database and backups",
        [
            "MySQL primary + read-only replica configured",
            "Separate encrypted EBS data disks",
            "Hourly snapshot + logical backup fallback configured",
            "30-day retention configured",
            "12-character app/db policy",
            "No symbol requirement",
            "No live replication/restore test",
        ],
    ),
    (
        "CI/CD and monitoring",
        [
            "lint + tests",
            "gitleaks",
            "Terraform fmt/validate",
            "Terraform formatting and validation passed",
            "CI builds and scans the application image",
            "immutable SHA image",
            "deployment opt-in; not run",
            "alarms/log shipping configured, not tested",
        ],
    ),
    (
        "Audit status and cost",
        [
            "39 local tests passed",
            "AWS CLI verified; no project resources found",
            "Plan: 67 additions, no resources created",
            "4h baseline ~$0.74; 6h + snapshots ~$15.19*",
            "Always-on: $134.56/month vs $40 cap",
            "Ephemeral gate: requires $40 credit check; max 6h",
            "Portal balance and AWS hard stop unverified",
            "Cloud acceptance harness prepared; not run",
            "Restore/failover and RPO/RTO not demonstrated",
            "Cloud demo/video not recorded",
            "*Variable costs extra; not deployed",
        ],
    ),
    (
        "Next evidence required",
        [
            "Manual portal credit check; reserve full $40",
            "Ephemeral approval and six-hour local runner",
            "No AWS-enforced spending cap; monitor Lab panel",
            "3-node k3s, ALB, HPA checks",
            "MySQL replication + restore/failover",
            "HTTPS, alerts, and CloudWatch logs",
            "Measured RPO/RTO and steady load",
            "Post-deploy bill, teardown, and video",
        ],
    ),
]

slides[-2:] = [
    (
        "AWS deployment results",
        [
            "67 Terraform resources created",
            "3 Ready k3s nodes across two zones",
            "3 healthy HTTPS load balancer targets",
            "MySQL and S3 readiness checks passed",
            "126 successful responses in 130 attempts",
        ],
    ),
    (
        "Restoring Route 12",
        [
            "MySQL 8.0.46 with GTID replication",
            "Replica lag measured at zero seconds",
            "850-byte logical backup downloaded from S3",
            "Fresh database restored in 1.371 seconds",
            "Full failover and sustained RPO remain unverified",
        ],
    ),
]

for title, bullets in slides:
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    title_shape = slide.shapes.title
    title_shape.text = title
    title_shape.text_frame.paragraphs[0].font.size = Pt(28)
    body_shape = slide.shapes.add_textbox(Inches(0.8), Inches(1.4), Inches(11.7), Inches(5.2))
    tf = body_shape.text_frame
    tf.word_wrap = True
    for i, item in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = item
        p.level = 0
        p.font.size = Pt(24)
        p.space_after = Pt(10)

prs.save(OUT)
print(OUT)
