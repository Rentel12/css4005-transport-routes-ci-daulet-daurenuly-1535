#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:-ci-daulet-daurenuly-1535}"
REGION="${AWS_REGION:-us-east-1}"
export DEBIAN_FRONTEND=noninteractive

apt-get update
apt-get upgrade -y
apt-get install -y curl snapd unattended-upgrades
if ! command -v aws >/dev/null; then snap install aws-cli --classic; fi
export PATH=/snap/bin:$PATH
if ! snap list amazon-ssm-agent >/dev/null 2>&1; then
  snap install amazon-ssm-agent --classic
fi
systemctl enable --now snap.amazon-ssm-agent.amazon-ssm-agent.service unattended-upgrades

IMDS_TOKEN="$(curl -fsS -X PUT \
  -H 'X-aws-ec2-metadata-token-ttl-seconds: 21600' \
  http://169.254.169.254/latest/api/token)"
imds() {
  curl -fsS -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" \
    "http://169.254.169.254/$1"
}
ZONE="$(imds latest/meta-data/placement/availability-zone)"
ROLE="${K3S_ROLE:-agent}"

if [ "$ROLE" = "server" ]; then
  curl -sfL https://get.k3s.io | sh -s - server \
    --write-kubeconfig-mode 0640 \
    --disable servicelb \
    --node-label "topology.kubernetes.io/zone=$ZONE"
  NODE_TOKEN="$(cat /var/lib/rancher/k3s/server/node-token)"
  aws ssm put-parameter --region "$REGION" --name "/$PREFIX/k3s/node-token" \
    --type SecureString --value "$NODE_TOKEN" --overwrite
  aws ssm put-parameter --region "$REGION" --name "/$PREFIX/k3s/server-ip" \
    --type String --value "$(imds latest/meta-data/local-ipv4)" --overwrite
else
  ssm_error="$(mktemp)"
  SERVER_IP=""
  NODE_TOKEN=""
  for _ in $(seq 1 60); do
    if ! SERVER_IP="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/k3s/server-ip" --query Parameter.Value --output text 2>"$ssm_error")"; then
      if ! grep -q "ParameterNotFound" "$ssm_error"; then
        cat "$ssm_error" >&2
        rm -f "$ssm_error"
        exit 1
      fi
      sleep 10
      continue
    fi
    if ! NODE_TOKEN="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/k3s/node-token" --with-decryption --query Parameter.Value --output text 2>"$ssm_error")"; then
      if ! grep -q "ParameterNotFound" "$ssm_error"; then
        cat "$ssm_error" >&2
        rm -f "$ssm_error"
        exit 1
      fi
      sleep 10
      continue
    fi
    [ -n "$SERVER_IP" ] && [ "$SERVER_IP" != "None" ] && [ -n "$NODE_TOKEN" ] && break
    sleep 10
  done
  rm -f "$ssm_error"
  if [ -z "$SERVER_IP" ] || [ "$SERVER_IP" = "None" ] || [ -z "$NODE_TOKEN" ] || [ "$NODE_TOKEN" = "None" ]; then
    echo "k3s server connection parameters were not published to SSM" >&2
    exit 1
  fi
  curl -sfL https://get.k3s.io | K3S_URL="https://$SERVER_IP:6443" K3S_TOKEN="$NODE_TOKEN" sh -s - \
    --node-label "topology.kubernetes.io/zone=$ZONE"
fi
