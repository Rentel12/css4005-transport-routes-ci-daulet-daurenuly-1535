"""Run read-only cloud acceptance checks after an approved deployment."""

import argparse
import json
import ssl
import subprocess
import sys
import time
import urllib.error
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import boto3
from botocore.exceptions import BotoCoreError, ClientError

if __package__:
    from .kubectl_utils import run_kubectl
else:
    from kubectl_utils import run_kubectl


class CheckFailure(RuntimeError):
    pass


def parse_replica_status(output: str, max_lag_seconds: int = 3600) -> dict[str, int | str]:
    fields = {}
    for line in output.splitlines():
        if ":" in line:
            name, value = line.split(":", 1)
            fields[name.strip()] = value.strip()

    io_running = fields.get("Replica_IO_Running")
    sql_running = fields.get("Replica_SQL_Running")
    lag_value = fields.get("Seconds_Behind_Source")
    if io_running != "Yes" or sql_running != "Yes" or not lag_value or lag_value == "NULL":
        raise CheckFailure("MySQL replica threads are not both running or lag is unknown.")
    lag = int(lag_value)
    if not 0 <= lag <= max_lag_seconds:
        raise CheckFailure(f"MySQL replica lag is {lag}s; expected at most {max_lag_seconds}s.")
    return {"io": io_running, "sql": sql_running, "lag_seconds": lag}


def kubectl_json(*args: str) -> dict:
    result = run_kubectl(*args, check=False, capture_output=True)
    if result.returncode:
        raise CheckFailure(f"kubectl {args[0]} failed with exit code {result.returncode}.")
    return json.loads(result.stdout)


def check_http(url: str, context: ssl.SSLContext | None) -> str:
    request = Request(url, headers={"User-Agent": "css4005-cloud-acceptance/1.0"})  # noqa: S310
    with urlopen(request, timeout=10, context=context) as response:  # noqa: S310
        if response.status != 200:
            raise CheckFailure(f"{url} returned HTTP {response.status}.")
        return f"HTTP {response.status}"


def run_ssm_command(ssm, instance_id: str, command: str, timeout_seconds: int = 180) -> str:
    response = ssm.send_command(
        InstanceIds=[instance_id],
        DocumentName="AWS-RunShellScript",
        Parameters={"commands": [command]},
        TimeoutSeconds=timeout_seconds,
    )
    command_id = response["Command"]["CommandId"]
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            result = ssm.get_command_invocation(CommandId=command_id, InstanceId=instance_id)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "InvocationDoesNotExist":
                raise
            time.sleep(3)
            continue
        status = result["Status"]
        if status == "Success":
            return result.get("StandardOutputContent", "")
        if status in {"Cancelled", "Cancelling", "Failed", "TimedOut"}:
            raise CheckFailure(f"SSM read-only command ended with {status}.")
        time.sleep(3)
    raise CheckFailure("SSM read-only command timed out.")


def add_check(results: list[dict], name: str, operation) -> None:
    try:
        detail = operation()
    except (
        BotoCoreError,
        CheckFailure,
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        urllib.error.URLError,
    ) as exc:
        results.append({"name": name, "status": "FAIL", "detail": f"{type(exc).__name__}: {exc}"})
    else:
        results.append({"name": name, "status": "PASS", "detail": detail})


