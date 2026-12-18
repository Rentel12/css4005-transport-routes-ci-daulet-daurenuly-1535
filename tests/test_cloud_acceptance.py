import pytest

from scripts.cloud_acceptance import CheckFailure, parse_replica_status


def test_replica_status_accepts_healthy_threads_within_rpo_window():
    output = """
Replica_IO_Running: Yes
Replica_SQL_Running: Yes
Seconds_Behind_Source: 42
"""

    assert parse_replica_status(output) == {"io": "Yes", "sql": "Yes", "lag_seconds": 42}


@pytest.mark.parametrize(
    "output",
    [
        "Replica_IO_Running: Connecting\nReplica_SQL_Running: Yes\nSeconds_Behind_Source: 0",
        "Replica_IO_Running: Yes\nReplica_SQL_Running: No\nSeconds_Behind_Source: 0",
        "Replica_IO_Running: Yes\nReplica_SQL_Running: Yes\nSeconds_Behind_Source: NULL",
        "Replica_IO_Running: Yes\nReplica_SQL_Running: Yes\nSeconds_Behind_Source: 3601",
    ],
)
def test_replica_status_rejects_broken_or_over_rpo_replication(output):
    with pytest.raises(CheckFailure):
        parse_replica_status(output)
