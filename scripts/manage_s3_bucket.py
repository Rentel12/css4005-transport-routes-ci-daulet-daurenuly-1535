"""Learner Lab S3 bootstrap that avoids the SCP-denied Object Lock API."""

import sys

import boto3
from botocore.exceptions import ClientError


def ensure_bucket(name: str, region: str) -> None:
    client = boto3.client("s3", region_name=region)
    try:
        client.head_bucket(Bucket=name)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code not in ("404", "NoSuchBucket", "NotFound") and status != 404:
            raise
        args = {"Bucket": name}
        if region != "us-east-1":
            args["CreateBucketConfiguration"] = {"LocationConstraint": region}
        client.create_bucket(**args)

    client.put_public_access_block(
        Bucket=name,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": True,
            "IgnorePublicAcls": True,
            "BlockPublicPolicy": True,
            "RestrictPublicBuckets": True,
        },
    )
    client.put_bucket_ownership_controls(
        Bucket=name,
        OwnershipControls={"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]},
    )
    client.put_bucket_versioning(Bucket=name, VersioningConfiguration={"Status": "Enabled"})
    client.put_bucket_encryption(
        Bucket=name,
        ServerSideEncryptionConfiguration={
            "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]
        },
    )
    client.put_bucket_lifecycle_configuration(
        Bucket=name,
        LifecycleConfiguration={
            "Rules": [
                {
                    "ID": "transport-route-attachments",
                    "Status": "Enabled",
                    "Filter": {"Prefix": "items/"},
                    "Transitions": [{"Days": 30, "StorageClass": "STANDARD_IA"}],
                    "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
                    "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7},
                },
                {
                    "ID": "mysql-logical-backups",
                    "Status": "Enabled",
                    "Filter": {"Prefix": "logical/mysql/"},
                    "Expiration": {"Days": 30},
                    "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
                    "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7},
                },
                {
                    "ID": "alb-access-logs",
                    "Status": "Enabled",
                    "Filter": {"Prefix": "alb-logs/"},
                    "Expiration": {"Days": 30},
                    "NoncurrentVersionExpiration": {"NoncurrentDays": 30},
                    "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7},
                },
            ]
        },
    )
    print(f"Configured private, encrypted, versioned bucket {name} in {region}")


def destroy_if_empty(name: str, region: str) -> None:
    client = boto3.client("s3", region_name=region)
    try:
        client.head_bucket(Bucket=name)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if code in ("404", "NoSuchBucket", "NotFound") or status == 404:
            print(f"Bucket {name} is already absent")
            return
        raise

    versions = client.list_object_versions(Bucket=name, MaxKeys=1)
    if versions.get("Versions") or versions.get("DeleteMarkers"):
        raise RuntimeError(f"Refusing to delete non-empty bucket {name}; preserve backup/evidence objects first")
    client.delete_bucket(Bucket=name)
    print(f"Deleted empty bucket {name}")


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[1] not in ("ensure", "destroy-if-empty"):
        raise SystemExit("usage: manage_s3_bucket.py {ensure|destroy-if-empty} BUCKET REGION")
    action, name, region = sys.argv[1:]
    if action == "ensure":
        ensure_bucket(name, region)
    else:
        destroy_if_empty(name, region)


if __name__ == "__main__":
    main()
