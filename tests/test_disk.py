import pytest

from fleetops.cpu import heavy_job_admission
from fleetops.disk import DeletionRequest, deletion_allowed, disk_mode, growth_is_anomalous

POLICY = {
    "pause_available_memory_mib_below": 3072,
    "pause_load_above": 12,
    "overnight_available_memory_mib_below": 1536,
    "overnight_load_above": 8,
}


@pytest.mark.parametrize(
    ("percent", "mode"),
    [
        (0, "normal"),
        (64.9, "normal"),
        (65, "clean_more_often"),
        (79.9, "clean_more_often"),
        (80, "prioritize_verified_cleanup"),
        (89.9, "prioritize_verified_cleanup"),
        (90, "pause_nonessential"),
        (94.9, "pause_nonessential"),
        (95, "protective"),
        (100, "protective"),
    ],
)
def test_disk_ladder_boundaries(percent, mode):
    assert disk_mode(percent) == mode


def test_disk_percent_must_be_in_range():
    with pytest.raises(ValueError):
        disk_mode(100.1)
    with pytest.raises(ValueError):
        disk_mode(-1)
    with pytest.raises(TypeError):
        disk_mode(True)


def test_growth_anomaly_matches_the_eight_to_twenty_example():
    usual = 8 * 1024**3
    assert growth_is_anomalous(usual, 20 * 1024**3, 2.5)
    assert growth_is_anomalous(usual, int(usual * 2.5) - 1, 2.5) is False
    assert growth_is_anomalous(0, 0, 2.5) is False
    assert growth_is_anomalous(0, 1, 2.5) is True
    with pytest.raises(ValueError):
        growth_is_anomalous(1, 1, 1)


def test_deletion_requires_every_condition_and_refuses_protected_paths():
    good = DeletionRequest(
        task_verified_complete=True,
        delivery_confirmed=True,
        records_preserved=True,
        downstream_clear=True,
        in_allowlist=True,
        retention_clear=True,
    )
    assert deletion_allowed(good)
    assert deletion_allowed(
        DeletionRequest(
            task_verified_complete=True,
            delivery_confirmed=True,
            records_preserved=True,
            downstream_clear=True,
            in_allowlist=True,
            retention_clear=True,
            protected=True,
        )
    ) is False
    for field in (
        "task_verified_complete",
        "delivery_confirmed",
        "records_preserved",
        "downstream_clear",
        "in_allowlist",
        "retention_clear",
    ):
        blocked = DeletionRequest(**{**good.__dict__, field: False})
        assert deletion_allowed(blocked) is False


def test_cpu_admission_boundaries():
    assert heavy_job_admission(3072, 12, POLICY) == "ok"
    assert heavy_job_admission(3071.9, 1, POLICY) == "pause_memory"
    assert heavy_job_admission(4000, 12.01, POLICY) == "pause_load"
    assert heavy_job_admission(1536, 7.9, POLICY, overnight=True) == "ok"
    assert heavy_job_admission(1536, 8, POLICY, overnight=True) == "pause_load"
    assert heavy_job_admission(1535, 1, POLICY, overnight=True) == "pause_memory"
