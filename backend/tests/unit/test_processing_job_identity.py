from src.workers.tasks import _is_superseded_processing_job


def test_processing_job_identity_skips_only_an_replaced_attempt():
    task = {"source_metadata": {"processing_job_id": "current-job"}}

    assert _is_superseded_processing_job(task, "old-job") is True
    assert _is_superseded_processing_job(task, "current-job") is False
    assert _is_superseded_processing_job(task, None) is False


def test_processing_job_identity_allows_legacy_tasks_without_a_job_id():
    assert _is_superseded_processing_job({"source_metadata": {}}, "old-job") is False
    assert _is_superseded_processing_job(None, "old-job") is False
