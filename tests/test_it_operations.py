"""The safety-net commands in the helper scripts: offsite copies, the restore
test, the SSO wizard and the support bundle, on both install paths."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

SCRIPTS = {
    "docker": ROOT / "hicsum.sh",
    "service": ROOT / "deploy" / "linux" / "hicsum-service.sh",
}


@pytest.mark.parametrize("script", SCRIPTS.values(), ids=SCRIPTS.keys())
@pytest.mark.parametrize(
    "needle",
    [
        "cmd_verify_backup",
        "offsite_copy",
        "cmd_sso",
        "cmd_support_bundle",
        "BACKUP_OFFSITE_DEST",
        "SSO_SECRET_EXPIRES",
        "settings-redacted.env",
        "mark_safety",
    ],
)
def test_helper_offers_the_safety_net_commands(script, needle):
    assert needle in script.read_text(), f"{script.name} lost {needle}"


@pytest.mark.parametrize("script", SCRIPTS.values(), ids=SCRIPTS.keys())
def test_helper_dispatches_the_new_commands(script):
    text = script.read_text()
    for cmd in ("verify-backup", "sso", "support-bundle"):
        assert re.search(rf"^\s*{re.escape(cmd)}\)", text, re.M), f"{script.name} doesn't dispatch {cmd}"


def test_monthly_restore_test_is_scheduled():
    """schedule-jobs (Docker) writes the monthly verify cron line, and the
    service installer has a systemd timer for it."""
    docker = SCRIPTS["docker"].read_text()
    assert "verify-backup >>" in docker
    service = SCRIPTS["service"].read_text()
    assert "hicsum-verify.timer" in service
    assert "OnCalendar=*-*-01" in service


def test_offsite_copy_copies_prunes_and_survives_a_missing_share(tmp_path):
    """A backup lands offsite, old offsite copies are pruned, and an unmounted
    share fails the copy loudly without failing the backup."""
    functions = subprocess.run(
        ["sed", "-n", "/^offsite_copy()/,/^}/p", str(SCRIPTS["docker"])],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "BACKUP_OFFSITE_DEST" in functions
    local = tmp_path / "backups"
    dest = tmp_path / "offsite"
    local.mkdir()
    dest.mkdir()
    for n in range(3):
        (dest / f"hicsum-2026-01-0{n + 1}-000000.tar.gz").write_bytes(b"old")
    new = local / "hicsum-2026-02-01-000000.tar.gz"
    new.write_bytes(b"backup bytes")

    def run(dest_path):
        # Relative paths, because an absolute Windows path (C:/...) has a colon
        # and would read as an rclone remote on a developer machine.
        program = (
            "set -euo pipefail\nsay() { printf '%s\\n' \"$*\"; }\n"
            "mark_safety() { :; }\n"
            f"BACKUP_KEEP=3\nBACKUP_OFFSITE_DEST='{dest_path}'\n"
            + functions
            + "\noffsite_copy 'backups/"
            + new.name
            + "'"
        )
        return subprocess.run(["bash", "-c", program], capture_output=True, text=True, cwd=tmp_path)

    done = run("offsite")
    assert done.returncode == 0 and "Offsite copy saved" in done.stdout
    kept = sorted(f.name for f in dest.iterdir())
    # The newest BACKUP_KEEP files stay: the new copy and the two newest old ones.
    assert new.name in kept and len(kept) == 3

    gone = run("not-mounted")
    assert gone.returncode == 0  # the backup itself must not fail
    assert "offsite copy failed" in gone.stdout and "mounted" in gone.stdout


@pytest.mark.parametrize("script", SCRIPTS.values(), ids=SCRIPTS.keys())
def test_support_bundle_redaction_hides_every_secret(script):
    """The sed program the support bundle uses leaves no secret value readable."""
    text = script.read_text()
    match = re.search(r"sed -E '([^']+)' \"\$ENV_FILE\" > \"\$work/settings-redacted.env\"", text)
    assert match, f"{script.name} no longer redacts .env the expected way"
    sample = (
        "SITE_ADDRESS=attendance.example.edu\n"
        "DJANGO_SECRET_KEY=abc123\n"
        "POSTGRES_PASSWORD=hunter2\n"
        "EMAIL_HOST_PASSWORD=relay-pass\n"
        "SSO_OIDC_CLIENT_SECRET=entra-secret\n"
        "BACKUP_PASSPHRASE_FILE=/root/pass\n"
        "LOG_FORMAT=text\n"
    )
    out = subprocess.run(["sed", "-E", match.group(1)], input=sample, capture_output=True, text=True, check=True).stdout
    assert "SITE_ADDRESS=attendance.example.edu" in out and "LOG_FORMAT=text" in out
    for secret in ("abc123", "hunter2", "relay-pass", "entra-secret", "/root/pass"):
        assert secret not in out
    assert out.count("[hidden]") >= 4


def test_windows_support_bundle_redacts_too():
    text = (ROOT / "deploy" / "windows" / "support-bundle.ps1").read_text()
    assert "SECRET|PASSWORD|PASSPHRASE|TOKEN|KEY" in text
    assert "[hidden]" in text


@pytest.mark.parametrize("script", SCRIPTS.values(), ids=SCRIPTS.keys())
def test_backups_report_heartbeats_to_the_app(script):
    """Backups, offsite copies and restore tests also tell the running app
    (manage.py record_backup), so the Site check page and health alerts see them."""
    text = script.read_text()
    assert "record_backup --note" in text, f"{script.name} doesn't record backups"
    assert "record_backup --offsite" in text
    assert "record_backup --verified" in text


def test_docker_updates_roll_back_and_run_weekly():
    """hicsum.sh: a failed update rolls itself back, rollback can be run by hand,
    and schedule-jobs sets up the Sunday update and the hourly health check."""
    text = SCRIPTS["docker"].read_text()
    for needle in (
        "auto_update",
        "rollback_to",
        "cmd_rollback",
        "AUTO_UPDATES",
        "AUTO_UPDATE_WAIT_DAYS",
        "last-update-report.txt",
        "update --auto >>",
        "check_health >>",
        "verify_app",
    ):
        assert needle in text, f"hicsum.sh lost {needle}"
    assert re.search(r"^\s*rollback\)", text, re.M), "hicsum.sh doesn't dispatch rollback"


def test_service_install_checks_health_hourly_and_smoke_tests_updates():
    text = SCRIPTS["service"].read_text()
    assert "hicsum-health.timer" in text
    assert "check_health" in text
    assert "smoke_test" in text
    assert "record_update" in text
