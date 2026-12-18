import json
from pathlib import Path

from app.security import check_password

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def test_variant_matches_workloads():
    values = dict(line.split("=", 1) for line in read("terraform/terraform.tfvars").splitlines() if "=" in line)
    v = {key.strip(): json.loads(value) for key, value in values.items()}
    config = read("deploy/kubernetes/configmap.yaml")
    assert f'APP_NAME: "{v["theme"]}"' in config
    assert f'PASSWORD_MIN_LENGTH: "{v["password_min_length"]}"' in config
    assert not v["password_require_symbol"] and 'PASSWORD_REQUIRE_SYMBOL: "false"' in config
    assert f"averageUtilization: {v['hpa_cpu_target']}" in read("deploy/kubernetes/hpa.yaml")
    assert v["cluster"] == "k3s-fixed-3-nodes"
    assert v["rpo_minutes"] == v["rto_minutes"] == 60
    assert check_password("RouteNumber7", 12, False)["ok"]
    assert not check_password("RouteNumbe7", 12, False)["ok"]


def test_mysql_bootstrap_limits_runtime_grants():
    sql = read("scripts/mysql-bootstrap.sh")
    grants = [line for line in sql.splitlines() if line.startswith("GRANT") and "app_rw" in line]
    assert len(grants) == 2
    assert all(line.startswith("GRANT SELECT, INSERT, UPDATE, DELETE ON campus.*") for line in grants)
    assert "CREATE TABLE IF NOT EXISTS campus.items" in sql
    assert "SOURCE_SSL=1" in sql
    assert "validate_password.length=12" in sql
    assert "validate_password.policy='LOW'" in sql


def test_db_return_traffic_excludes_mysql():
    acl = read("terraform/modules/network/main.tf").split('resource "aws_network_acl"')[1]
    reply = acl.split("rule_no    = 140")[1].split("}")[0]
    assert "from_port  = 32768" in reply and "to_port    = 65535" in reply
    assert acl.count("from_port  = 3306") == 4