def run_acceptance(args: argparse.Namespace) -> list[dict]:
    session = boto3.Session(region_name=args.region)
    sts = session.client("sts")
    ec2 = session.client("ec2")
    elbv2 = session.client("elbv2")
    ssm = session.client("ssm")
    s3 = session.client("s3")
    ecr = session.client("ecr")
    cloudwatch = session.client("cloudwatch")
    logs = session.client("logs")
    results: list[dict] = []
    cache: dict[str, object] = {}
    base_url = args.base_url.rstrip("/") if args.base_url else ""

    def instances() -> list[dict]:
        if "instances" not in cache:
            pages = ec2.get_paginator("describe_instances").paginate(
                Filters=[
                    {"Name": "tag:Name", "Values": [f"{args.prefix}-k3s-node-*", f"{args.prefix}-mysql-*"]},
                    {"Name": "instance-state-name", "Values": ["running"]},
                ]
            )
            cache["instances"] = [
                instance
                for page in pages
                for reservation in page["Reservations"]
                for instance in reservation["Instances"]
            ]
        return cache["instances"]

    def balancer() -> dict:
        if "balancer" not in cache:
            response = elbv2.describe_load_balancers(Names=[f"{args.prefix}-alb"])
            if len(response["LoadBalancers"]) != 1:
                raise CheckFailure("Expected exactly one project ALB.")
            cache["balancer"] = response["LoadBalancers"][0]
        return cache["balancer"]

    def check_aws_auth() -> str:
        sts.get_caller_identity()
        return "AWS identity resolved; account identifier not recorded"

    add_check(results, "aws_auth", check_aws_auth)

    def check_instances() -> str:
        sts.get_caller_identity()
        found = instances()
        names = [next((tag["Value"] for tag in i.get("Tags", []) if tag["Key"] == "Name"), "") for i in found]
        k3s = [name for name in names if f"{args.prefix}-k3s-node-" in name]
        mysql = [name for name in names if f"{args.prefix}-mysql-" in name]
        if len(k3s) != 3 or len(mysql) != 2:
            raise CheckFailure(f"Expected 3 running k3s and 2 MySQL EC2 instances; found {len(k3s)} and {len(mysql)}.")
        return "3 k3s and 2 MySQL instances are running"

    add_check(results, "ec2_topology", check_instances)

    def check_nodes() -> str:
        nodes = kubectl_json("get", "nodes", "-o", "json")["items"]
        ready = [
            node
            for node in nodes
            if any(
                condition["type"] == "Ready" and condition["status"] == "True"
                for condition in node["status"]["conditions"]
            )
        ]
        if len(nodes) != 3 or len(ready) != 3:
            raise CheckFailure(f"Expected 3 Ready k3s nodes; found {len(ready)} Ready of {len(nodes)}.")
        return "3 of 3 nodes Ready"

    add_check(results, "k3s_nodes", check_nodes)

    def check_deployment() -> str:
        deployment = kubectl_json("-n", args.namespace, "get", "deployment", "transport-routes", "-o", "json")
        desired = deployment.get("spec", {}).get("replicas", 0)
        available = deployment.get("status", {}).get("availableReplicas", 0)
        if desired < 2 or available < desired:
            raise CheckFailure(f"Deployment has {available} available of {desired} desired replicas.")
        return f"{available} of {desired} deployment replicas available"

    add_check(results, "kubernetes_deployment", check_deployment)

    def check_hpa() -> str:
        hpa = kubectl_json("-n", args.namespace, "get", "hpa", "transport-routes", "-o", "json")
        metrics = hpa.get("spec", {}).get("metrics", [])
        target = next(
            (
                metric.get("resource", {}).get("target", {}).get("averageUtilization")
                for metric in metrics
                if metric.get("resource", {}).get("name") == "cpu"
            ),
            None,
        )
        if target != 50:
            raise CheckFailure(f"HPA CPU target is {target}; expected 50%.")
        return "HPA CPU target is 50%"

    add_check(results, "hpa_cpu_target", check_hpa)

    def check_alb_targets() -> str:
        lb = balancer()
        groups = elbv2.describe_target_groups(LoadBalancerArn=lb["LoadBalancerArn"])["TargetGroups"]
        if len(groups) != 1:
            raise CheckFailure("Expected exactly one ALB target group.")
        health = elbv2.describe_target_health(TargetGroupArn=groups[0]["TargetGroupArn"])["TargetHealthDescriptions"]
        if not health or any(item["TargetHealth"]["State"] != "healthy" for item in health):
            raise CheckFailure("ALB has no targets or at least one target is unhealthy.")
        return f"{len(health)} ALB targets healthy"

    add_check(results, "alb_target_health", check_alb_targets)

    if not base_url:
        try:
            base_url = f"{args.url_scheme}://{balancer()['DNSName']}"
        except (BotoCoreError, CheckFailure, KeyError) as exc:
            results.append({"name": "alb_endpoints", "status": "FAIL", "detail": f"ALB lookup failed: {exc}"})
    if base_url:
        context = ssl._create_unverified_context() if args.allow_self_signed else None  # noqa: S323
        for endpoint in ("/healthz", "/readyz"):
            add_check(
                results, f"http_{endpoint[1:]}", lambda endpoint=endpoint: check_http(base_url + endpoint, context)
            )

    def db_instances() -> dict[str, dict]:
        selected = {}
        for instance in instances():
            name = next((tag["Value"] for tag in instance.get("Tags", []) if tag["Key"] == "Name"), "")
            if f"{args.prefix}-mysql-primary-" in name:
                selected["primary"] = instance
            elif f"{args.prefix}-mysql-replica-" in name:
                selected["replica"] = instance
        if set(selected) != {"primary", "replica"}:
            raise CheckFailure("Could not identify one running MySQL primary and replica.")
        return selected

    def check_replication() -> str:
        replica = db_instances()["replica"]
        output = run_ssm_command(
            ssm,
            replica["InstanceId"],
            "sudo mysql --defaults-extra-file=/root/.my.cnf -e 'SHOW REPLICA STATUS\\G' "
            "| awk -F: '/Replica_IO_Running:|Replica_SQL_Running:|Seconds_Behind_Source:/ "
            '{gsub(/^[[:space:]]+/, "", $2); print $1 ":" $2}\'',
        )
        state = parse_replica_status(output)
        return f"replication threads healthy; lag {state['lag_seconds']}s"

    add_check(results, "mysql_replication", check_replication)

    def check_password_policy() -> str:
        primary = db_instances()["primary"]
        output = run_ssm_command(
            ssm,
            primary["InstanceId"],
            "sudo mysql --defaults-extra-file=/root/.my.cnf -NBe "
            "\"SHOW VARIABLES WHERE Variable_name IN ('validate_password.length','validate_password.policy');\"",
        )
        settings = dict(line.split("\t", 1) for line in output.splitlines() if "\t" in line)
        if settings.get("validate_password.length") != "12" or settings.get("validate_password.policy") != "LOW":
            raise CheckFailure("MySQL password policy is not length 12 / LOW symbol policy.")
        return "MySQL password minimum 12; symbols not required"

    add_check(results, "mysql_password_policy", check_password_policy)

    def check_backup_rpo() -> str:
        latest = None
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=f"{args.prefix}-data", Prefix="logical/mysql/"):
            for item in page.get("Contents", []):
                if latest is None or item["LastModified"] > latest["LastModified"]:
                    latest = item
        if latest is None:
            raise CheckFailure("No logical MySQL backup found in S3.")
        age_seconds = (datetime.now(UTC) - latest["LastModified"]).total_seconds()
        if not 0 <= age_seconds <= 3600:
            raise CheckFailure(f"Newest logical backup is {age_seconds:.1f}s old; RPO target is 3600s.")
        return f"newest logical backup age {age_seconds:.0f}s"

    add_check(results, "logical_backup_rpo", check_backup_rpo)

    def check_snapshots() -> str:
        response = ec2.describe_snapshots(
            OwnerIds=["self"],
            Filters=[{"Name": "description", "Values": [f"{args.prefix} MySQL hourly data snapshot"]}],
        )
        latest_by_volume = {}
        for snapshot in response["Snapshots"]:
            previous = latest_by_volume.get(snapshot["VolumeId"])
            if snapshot["State"] == "completed" and (previous is None or snapshot["StartTime"] > previous["StartTime"]):
                latest_by_volume[snapshot["VolumeId"]] = snapshot
        ages = [(datetime.now(UTC) - snapshot["StartTime"]).total_seconds() for snapshot in latest_by_volume.values()]
        if len(ages) < 2 or any(age < 0 or age > 3600 for age in ages):
            raise CheckFailure("Expected recent (<1 hour) snapshots for both MySQL data volumes.")
        return f"recent snapshots found for {len(ages)} MySQL volumes"

    add_check(results, "ebs_snapshot_rpo", check_snapshots)

    def check_ecr() -> str:
        name = f"{args.prefix}-app"
        repository = ecr.describe_repositories(repositoryNames=[name])["repositories"][0]
        images = ecr.describe_images(repositoryName=name)["imageDetails"]
        if repository["imageTagMutability"] != "IMMUTABLE" or not images:
            raise CheckFailure("ECR repository is missing an immutable image.")
        return f"immutable ECR repository has {len(images)} image(s)"

    add_check(results, "ecr_image", check_ecr)

    def check_alarms() -> str:
        alarms = []
        token = None
        while True:
            request_args = {"AlarmNamePrefix": args.prefix}
            if token:
                request_args["NextToken"] = token
            response = cloudwatch.describe_alarms(**request_args)
            alarms.extend(response["MetricAlarms"])
            token = response.get("NextToken")
            if not token:
                break
        names = {alarm["AlarmName"]: alarm for alarm in alarms}
        expected = {
            *(f"{args.prefix}-cpu-node-{node}-over-70" for node in range(1, 4)),
            f"{args.prefix}-5xx-over-20",
            f"{args.prefix}-unhealthy-targets",
            f"{args.prefix}-target-latency-p95",
        }
        missing = expected - names.keys()
        if missing:
            raise CheckFailure(f"Missing CloudWatch alarm definitions: {', '.join(sorted(missing))}.")
        states = sorted({names[name]["StateValue"] for name in expected})
        return f"6 alarm definitions present; current states: {', '.join(states)}"

    add_check(results, "cloudwatch_alarms", check_alarms)

    def check_logs() -> str:
        group_name = f"/{args.prefix}/kubernetes/app"
        response = logs.describe_log_groups(logGroupNamePrefix=group_name)
        if not any(group["logGroupName"] == group_name for group in response["logGroups"]):
            raise CheckFailure("Centralized application log group is missing.")
        events = logs.filter_log_events(
            logGroupName=group_name,
            startTime=int((datetime.now(UTC) - timedelta(minutes=15)).timestamp() * 1000),
            limit=1,
        )["events"]
        if not events:
            raise CheckFailure("No centralized application log events in the last 15 minutes.")
        return "centralized application logs received in the last 15 minutes"

    add_check(results, "centralized_logs", check_logs)

    if args.load_duration:
        if not base_url:
            results.append({"name": "steady_load", "status": "FAIL", "detail": "ALB URL unavailable."})
        else:

            def run_load() -> str:
                args.evidence_dir.mkdir(parents=True, exist_ok=True)
                load_dir = args.evidence_dir / "steady-load"
                command = [
                    sys.executable,
                    str(Path(__file__).with_name("steady_load_test.py")),
                    "--url",
                    base_url + "/readyz",
                    "--rps",
                    str(args.load_rps),
                    "--duration",
                    str(args.load_duration),
                    "--out",
                    str(load_dir),
                    "--capture-kubernetes",
                ]
                if args.allow_self_signed and urlsplit(base_url).scheme == "https":
                    command.append("--allow-self-signed")
                subprocess.run(command, check=True, capture_output=True, text=True)  # noqa: S603
                summary = json.loads((load_dir / "summary.json").read_text(encoding="utf-8"))
                if summary["non_2xx_or_transport_errors"] != 0:
                    raise CheckFailure(f"Steady load had {summary['non_2xx_or_transport_errors']} failed request(s).")
                return f"{summary['requests']} requests; p95 {summary['latency_ms_p95']:.1f}ms; zero failed requests"

            add_check(results, "steady_load", run_load)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", default="ci-daulet-daurenuly-1535")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--namespace", default="transport-routes")
    parser.add_argument("--base-url", help="Optional ALB base URL; otherwise discover the project's ALB.")
    parser.add_argument("--url-scheme", choices=("http", "https"), default="http")
    parser.add_argument("--allow-self-signed", action="store_true")
    parser.add_argument("--load-rps", type=int, default=2)
    parser.add_argument("--load-duration", type=int, default=0, help="Set to 300 to run the five-minute steady test.")
    parser.add_argument("--evidence-dir", type=Path, default=Path("evidence/cloud-acceptance"))
    args = parser.parse_args()
    if not 1 <= args.load_rps <= 100 or args.load_duration < 0:
        parser.error("--load-rps must be 1..100 and --load-duration must not be negative")
    if args.base_url:
        parsed_url = urlsplit(args.base_url)
        if (
            parsed_url.scheme not in {"http", "https"}
            or not parsed_url.hostname
            or parsed_url.username
            or parsed_url.password
            or parsed_url.query
            or parsed_url.fragment
        ):
            parser.error("--base-url must be a plain http(s) URL without credentials, query, or fragment")
        if args.allow_self_signed and parsed_url.scheme != "https":
            parser.error("--allow-self-signed requires an https --base-url")

    results = run_acceptance(args)
    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "prefix": args.prefix,
        "region": args.region,
        "checks": results,
        "passed": sum(result["status"] == "PASS" for result in results),
        "failed": sum(result["status"] == "FAIL" for result in results),
        "restore_and_failover_drills": "not run; use the separately gated recovery runbook",
        "evidence_is_live_measurement": True,
    }
    output = args.evidence_dir / "cloud-acceptance.json"
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if report["failed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
