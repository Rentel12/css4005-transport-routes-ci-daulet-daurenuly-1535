"""Apply the app manifests and resolve deployment-only secrets from SSM."""

import base64
import json
import os

import boto3
import yaml

if __package__:
    from .kubectl_utils import run_kubectl
else:
    from kubectl_utils import run_kubectl

prefix = os.environ.get("RESOURCE_PREFIX", "ci-daulet-daurenuly-1535")
region = os.environ.get("AWS_REGION", "us-east-1")
db_host = os.environ["DB_HOST"]
image = os.environ["ECR_IMAGE"]
ssm = boto3.client("ssm", region_name=region)


def parameter(name: str) -> str:
    return ssm.get_parameter(Name=f"/{prefix}/{name}", WithDecryption=True)["Parameter"]["Value"]


secret = {
    "apiVersion": "v1",
    "kind": "Secret",
    "metadata": {"name": "transport-routes-secret", "namespace": "transport-routes"},
    "type": "Opaque",
    "data": {
        "SECRET_KEY": base64.b64encode(parameter("app/secret-key").encode()).decode(),
        "DB_PASSWORD": base64.b64encode(parameter("mysql/app_rw").encode()).decode(),
    },
}

run_kubectl("apply", "-f", "deploy/kubernetes/namespace.yaml")
run_kubectl("apply", "-f", "deploy/kubernetes/serviceaccount.yaml")
config_path = "deploy/kubernetes/configmap.yaml"
with open(config_path, encoding="utf-8") as file:
    config = yaml.safe_load(file)
config["data"]["DB_HOST"] = db_host
run_kubectl("apply", "-f", "-", input_text=json.dumps(config))
run_kubectl("apply", "-f", "-", input_text=json.dumps(secret))
run_kubectl("apply", "-k", "deploy/kubernetes")
run_kubectl("-n", "transport-routes", "set", "image", "deployment/transport-routes", f"app={image}")
run_kubectl("-n", "transport-routes", "rollout", "status", "deployment/transport-routes", "--timeout=10m")
