#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:-ci-daulet-daurenuly-1535}"
REGION="${AWS_REGION:-us-east-1}"

SECRET_KEY="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/app/secret-key" --with-decryption --query Parameter.Value --output text)"
DB_PASSWORD="$(aws ssm get-parameter --region "$REGION" --name "/$PREFIX/mysql/app_rw" --with-decryption --query Parameter.Value --output text)"

kubectl -n transport-routes create secret generic transport-routes-secret \
  --from-literal=SECRET_KEY="$SECRET_KEY" \
  --from-literal=DB_PASSWORD="$DB_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -

unset SECRET_KEY DB_PASSWORD
