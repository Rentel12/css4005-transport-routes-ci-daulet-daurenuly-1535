from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "PRESENTATION.pptx"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)

slides = [
    ("Transport routes\nCSS4005 Final Cloud Infrastructure Project", ["Daurenuly Daulet", "S23068962", "AWS Learner Lab", "Prefix: ci-daulet-daurenuly-1535"]),
    ("Personal variant", ["VPC: 10.184.0.0/16", "MySQL self-hosted", "k3s fixed 3 nodes", "HPA 50%", "RPO 1 h / RTO 1 h", "Budget 40 USD", "CPU 70% / 5xx 20/min"]),
    ("Architecture", ["ALB across 2 public subnets", "3 k3s nodes in private app subnets", "MySQL primary and replica in db subnets", "S3 private versioned bucket", "SSM, ECR, CloudWatch and GitHub Actions"]),
    ("Networking and security", ["Public ingress only at ALB", "Security-group chaining", "DB network ACL and 3306 only", "No public SSH", "SSM Session Manager", "Encrypted EBS and S3"]),
    ("Kubernetes", ["3 replicas", "Non-root UID 10001", "Requests and limits", "/healthz and /readyz", "Topology spread", "HPA 50%", "Rolling update and rollback"]),
    ("Database and backups", ["MySQL 8.4 primary + replica", "Separate encrypted EBS data disks", "Hourly snapshots, 30-day retention", "Logical mysqldump to S3", "12-character app/db policy", "No symbol requirement"]),
    ("CI/CD and monitoring", ["lint + tests", "gitleaks", "Terraform fmt/validate", "Trivy IaC/image", "immutable SHA image", "rolling deploy", "CPU and 5xx alerts"]),
    ("Drills and cost", ["Pod kill / node drain", "Zone-failure rescheduling", "DB failover and restore timing", "One NAT Gateway", "fixed k3s nodes", "teardown after grading"]),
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
