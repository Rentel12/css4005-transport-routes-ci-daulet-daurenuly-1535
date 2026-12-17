#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:-ci-daulet-daurenuly-1535}"
REGION="${AWS_REGION:-us-east-1}"
export DEBIAN_FRONTEND=noninteractive

apt-get update
apt-get upgrade -y
apt-get install -y curl awscli unattended-upgrades amazon-ssm-agent
systemctl enable --now unattended-upgrades amazon-ssm-agent

ZONE="$(curl -s http://169.254.169.254/latest/meta-data/placement/availability-zone)"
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
    --type String --value "$(curl -s http://169.254.169.254/latest/meta-data/local-ipv4)" --overwrite
else
  for _ in $(seq 1 60); do
    SERVER_IP="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/k3s/server-ip" --query Parameter.Value --output text 2>/dev/null || true)"
    NODE_TOKEN="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/k3s/node-token" --with-decryption --query Parameter.Value --output text 2>/dev/null || true)"
    [ -n "$SERVER_IP" ] && [ "$SERVER_IP" != "None" ] && [ -n "$NODE_TOKEN" ] && break
    sleep 10
  done
  curl -sfL https://get.k3s.io | K3S_URL="https://$SERVER_IP:6443" K3S_TOKEN="$NODE_TOKEN" sh -s - \
    --node-label "topology.kubernetes.io/zone=$ZONE"
fi
