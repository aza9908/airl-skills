"""Database test suites, run from pytest only when a test database is configured.

  TEST_DATABASE_URL=postgresql://user@host/testdb python3 -m pytest tests/test_db_suites.py

A separate variable on purpose: a DATABASE_URL left in the shell for a real app must
not make pytest write to that database. The suites get TEST_DATABASE_URL as their
DATABASE_URL and create and drop scratch schemas (scratch_int_*, test_airl_*).
Never point it at a production database. Without it the suites are skipped.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def db_env():
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("TEST_DATABASE_URL is not set (needs a throwaway PostgreSQL test database)")
    if not shutil.which("psql"):
        pytest.skip("psql is not installed")
    return dict(os.environ, DATABASE_URL=dsn)


def test_integrations_outbox_suite():
    env = db_env()
    pytest.importorskip("psycopg")
    script = ROOT / "skills" / "airl-integrations" / "tests" / "test_outbox.py"
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=900, env=env)
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]


def test_modules_suite():
    env = db_env()
    script = ROOT / "skills" / "airl-modules" / "scripts" / "test_modules.sh"
    r = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=900, env=env)
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]
