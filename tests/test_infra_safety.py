import sys
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from scripts import check_budget, manage_s3_bucket


def test_s3_fallback_configures_bucket_without_object_lock(monkeypatch):
    client = Mock()
    monkeypatch.setattr(manage_s3_bucket.boto3, "client", lambda *_args, **_kwargs: client)

    manage_s3_bucket.ensure_bucket("ci-daulet-daurenuly-1535-data", "us-east-1")

    client.head_bucket.assert_called_once_with(Bucket="ci-daulet-daurenuly-1535-data")
    client.put_bucket_versioning.assert_called_once()
    client.put_bucket_encryption.assert_called_once()
    client.put_bucket_lifecycle_configuration.assert_called_once()
    assert not any("object_lock" in call[0].lower() for call in client.method_calls)


def test_s3_fallback_creates_bucket_only_when_missing(monkeypatch):
    client = Mock()
    client.head_bucket.side_effect = ClientError(
        {"Error": {"Code": "NoSuchBucket"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
        "HeadBucket",
    )
    monkeypatch.setattr(manage_s3_bucket.boto3, "client", lambda *_args, **_kwargs: client)

    manage_s3_bucket.ensure_bucket("routes-example", "us-west-2")

    client.create_bucket.assert_called_once_with(
        Bucket="routes-example",
        CreateBucketConfiguration={"LocationConstraint": "us-west-2"},
    )


def test_s3_teardown_refuses_to_delete_evidence(monkeypatch):
    client = Mock()
    client.list_object_versions.return_value = {"Versions": [{"Key": "logical/mysql/backup.sql.gz"}]}
    monkeypatch.setattr(manage_s3_bucket.boto3, "client", lambda *_args, **_kwargs: client)

    with pytest.raises(RuntimeError, match="Refusing to delete non-empty bucket"):
        manage_s3_bucket.destroy_if_empty("routes-example", "us-east-1")

    client.delete_bucket.assert_not_called()


@pytest.mark.parametrize(
    ("approved", "expected_message"),
    [
        ("false", "set allow_paid_apply=true"),
        ("true", "exceeds the"),
    ],
)
def test_budget_gate_blocks_apply_outside_approval_or_cap(monkeypatch, approved, expected_message):
    monkeypatch.setattr(sys, "argv", ["check_budget.py", approved, "134.56", "40"])

    with pytest.raises(SystemExit, match=expected_message):
        check_budget.main()
