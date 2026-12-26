"""Regression tests guarding against cross-platform deployment & config issues."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UTF8_BOM = b"\xef\xbb\xbf"


def test_deploy_configs_have_no_utf8_bom_and_valid_json():
    vercel_path = ROOT / "frontend" / "vercel.json"
    req_path = ROOT / "backend" / "requirements.txt"

    assert not vercel_path.read_bytes().startswith(UTF8_BOM), "frontend/vercel.json contains a UTF-8 BOM"
    assert not req_path.read_bytes().startswith(UTF8_BOM), "backend/requirements.txt contains a UTF-8 BOM"

    parsed = json.loads(vercel_path.read_text(encoding="utf-8"))
    assert isinstance(parsed, dict)


def test_windows_only_packages_are_platform_scoped():
    lines = (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8").splitlines()
    for line in lines:
        stripped = line.strip().lower()
        if stripped.startswith("pywin32"):
            assert "sys_platform" in stripped and "win32" in stripped, (
                f"Windows-only dependency must be platform-scoped for Linux deploys: {line}"
            )


def test_env_example_has_required_keys_and_no_real_secrets():
    env_example = (ROOT / "backend" / ".env.example").read_text(encoding="utf-8")
    for key in ("DATABASE_URL", "SECRET_KEY", "LLM_API_KEY", "FRONTEND_URL"):
        assert f"{key}=" in env_example, f"Missing {key} in backend/.env.example"
    for leaked_prefix in ("AIza", "gsk_", "neondb_owner"):
        assert leaked_prefix not in env_example, f"Possible real secret leaked in .env.example: {leaked_prefix}"
