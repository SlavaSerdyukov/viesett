"""Verify that the local runner owns only one synthetic stage at a time."""

import subprocess
from pathlib import Path

import pytest

from scripts import local_qa


def test_environment_isolated_from_operator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in (
        "VIESETT_DATABASE_URL",
        "VIESETT_TEST_DATABASE_URL",
        "VIESETT_STORAGE_ROOT",
        "VIESETT_ASSISTANT_PROVIDER",
        "PGHOST",
        "OPENAI_API_KEY",
        "PYTEST_ADDOPTS",
    ):
        monkeypatch.setenv(key, "operator-value")
    env = local_qa.environment(tmp_path)
    assert "operator-value" not in env.values()
    assert env["VIESETT_DATABASE_URL"] == env["VIESETT_TEST_DATABASE_URL"]
    assert f"host={tmp_path}&" in env["VIESETT_DATABASE_URL"]
    assert env["PGHOST"] == env["HOME"] == env["TMPDIR"] == str(tmp_path)
    assert env["VIESETT_STORAGE_ROOT"] == str(tmp_path / "objects")
    assert env["COVERAGE_FILE"] == str(tmp_path / ".coverage")


@pytest.mark.parametrize("error", [None, RuntimeError, KeyboardInterrupt])
def test_cleanup_only_owns_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: type[BaseException] | None
) -> None:
    marker = tmp_path / "preserve"
    marker.write_text("unchanged")
    stages: list[Path] = []

    def fake_check(stage: str, work: Path, env: dict[str, str], group: str) -> None:
        stages.append(work)
        assert work.stat().st_mode & 0o077 == 0
        (work / "output").write_bytes(b"synthetic")
        (work / "pg").symlink_to(tmp_path, target_is_directory=True)
        if error is not None:
            raise error

    monkeypatch.setattr(local_qa, "check", fake_check)
    if error is None:
        local_qa.run_stage("web", "hotfix")
    else:
        with pytest.raises(error):
            local_qa.run_stage("web", "hotfix")
    assert len(stages) == 1 and not stages[0].exists()
    assert marker.read_text() == "unchanged"


def test_failed_shutdown_preserves_stage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Keep even the intentionally retained test stage inside pytest's own temporary directory.
    work = tmp_path / "stage"
    data = work / "pg"
    data.mkdir(parents=True)
    pid_file = data / "postmaster.pid"
    pid_file.write_text("synthetic")
    monkeypatch.setattr("scripts.local_qa.tempfile.mkdtemp", lambda **kwargs: str(work))
    monkeypatch.setattr(local_qa, "check", lambda *args: None)

    def reject_stop(env: dict[str, str], *args: str) -> None:
        assert args == ("pg_ctl", "-D", str(data.resolve()), "-m", "fast", "-w", "stop")
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(local_qa, "run", reject_stop)
    with pytest.raises(subprocess.CalledProcessError):
        local_qa.run_stage("smoke", "hotfix")
    assert pid_file.exists()
