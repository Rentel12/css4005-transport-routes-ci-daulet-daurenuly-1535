#!/usr/bin/env python3
"""Hourly EBS snapshot fallback for Learner Labs that block DLM."""

import os
from datetime import UTC, datetime, timedelta
from urllib.request import Request, urlopen

import boto3

prefix = os.environ["RESOURCE_PREFIX"]
region = os.environ["AWS_REGION"]
retention_days = int(os.environ.get("BACKUP_RETENTION_DAYS", "30"))
ec2 = boto3.client("ec2", region_name=region)
token_response = urlopen(
    Request(
        "http://169.254.169.254/latest/api/token",
        method="PUT",
        headers={"X-aws-ec2-metadata-token-ttl-seconds": "21600"},
    ),
    timeout=3,
)
metadata_token = token_response.read().decode()
instance_id = (
    urlopen(
        Request(
            "http://169.254.169.254/latest/meta-data/instance-id",
            headers={"X-aws-ec2-metadata-token": metadata_token},
        ),
        timeout=3,
    )
    .read()
    .decode()
)
volumes = ec2.describe_volumes(
    Filters=[
        {"Name": "attachment.instance-id", "Values": [instance_id]},
        {"Name": "tag:Name", "Values": [os.environ["DB_DATA_VOLUME_NAME"]]},
    ]
)["Volumes"]
if len(volumes) != 1:
    raise RuntimeError(f"Expected one data disk named {os.environ['DB_DATA_VOLUME_NAME']}; found {len(volumes)}")
volume_ids = [volumes[0]["VolumeId"]]

for volume_id in volume_ids:
    description = f"{prefix} MySQL hourly data snapshot"
    response = ec2.create_snapshot(
        VolumeId=volume_id,
        Description=description,
    )
    print(f"Created snapshot {response['SnapshotId']} for {volume_id}")

    snapshots = ec2.describe_snapshots(
        Filters=[
            {"Name": "volume-id", "Values": [volume_id]},
            {"Name": "description", "Values": [description]},
        ],
    )["Snapshots"]
    cutoff = datetime.now(UTC) - timedelta(days=retention_days)
    for snapshot in snapshots:
        if snapshot["StartTime"] < cutoff and snapshot["State"] == "completed":
            ec2.delete_snapshot(SnapshotId=snapshot["SnapshotId"])
            print(f"Deleted expired snapshot {snapshot['SnapshotId']}")
