#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:-ci-daulet-daurenuly-1535}"
REGION="${AWS_REGION:-us-east-1}"
BUCKET="${BUCKET:-$PREFIX-data}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORKDIR="$(mktemp -d)"
BACKUP="$WORKDIR/campus-$STAMP.sql.gz"
trap 'rm -rf "$WORKDIR"' EXIT

mysqldump --defaults-extra-file=/root/.my.cnf --set-gtid-purged=OFF --single-transaction --routines campus | gzip > "$BACKUP"
aws s3 cp "$BACKUP" "s3://$BUCKET/logical/mysql/$STAMP.sql.gz" --region "$REGION"
