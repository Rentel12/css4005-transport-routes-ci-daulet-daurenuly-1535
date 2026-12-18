"""Apply the app manifests and resolve deployment-only secrets from SSM."""

import base64
import json
import os
import subprocess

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

registry = image.split("/")[0]
token = boto3.client("ecr", region_name=region).get_authorization_token()["authorizationData"][0]
if token["proxyEndpoint"] != "https://" + registry:
    raise ValueError("Image must use the current account's ECR registry")
auth = json.dumps({"auths": {registry: {"auth": token["authorizationToken"]}}})
pull = {
    "apiVersion": "v1",
    "kind": "Secret",
    "metadata": {"name": "ecr-pull", "namespace": "transport-routes"},
    "type": "kubernetes.io/dockerconfigjson",
    "data": {".dockerconfigjson": base64.b64encode(auth.encode()).decode()},
}
for item in (secret, pull):
    run_kubectl("apply", "--server-side", "-f", "-", input_text=json.dumps(item))

# Render once so neither the placeholder host nor image reaches the cluster.
rendered = run_kubectl("kustomize", "deploy/kubernetes", capture_output=True).stdout
objects = list(yaml.safe_load_all(rendered))
for obj in objects:
    if obj["kind"] == "ConfigMap" and obj["metadata"]["name"] == "transport-routes-config":
        obj["data"]["DB_HOST"] = db_host
    if obj["kind"] == "Deployment" and obj["metadata"]["name"] == "transport-routes":
        pod = obj["spec"]["template"]["spec"]
        pod["imagePullSecrets"] = [{"name": "ecr-pull"}]
        next(container for container in pod["containers"] if container["name"] == "app")["image"] = image
ns = ("-n", "transport-routes")
target = "deployment/transport-routes"
before = run_kubectl(*ns, "get", target, "--ignore-not-found", "-o", "name", capture_output=True).stdout.strip()
run_kubectl("apply", "-f", "-", input_text=yaml.safe_dump_all(objects))
try:
    run_kubectl(*ns, "rollout", "status", target, "--timeout=10m")
except subprocess.CalledProcessError:
    if before:
        run_kubectl(*ns, "rollout", "undo", target)
        run_kubectl(*ns, "rollout", "status", target, "--timeout=5m")
    raise
