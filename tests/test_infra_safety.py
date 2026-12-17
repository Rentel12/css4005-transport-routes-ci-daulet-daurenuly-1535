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


def budget_values(**overrides):
    values = {
        "deployment_mode": "ephemeral",
        "allow_paid_apply": True,
        "estimated_monthly_usd": 134.56,
        "monthly_budget_usd": 40,
        "ephemeral_run_approved": True,
        "ephemeral_estimated_cost_usd": 15.19,
        "ephemeral_max_duration_hours": 6,
        "learner_lab_credit_verified": True,
        "learner_lab_credit_remaining_usd": 40,
    }
    values.update(overrides)
    return values


def test_budget_gate_allows_verified_time_boxed_run_without_weakening_monthly_estimate():
    check_budget.validate_budget(**budget_values())


def test_budget_gate_still_blocks_over_cap_always_on_topology():
    with pytest.raises(SystemExit, match="exceeds the"):
        check_budget.validate_budget(**budget_values(deployment_mode="always_on", ephemeral_run_approved=False))


def test_budget_gate_rejects_reducing_variant_cap_or_monthly_estimate():
    with pytest.raises(SystemExit, match="cap is fixed"):
        check_budget.validate_budget(**budget_values(monthly_budget_usd=39))
    with pytest.raises(SystemExit, match="do not lower"):
        check_budget.validate_budget(**budget_values(estimated_monthly_usd=134.55))


@pytest.mark.parametrize(
    ("overrides", "expected_message"),
    [
        ({"allow_paid_apply": False}, "allow_paid_apply=true"),
        ({"ephemeral_run_approved": False}, "ephemeral_run_approved=true"),
        ({"learner_lab_credit_verified": False}, "verify Learner Lab credit"),
        ({"learner_lab_credit_remaining_usd": 39.99}, "reserve at least"),
        ({"ephemeral_estimated_cost_usd": 40.01}, "exceeds the"),
        ({"ephemeral_max_duration_hours": 6.01}, "at most 6 hours"),
        ({"ephemeral_estimated_cost_usd": 15.18}, "cannot be below"),
    ],
)
def test_budget_gate_fails_closed_for_unverified_or_over_cap_ephemeral_runs(overrides, expected_message):
    with pytest.raises(SystemExit, match=expected_message):
        check_budget.validate_budget(**budget_values(**overrides))
