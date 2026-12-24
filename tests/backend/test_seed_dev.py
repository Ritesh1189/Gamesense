"""The demo seed script must work on a fresh database AND on one that already has part of the demo data
(that is exactly what an existing developer database looks like after an upgrade)."""
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"


def run(db_url, *args):
    env = {**os.environ, "DATABASE_URL": db_url, "FLASK_APP": "run.py", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, *args], cwd=BACKEND, env=env, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def count(path, table, where="1=1"):
    with sqlite3.connect(path) as c:
        return c.execute(f"select count(*) from {table} where {where}").fetchone()[0]


def test_seed_is_idempotent_and_repairs_partial_data(tmp_path):
    db = tmp_path / "seed_test.db"
    url = f"sqlite:///{db.as_posix()}"
    run(url, "-m", "flask", "db", "upgrade")

    first = run(url, "scripts/seed_dev.py")
    assert "admin, school DYP, class 10-A, demo teacher" in first and "DYP-TEA-001 / Teacher12345" in first
    assert count(db, "games") == 4 and count(db, "game_levels") == 23 and count(db, "skill_categories") == 20
    assert count(db, "teachers") == 1 and count(db, "teacher_class_assignments") == 1

    again = run(url, "scripts/seed_dev.py")
    assert "nothing (everything already existed)" in again
    assert count(db, "teachers") == 1 and count(db, "admin_users") == 1 and count(db, "schools") == 1

    # An older database that has the admin and school but no demo teacher (the real-world failure):
    with sqlite3.connect(db) as c:
        c.execute("delete from teacher_class_assignments")
        c.execute("delete from teachers")
    repaired = run(url, "scripts/seed_dev.py")
    assert "Newly created: demo teacher" in repaired
    assert count(db, "teachers") == 1 and count(db, "teacher_class_assignments") == 1
    assert count(db, "admin_users") == 1 and count(db, "schools") == 1          # nothing else was duplicated
