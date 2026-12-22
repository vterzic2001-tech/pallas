# -*- coding: utf-8 -*-
"""Pripremi kopiju baze za Play screenshotove: demo korisnik + realna povijest."""
import os, shutil, sqlite3, sys, tempfile
from datetime import datetime, timedelta

PALLAS = r"C:\dev\universal-agent\builds\pallas"
sys.path.insert(0, PALLAS)
from werkzeug.security import generate_password_hash  # noqa: E402

TMP = os.path.join(os.environ.get("TEMP", tempfile.gettempdir()), "pallas_play_shots")
os.makedirs(TMP, exist_ok=True)
db = os.path.join(TMP, "pallas_play.db")
shutil.copy2(os.path.join(PALLAS, "output", "pallas.db"), db)

EMAIL = "you@example.com"
PASSWORD = "lozinka123"
LEVELS = {"sequences": 8, "analogies": 5, "matrices": 7, "working_memory": 5, "processing_speed": 6}

con = sqlite3.connect(db)
con.row_factory = sqlite3.Row
old = con.execute("SELECT id FROM users WHERE email = ?", (EMAIL,)).fetchall()
for r in old:
    uid = r["id"]
    for t in ["pokusaji", "iq_tests", "user_seen_tasks", "calibration_log", "level_mastery", "test_run_tasks", "zadaci", "test_runs"]:
        con.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
    con.execute("DELETE FROM users WHERE id = ?", (uid,))
cur = con.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)", (EMAIL, generate_password_hash(PASSWORD)))
uid = cur.lastrowid

# posljednje 3 sesije: [tocno, tocno, netocno] na razini L -> prikazana razina = L
now = datetime.now()
pattern = [  # (days_ago, hour, difficulty_offset, is_correct)
    (6, 18, -2, 1), (6, 18, -2, 0),
    (5, 19, -1, 1), (5, 19, -1, 1),
    (4, 17, -2, 1),
    (3, 20, -1, 0), (3, 20, -1, 1),
    (2, 18, 0, 1), (2, 18, 0, 0),
    (1, 19, 0, 1),
    (0, 8, 0, 1), (0, 8, 0, 0),
]
for cat, L in LEVELS.items():
    for i, (days_ago, hour, off, ok) in enumerate(pattern):
        ts = (now - timedelta(days=days_ago)).replace(hour=hour, minute=(i * 7 + 3) % 60, second=11).strftime("%Y-%m-%d %H:%M:%S")
        con.execute(
            "INSERT INTO pokusaji (user_id, zadatak_id, category_slug, difficulty, user_index, correct_index, is_correct, time_ms, explanation, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (uid, None, cat, max(1, L + off), 0, 2 if ok == 0 else 0, ok, 9000 + i * 2500, "Train smarter.", ts),
        )

# kalibracijski baseline (za svaki slucaj)
for cat, L in LEVELS.items():
    con.execute("INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated) VALUES (?,?,?,?,1)", (uid, cat, L, L))

# povijest IQ testova (stariji -> noviji)
tests = [
    (now - timedelta(days=4), 44, 105, 700000, 92),
    (now - timedelta(days=2), 64, 105, 560000, 112),
    (now - timedelta(days=1), 74, 105, 480000, 122),
]
for ts, score, total, tms, iq in tests:
    con.execute(
        "INSERT INTO iq_tests (user_id, score, total, time_ms, estimated_iq, task_ids_json, user_answers_json, created_at) VALUES (?,?,?,?,?,?,?,?)",
        (uid, score, total, tms, iq, "[]", "[]", ts.strftime("%Y-%m-%d %H:%M:%S")),
    )
con.commit()
print("uid:", uid, "email:", EMAIL, "pw:", PASSWORD)
print("attempts:", con.execute("SELECT COUNT(*) FROM pokusaji WHERE user_id=?", (uid,)).fetchone()[0])
print("db:", db)
con.close()

