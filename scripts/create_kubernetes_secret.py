"""Create the Kubernetes Secret without placing secret values in process arguments."""

import base64
import json
import os

import boto3

if __package__:
    from .kubectl_utils import run_kubectl
else:
    from kubectl_utils import run_kubectl

prefix = os.environ.get("RESOURCE_PREFIX", "ci-daulet-daurenuly-1535")
region = os.environ.get("AWS_REGION", "us-east-1")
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
run_kubectl("apply", "-f", "-", input_text=json.dumps(secret))
