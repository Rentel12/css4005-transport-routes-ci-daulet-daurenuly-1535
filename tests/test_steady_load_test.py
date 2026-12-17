import pytest

from scripts.steady_load_test import request_failed


@pytest.mark.parametrize("status", [0, 199, 300, 404, 500])
def test_load_test_counts_non_2xx_responses_as_failures(status):
    assert request_failed(status)


@pytest.mark.parametrize("status", [200, 201, 204, 299])
def test_load_test_accepts_2xx_responses(status):
    assert not request_failed(status)
