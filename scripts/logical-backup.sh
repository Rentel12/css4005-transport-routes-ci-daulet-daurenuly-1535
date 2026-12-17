#!/bin/bash
set -euo pipefail

PREFIX="${RESOURCE_PREFIX:-ci-daulet-daurenuly-1535}"
REGION="${AWS_REGION:-us-east-1}"
BUCKET="${BUCKET:-$PREFIX-data}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP="/tmp/campus-$STAMP.sql.gz"

mysqldump -h 127.0.0.1 -uapp_rw -p"$DB_PASSWORD" --single-transaction --routines campus | gzip > "$BACKUP"
aws s3 cp "$BACKUP" "s3://$BUCKET/logical/mysql/$STAMP.sql.gz" --region "$REGION"
rm -f "$BACKUP"
