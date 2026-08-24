import pytest

from tablet_ai.database import logging_service, query_service


def test_query_server_metrics_average(temp_db):
    logging_service.write_server_metrics_snapshot(10.0, 500.0, 1300.0, None, 60.0)
    logging_service.write_server_metrics_snapshot(20.0, 600.0, 1200.0, None, 70.0)

    result = query_service.query_server_metrics("ram_used_mb", "average", "all")
    assert result.rows[0]["value"] == pytest.approx(550.0)
    assert not result.truncated


def test_query_server_metrics_latest_respects_limit(temp_db):
    for i in range(5):
        logging_service.write_server_metrics_snapshot(float(i), 500.0, 1300.0, None, float(i))

    result = query_service.query_server_metrics("cpu_pct", "latest", "all", limit=2)
    assert len(result.rows) == 2
    assert result.truncated  # hit the limit exactly -> truncated=True


def test_disallowed_metric_rejected(temp_db):
    with pytest.raises(query_service.QueryError):
        query_service.query_server_metrics("nonexistent_column", "average", "all")


def test_disallowed_aggregation_rejected(temp_db):
    with pytest.raises(query_service.QueryError):
        query_service.query_server_metrics("cpu_pct", "sum", "all")


def test_disallowed_range_rejected(temp_db):
    with pytest.raises(query_service.QueryError):
        query_service.query_server_metrics("cpu_pct", "average", "3 weeks")


def test_query_logs_filters_by_level(temp_db):
    logging_service.log_system_event("info", "test", "just info")
    logging_service.log_system_event("error", "test", "something broke")

    result = query_service.query_logs(level="error")
    assert len(result.rows) == 1
    assert result.rows[0]["level"] == "error"


def test_query_logs_disallowed_level_rejected(temp_db):
    with pytest.raises(query_service.QueryError):
        query_service.query_logs(level="critical")


def test_row_limit_is_clamped_to_max(temp_db):
    for i in range(3):
        logging_service.log_system_event("info", "test", f"event {i}")
    # Requesting an absurd limit should clamp, not error or return unbounded rows.
    result = query_service.query_logs(limit=10_000_000)
    assert len(result.rows) == 3  # only 3 rows exist, so this also proves clamping didn't break the query
