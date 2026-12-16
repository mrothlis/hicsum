import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_every_setting_in_env_example_is_read_somewhere():
    names = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]+)=", (ROOT / ".env.example").read_text(), re.M))
    code = "".join(
        p.read_text()
        for p in [
            *ROOT.glob("config/*.py"),
            *ROOT.glob("hicsum/**/*.py"),
            ROOT / "docker-compose.yml",
            # Some settings are read by the helper scripts, not the app:
            # BACKUP_OFFSITE_DEST, SSO_SECRET_EXPIRES and friends.
            ROOT / "hicsum.sh",
            ROOT / "deploy" / "linux" / "hicsum-service.sh",
        ]
    )
    compose_only = {"COMPOSE_PROFILES"}
    missing = sorted(n for n in names - compose_only if n not in code)
    assert not missing, missing
