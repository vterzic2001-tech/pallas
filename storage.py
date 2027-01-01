import json
import os
import re
import sqlite3
import random
import time

DB_PATH = os.getenv("DB_PATH", "output/pallas.db")

ALL_CATEGORIES = ["sequences", "analogies", "matrices", "working_memory", "processing_speed"]


def _backup_dir():
    return os.path.join(os.path.dirname(os.path.abspath(DB_PATH)), "backups")


def backup_db(keep=7):
    """Konzistentna kopija baze (sqlite backup API) u <db_dir>/backups; cuva zadnjih `keep`."""
    if not DB_PATH or not os.path.exists(DB_PATH):
        return None
    bdir = _backup_dir()
    os.makedirs(bdir, exist_ok=True)
    dest = os.path.join(bdir, f"pallas-{time.strftime('%Y%m%d-%H%M%S')}.db")
    src = sqlite3.connect(DB_PATH, timeout=15)
    dst = sqlite3.connect(dest)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    files = sorted(f for f in os.listdir(bdir) if f.startswith("pallas-") and f.endswith(".db"))
    for old in files[:-max(1, keep)]:
        try:
            os.remove(os.path.join(bdir, old))
        except OSError:
            pass
    return dest


def maybe_daily_backup(keep=7):
    """Jedna kopija dnevno (na prvom zahtjevu/startu toga dana), cuva zadnjih `keep`."""
    if not DB_PATH or not os.path.exists(DB_PATH):
        return None
    bdir = _backup_dir()
    today = time.strftime("%Y%m%d")
    if os.path.isdir(bdir) and any(f.startswith(f"pallas-{today}") for f in os.listdir(bdir)):
        return None
    return backup_db(keep=keep)

def get_conn():
    d = os.path.dirname(DB_PATH)
    if d: os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout = 15000")
    except sqlite3.Error:
        pass
    return conn

_WM_PRODUCTS = sorted({a * b for a in range(1, 10) for b in range(1, 10)})


def _wm_answer_kind(question):
    """Vrsta odgovora za working-memory pitanje: (vrsta, min, max)."""
    q = (question or "").lower()
    if "what was the" in q or "reverse this sequence, what is the" in q:
        return "digit", 1, 9
    if "product" in q:
        return "product", _WM_PRODUCTS[0], _WM_PRODUCTS[-1]
    if "difference" in q:
        return "range", 0, 8
    if "three middle" in q or "second, and last" in q:
        return "range", 3, 27
    if "first and last" in q:
        return "range", 2, 18
    return "range", 0, 99


def _wm_option_ok(question, opt):
    kind, lo, hi = _wm_answer_kind(question)
    s = str(opt).strip()
    if not re.fullmatch(r"-?\d+", s):
        return False
    v = int(s)
    if kind == "digit":
        return 1 <= v <= 9
    if kind == "product":
        return v in _WM_PRODUCTS
    return lo <= v <= hi


def _wm_build_options(question, seq_digits, correct_str, rng):
    """Plausibilni distraktori: jednoznamenkasti za pitanja o nizu, realni rasponi za racunska pitanja."""
    correct = int(str(correct_str).strip())
    kind, lo, hi = _wm_answer_kind(question)
    if kind == "digit":
        opts = {correct}
        pool = [d for d in seq_digits if d != correct]
        rng.shuffle(pool)
        for d in pool:
            if len(opts) >= 4:
                break
            opts.add(d)
        while len(opts) < 4:
            opts.add(rng.randint(1, 9))
        return [str(v) for v in opts]
    cand = [v for v in (_WM_PRODUCTS if kind == "product" else range(lo, hi + 1)) if v != correct]
    rng.shuffle(cand)
    cand.sort(key=lambda v: abs(v - correct))
    picks = [correct] + rng.sample(cand[:6], 3)
    return [str(v) for v in picks]


def migrate_working_memory_options(c):
    """Ispravi distraktore u banci working_memory (npr. dvoznamenkasti broj uz jednoznamenkasti odgovor)."""
    rows = c.execute("SELECT id, stem, options_json, correct_index FROM question_bank WHERE category_slug = 'working_memory'").fetchall()
    fixed = 0
    for r in rows:
        stem = r["stem"] or ""
        seq_part, sep, question = stem.partition("|||")
        if not sep:
            continue
        question = question.strip()
        try:
            opts = json.loads(r["options_json"] or "[]")
        except Exception:
            continue
        ci = r["correct_index"]
        if not isinstance(ci, int) or ci < 0 or ci >= len(opts):
            continue
        correct_str = str(opts[ci]).strip()
        if not re.fullmatch(r"-?\d+", correct_str):
            continue
        if len(opts) == 4 and len(set(str(o) for o in opts)) == 4 and all(_wm_option_ok(question, o) for o in opts):
            continue
        seq_digits = [int(x.strip()) for x in seq_part.split(",") if re.fullmatch(r"\d+", x.strip())]
        rng = random.Random(r["id"])
        new_opts = _wm_build_options(question, seq_digits, correct_str, rng)
        rng.shuffle(new_opts)
        c.execute("UPDATE question_bank SET options_json = ?, correct_index = ? WHERE id = ?",
                  (json.dumps(new_opts), new_opts.index(correct_str), r["id"]))
        fixed += 1
    return fixed

def init_db():
    with get_conn() as c:
        try:
            c.execute("PRAGMA journal_mode=WAL")  # manje 'database is locked' pod vise gunicorn threadova
        except sqlite3.Error:
            pass
        c.executescript("""
            CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, plan TEXT DEFAULT 'free', pro_expires_at TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL, description TEXT);
            CREATE TABLE IF NOT EXISTS zadaci (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, category_slug TEXT NOT NULL, difficulty INTEGER NOT NULL, stem TEXT NOT NULL, options_json TEXT NOT NULL, correct_index INTEGER NOT NULL, rule TEXT NOT NULL, derivation TEXT, why_wrong_json TEXT, grid_json TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS pokusaji (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, zadatak_id INTEGER, category_slug TEXT NOT NULL, difficulty INTEGER NOT NULL, user_index INTEGER NOT NULL, correct_index INTEGER NOT NULL, is_correct INTEGER NOT NULL, time_ms INTEGER, explanation TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS iq_tests (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL, time_ms INTEGER, estimated_iq INTEGER, task_ids_json TEXT, user_answers_json TEXT, share_token TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS landing_views (id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE INDEX IF NOT EXISTS idx_landing_views_created ON landing_views(created_at);
            CREATE TABLE IF NOT EXISTS daily_usage (
                user_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                metric TEXT NOT NULL,
                count INTEGER DEFAULT 0,
                PRIMARY KEY (user_id, day, metric)
            );
            CREATE TABLE IF NOT EXISTS pro_interest (
                user_id INTEGER PRIMARY KEY,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS entitlements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product TEXT NOT NULL,
                purchase_token TEXT UNIQUE,
                status TEXT DEFAULT 'active',
                expires_at TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_entitlements_user ON entitlements(user_id);
            CREATE TABLE IF NOT EXISTS user_seen_tasks (user_id INTEGER NOT NULL, task_id INTEGER NOT NULL, seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (user_id, task_id));
            CREATE TABLE IF NOT EXISTS level_mastery (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, category_slug TEXT NOT NULL, level INTEGER NOT NULL, mastered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, announced INTEGER DEFAULT 0, UNIQUE(user_id, category_slug, level));
            CREATE TABLE IF NOT EXISTS question_bank (id INTEGER PRIMARY KEY AUTOINCREMENT, category_slug TEXT NOT NULL, difficulty INTEGER NOT NULL, stem TEXT NOT NULL, options_json TEXT NOT NULL, correct_index INTEGER NOT NULL, rule TEXT NOT NULL, derivation TEXT, why_wrong_json TEXT, grid_json TEXT, times_served INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE INDEX IF NOT EXISTS idx_pokusaji_user ON pokusaji(user_id);
            CREATE TABLE IF NOT EXISTS calibration_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category_slug TEXT NOT NULL,
                starting_level INTEGER NOT NULL,
                current_level INTEGER NOT NULL,
                is_calibrated INTEGER DEFAULT 0,
                after_attempt_id INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS test_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                mode TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                total_questions INTEGER NOT NULL,
                current_index INTEGER DEFAULT 0,
                current_difficulty INTEGER NOT NULL,
                score INTEGER DEFAULT 0,
                time_ms INTEGER DEFAULT 0,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                finished_at TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS test_run_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                task_id INTEGER NOT NULL,
                position INTEGER NOT NULL,
                difficulty INTEGER NOT NULL,
                category_slug TEXT NOT NULL,
                user_index INTEGER,
                is_correct INTEGER,
                time_ms INTEGER,
                answered_at TIMESTAMP,
                UNIQUE(run_id, position)
            );
            CREATE INDEX IF NOT EXISTS idx_test_run_tasks_run ON test_run_tasks(run_id);
            CREATE INDEX IF NOT EXISTS idx_test_runs_user ON test_runs(user_id, status);
            CREATE TABLE IF NOT EXISTS user_activity (user_id INTEGER NOT NULL, day TEXT NOT NULL, PRIMARY KEY (user_id, day));
            CREATE TABLE IF NOT EXISTS daily_answers (user_id INTEGER NOT NULL, day TEXT NOT NULL, question_id INTEGER NOT NULL, user_index INTEGER, is_correct INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (user_id, day));
        """)
        # Migracija starijih baza: CREATE TABLE IF NOT EXISTS ne dira postojece tablice,
        # pa svaki put provjeri da sve kolone koje kod ocekuje postoje (npr. stara Render baza).
        expected_cols = {
            "users": {"plan": "TEXT DEFAULT 'free'", "pro_expires_at": "TEXT", "from_guest": "INTEGER DEFAULT 0", "claimed_at": "TEXT"},
            "zadaci": {"derivation": "TEXT", "why_wrong_json": "TEXT", "grid_json": "TEXT"},
            "pokusaji": {"time_ms": "INTEGER", "explanation": "TEXT"},
            "iq_tests": {"task_ids_json": "TEXT", "user_answers_json": "TEXT", "share_token": "TEXT"},
            "question_bank": {"derivation": "TEXT", "why_wrong_json": "TEXT", "grid_json": "TEXT", "times_served": "INTEGER DEFAULT 0"},
            "calibration_log": {"starting_level": "INTEGER", "current_level": "INTEGER", "is_calibrated": "INTEGER DEFAULT 0", "after_attempt_id": "INTEGER DEFAULT 0"},
            "test_runs": {"score": "INTEGER DEFAULT 0", "time_ms": "INTEGER DEFAULT 0", "finished_at": "TIMESTAMP"},
            "test_run_tasks": {"user_index": "INTEGER", "is_correct": "INTEGER", "time_ms": "INTEGER", "answered_at": "TIMESTAMP"},
            "level_mastery": {"announced": "INTEGER DEFAULT 0"},
        }
        for table, cols in expected_cols.items():
            have = [r[1] for r in c.execute(f"PRAGMA table_info({table})").fetchall()]
            if not have:
                continue
            for col, ddl in cols.items():
                if col not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
                    print(f"[MIGRATE] {table}.{col} added")
        c.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_iq_tests_share ON iq_tests(share_token)")
        # Backfill aktivnosti iz postojecih pokusaja i testova (idempotentno)
        c.execute("INSERT OR IGNORE INTO user_activity (user_id, day) SELECT DISTINCT user_id, date(created_at) FROM pokusaji WHERE user_id IS NOT NULL")
        c.execute("INSERT OR IGNORE INTO user_activity (user_id, day) SELECT DISTINCT user_id, date(created_at) FROM iq_tests WHERE user_id IS NOT NULL")
        fixed_wm = migrate_working_memory_options(c)
        if fixed_wm:
            print(f"[MIGRATE] working_memory options fixed: {fixed_wm}")

def seed_db():
    cats = [
        ("sequences", "Number Sequences", "Find the rule governing a numeric sequence."),
        ("analogies", "Verbal Analogies", "Identify the semantic relation between word pairs."),
        ("matrices", "Matrix Reasoning", "Detect the pattern in a 3x3 grid."),
        ("working_memory", "Working Memory", "Hold and manipulate information in your head."),
        ("processing_speed", "Processing Speed", "Solve simple problems quickly and accurately."),
    ]
    with get_conn() as c:
        for slug, name, desc in cats:
            c.execute("INSERT OR IGNORE INTO categories (slug, name, description) VALUES (?,?,?)", (slug, name, desc))
    seed_question_bank()

def seed_question_bank():
    """Napuni ili osvjezi question_bank iz data/question_bank_seed.json (prazna baza ili promijenjen seed)."""
    import hashlib
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "question_bank_seed.json")
    if not os.path.exists(path):
        print("[SEED] data/question_bank_seed.json not found; question bank stays empty")
        return 0
    with open(path, "rb") as f:
        fingerprint = hashlib.sha256(f.read()).hexdigest()
    with get_conn() as c:
        c.execute("CREATE TABLE IF NOT EXISTS app_meta (key TEXT PRIMARY KEY, value TEXT)")
        row = c.execute("SELECT value FROM app_meta WHERE key = 'question_bank_seed_sha256'").fetchone()
        current_fp = row["value"] if row else None
        count = c.execute("SELECT COUNT(*) AS n FROM question_bank").fetchone()["n"]
        if count and current_fp == fingerprint:
            return 0
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        cols = payload["columns"]
        rows = payload["rows"]
        if count:
            # seed je noviji od baze (npr. stariji Render deploy) -> zamijeni banku
            c.execute("DELETE FROM question_bank")
        c.executemany(
            "INSERT INTO question_bank (" + ",".join(cols) + ") VALUES (" + ",".join("?" * len(cols)) + ")",
            rows,
        )
        c.execute("INSERT OR REPLACE INTO app_meta (key, value) VALUES ('question_bank_seed_sha256', ?)", (fingerprint,))
        print(f"[SEED] question_bank: {'refreshed' if count else 'inserted'} {len(rows)} tasks")
        return len(rows)

def create_user(email, password_hash):
    try:
        with get_conn() as c:
            cur = c.execute("INSERT INTO users (email, password_hash) VALUES (?,?)", (email, password_hash))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        return None


GUEST_EMAIL_DOMAIN = "guest.pallas.app"


def is_guest_email(email):
    return bool(email) and email.lower().endswith("@" + GUEST_EMAIL_DOMAIN)


def upgrade_guest_user(user_id, email, password_hash):
    """Gost -> pravi racun (email + lozinka). False ako email vec postoji ili korisnik nije gost."""
    try:
        with get_conn() as c:
            cur = c.execute(
                "UPDATE users SET email = ?, password_hash = ?, from_guest = 1, claimed_at = datetime('now') WHERE id = ? AND lower(email) LIKE ?",
                (email, password_hash, user_id, "%@" + GUEST_EMAIL_DOMAIN),
            )
            c.commit()
            return cur.rowcount > 0
    except sqlite3.IntegrityError:
        return False

def get_user_by_email(email):
    with get_conn() as c:
        r = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(r) if r else None

def get_user_by_id(uid):
    with get_conn() as c:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return dict(r) if r else None


def set_password(user_id, password_hash):
    with get_conn() as c:
        c.execute("UPDATE users SET password_hash = ? WHERE id = ?", (password_hash, user_id))

def save_task(user_id, task):
    with get_conn() as c:
        cur = c.execute("INSERT INTO zadaci (user_id, category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (user_id, task["category"], task["difficulty"], task["stem"], json.dumps(task["options"]), task["correct_index"], task["rule"], task.get("derivation", ""), json.dumps(task.get("why_wrong", {})), json.dumps(task.get("grid", []))))
        return cur.lastrowid

def get_task_by_id(task_id):
    with get_conn() as c:
        r = c.execute("SELECT * FROM zadaci WHERE id = ?", (task_id,)).fetchone()
    if not r: return None
    return {"id": r["id"], "user_id": r["user_id"], "category": r["category_slug"], "difficulty": r["difficulty"], "stem": r["stem"], "options": json.loads(r["options_json"]), "correct_index": r["correct_index"], "rule": r["rule"], "derivation": r["derivation"] or "", "why_wrong": json.loads(r["why_wrong_json"] or "{}"), "grid": json.loads(r["grid_json"] or "[]")}

def get_last_stem(user_id, category):
    with get_conn() as c:
        r = c.execute("SELECT stem FROM zadaci WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT 1", (user_id, category)).fetchone()
    return r["stem"] if r else None

_RULE_SIG_RE = re.compile(r"\d+")


def _rule_sig(rule):
    """Potpis tipa zadatka: pravilo bez brojeva ('Multiply by 2, then add 3.' -> 'multiply by n, then add n.')."""
    return _RULE_SIG_RE.sub("N", rule or "").strip().lower()


def _recent_rule_sigs(c, user_id, category, limit=2):
    rows = c.execute(
        "SELECT rule FROM zadaci WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT ?",
        (user_id, category, limit),
    ).fetchall()
    return [_rule_sig(r["rule"]) for r in rows if r["rule"]]


def get_bank_task(user_id, category, difficulty):
    """Odaberi pitanje iz banke za (kategorija, razina), pazeci da uzastopno ne daje isti tip zadatka."""
    with get_conn() as c:
        recent_sigs = _recent_rule_sigs(c, user_id, category, 2)
        avoid2 = set(recent_sigs[:2])
        avoid1 = set(recent_sigs[:1])

        def fetch(only_unseen):
            if only_unseen:
                q = ("SELECT * FROM question_bank WHERE category_slug = ? AND difficulty = ? "
                     "AND id NOT IN (SELECT task_id FROM user_seen_tasks WHERE user_id = ?) "
                     "ORDER BY times_served ASC, RANDOM() LIMIT 40")
                return c.execute(q, (category, difficulty, user_id)).fetchall()
            q = ("SELECT * FROM question_bank WHERE category_slug = ? AND difficulty = ? "
                 "ORDER BY times_served ASC, RANDOM() LIMIT 40")
            return c.execute(q, (category, difficulty)).fetchall()

        def pick(rows, avoid):
            for r in rows:
                options = json.loads(r["options_json"])
                if category == "matrices" and len(set(options)) < 4:
                    # Klasična 3x3 matrica mora imati 4 vizualno različite opcije. Odd-one-out figure smiju
                    # imati 3 iste + 1 različitu (opcije su iste figure kao u traci), pa njih ne brišemo.
                    grid = json.loads(r["grid_json"] or "[]")
                    if not (grid and isinstance(grid[0], str)):
                        c.execute("DELETE FROM question_bank WHERE id = ?", (r["id"],))
                        continue
                if avoid and _rule_sig(r["rule"]) in avoid:
                    continue
                return r
            return None

        rows_unseen = fetch(True)
        rows_all = None

        # 1) nevidjeno + drugi tip od zadnja 2; 2) bilo koje + drugi tip; 3) drugi tip od zadnjeg;
        # 4) tek onda bilo sto (npr. kad razina ima samo jedan tip zadataka)
        chosen = pick(rows_unseen, avoid2)
        if chosen is None:
            rows_all = fetch(False)
            chosen = pick(rows_all, avoid2)
        if chosen is None:
            chosen = pick(rows_unseen, avoid1)
        if chosen is None:
            if rows_all is None:
                rows_all = fetch(False)
            chosen = pick(rows_all, avoid1)
        if chosen is None:
            chosen = pick(rows_unseen, set())
        if chosen is None:
            if rows_all is None:
                rows_all = fetch(False)
            chosen = pick(rows_all, set())
        if chosen is None:
            return None

        r = chosen
        options = json.loads(r["options_json"])
        c.execute("UPDATE question_bank SET times_served = times_served + 1 WHERE id = ?", (r["id"],))
        # Zabilježi da je korisnik vidio ovo pitanje
        c.execute("INSERT OR REPLACE INTO user_seen_tasks (user_id, task_id) VALUES (?, ?)", (user_id, r["id"]))
        return {"category": r["category_slug"], "difficulty": r["difficulty"], "stem": r["stem"], "options": options, "correct_index": r["correct_index"], "rule": r["rule"], "derivation": r["derivation"], "why_wrong": json.loads(r["why_wrong_json"] or "{}"), "grid": json.loads(r["grid_json"] or "[]")}

def save_attempt(user_id, task_id, category, difficulty, user_index, correct_index, is_correct, time_ms, explanation):
    with get_conn() as c:
        c.execute("INSERT INTO pokusaji (user_id, zadatak_id, category_slug, difficulty, user_index, correct_index, is_correct, time_ms, explanation) VALUES (?,?,?,?,?,?,?,?,?)",
            (user_id, task_id, category, difficulty, user_index, correct_index, 1 if is_correct else 0, time_ms, explanation))

def get_progress(user_id):
    with get_conn() as c:
        rows = c.execute("SELECT category_slug, COUNT(*) AS total, SUM(is_correct) AS correct, AVG(time_ms) AS avg_time FROM pokusaji WHERE user_id = ? GROUP BY category_slug", (user_id,)).fetchall()
    return [dict(r) for r in rows]

def get_days_practiced(user_id):
    with get_conn() as c:
        r = c.execute("SELECT COUNT(DISTINCT substr(created_at, 1, 10)) AS d FROM pokusaji WHERE user_id = ?", (user_id,)).fetchone()
    return r["d"] if r and r["d"] else 0

def get_adaptive_difficulty(user_id, category):
    """FER logika: pad samo ako su 3 netocna NA ISTOJ RAZINI.
    Postuje zadnju kalibraciju / rucno odabranu razinu: gledaju se samo pokusaji nakon nje."""
    with get_conn() as c:
        cal = c.execute(
            "SELECT current_level, after_attempt_id FROM calibration_log WHERE user_id = ? AND category_slug = ? AND is_calibrated = 1 ORDER BY id DESC LIMIT 1",
            (user_id, category)
        ).fetchone()
        after_id = (cal["after_attempt_id"] or 0) if cal else 0
        rows = c.execute(
            "SELECT difficulty, is_correct FROM pokusaji WHERE user_id = ? AND category_slug = ? AND id > ? ORDER BY id DESC LIMIT 5",
            (user_id, category, after_id)
        ).fetchall()
        max_row = c.execute(
            "SELECT MAX(difficulty) as max_lvl FROM pokusaji WHERE user_id = ? AND category_slug = ? AND id > ?",
            (user_id, category, after_id)
        ).fetchone()

    if not rows:
        # Nema prakse nakon zadnje kalibracije -> baseline iz nje (ili 1)
        return cal["current_level"] if cal else 1

    max_level = max_row["max_lvl"] if max_row and max_row["max_lvl"] else 1
    current_diff = rows[0]["difficulty"]
    restore_level = max(1, max_level - 2)

    if len(rows) < 3:
        # Manje od 3 pokušaja - nema pada
        return current_diff

    # Gledaj zadnja 3 pokušaja
    recent = rows[:3]
    correct_count = sum(1 for r in recent if r["is_correct"])
    all_same_level = all(r["difficulty"] == recent[0]["difficulty"] for r in recent)

    if correct_count == 3:
        # 3/3 točno → NAPREDUJ
        return min(10, max(current_diff + 1, restore_level))
    elif correct_count in (1, 2):
        # 1/3 ili 2/3 → OSTANI
        return min(10, max(current_diff, restore_level))
    else:
        # 0/3 NETOČNO:
        if all_same_level:
            # Sva 3 netočna na ISTOJ razini → PADNI 1
            return max(restore_level, max(1, current_diff - 1))
        else:
            # Netočna na različitim razinama → OSTANI
            return current_diff

def get_total_attempts(user_id):
    with get_conn() as c:
        r = c.execute("SELECT COUNT(*) as count FROM pokusaji WHERE user_id = ?", (user_id,)).fetchone()
    return r["count"] if r else 0

def save_iq_test(user_id, score, total, time_ms, estimated_iq, task_ids=None, user_answers=None):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO iq_tests (user_id, score, total, time_ms, estimated_iq, task_ids_json, user_answers_json) VALUES (?,?,?,?,?,?,?)",
            (user_id, score, total, time_ms, estimated_iq, json.dumps(task_ids) if task_ids else "[]", json.dumps(user_answers) if user_answers else "[]")
        )
        
        # POSTAVLJANJE BASELINEA IZ TESTA
        if task_ids and user_answers and len(task_ids) == len(user_answers):
            cat_stats = {}
            for i, tid in enumerate(task_ids):
                t = c.execute("SELECT category_slug, difficulty, correct_index FROM zadaci WHERE id = ?", (tid,)).fetchone()
                if not t: continue
                cat = t["category_slug"]
                diff = t["difficulty"]
                is_corr = (user_answers[i] == t["correct_index"])
                
                if cat not in cat_stats:
                    cat_stats[cat] = {"max_correct": 0, "min_incorrect": 10}
                
                if is_corr:
                    cat_stats[cat]["max_correct"] = max(cat_stats[cat]["max_correct"], diff)
                else:
                    cat_stats[cat]["min_incorrect"] = min(cat_stats[cat]["min_incorrect"], diff)
            
            for cat, stats in cat_stats.items():
                if stats["max_correct"] > 0:
                    base_level = stats["max_correct"]
                else:
                    base_level = max(1, stats["min_incorrect"] - 1)
                # Spremi kao završenu kalibraciju (baseline)
                try:
                    # Prvo obriši stari baseline za ovu kategoriju (ako postoji)
                    c.execute("DELETE FROM calibration_log WHERE user_id = ? AND category_slug = ?", (user_id, cat))
                    # Zatim upiši novi
                    c.execute('''
                        INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated)
                        VALUES (?, ?, ?, ?, 1)
                    ''', (user_id, cat, base_level, base_level))
                except Exception as e:
                    print(f"Greška kod baselinea za {cat}: {e}")
                    # Ne prekidaj spremanje testa zbog baselinea!

    return cur.lastrowid

def get_best_iq_test(user_id):
    with get_conn() as c:
        r = c.execute("SELECT estimated_iq, score, total, created_at FROM iq_tests WHERE user_id = ? ORDER BY estimated_iq DESC LIMIT 1", (user_id,)).fetchone()
    return dict(r) if r else None

def get_test_history(user_id, limit=10):
    with get_conn() as c:
        rows = c.execute("SELECT id, score, total, time_ms, estimated_iq, created_at, task_ids_json, user_answers_json FROM iq_tests WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", (user_id, limit)).fetchall()
    return [dict(r) for r in rows]

# ---------- IQ TEST RUNS (server-side tok testa) ----------

def create_test_run(user_id, mode, total_questions, start_difficulty):
    """Otvori novi test run i odbaci sve prethodne aktivne runove korisnika."""
    with get_conn() as c:
        c.execute("UPDATE test_runs SET status = 'abandoned', finished_at = CURRENT_TIMESTAMP WHERE user_id = ? AND status = 'active'", (user_id,))
        cur = c.execute(
            "INSERT INTO test_runs (user_id, mode, status, total_questions, current_index, current_difficulty, score, time_ms) VALUES (?, ?, 'active', ?, 0, ?, 0, 0)",
            (user_id, mode, total_questions, start_difficulty),
        )
        return cur.lastrowid

def get_latest_active_test_run(user_id, mode=None):
    """Vrati najnoviji aktivni test run korisnika (opcionalno za odredjeni mode), s proteklim sekundama."""
    with get_conn() as c:
        if mode:
            r = c.execute("SELECT * FROM test_runs WHERE user_id = ? AND status = 'active' AND mode = ? ORDER BY id DESC LIMIT 1", (user_id, mode)).fetchone()
        else:
            r = c.execute("SELECT * FROM test_runs WHERE user_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["elapsed_s"] = 0
        try:
            el = c.execute("SELECT (julianday('now') - julianday(?)) * 86400.0 AS s", (d.get("started_at"),)).fetchone()["s"]
            d["elapsed_s"] = max(0, int(el or 0))
        except Exception:
            pass
        return d


def get_test_run(run_id):
    with get_conn() as c:
        r = c.execute("SELECT * FROM test_runs WHERE id = ?", (run_id,)).fetchone()
    return dict(r) if r else None

def get_run_task_by_position(run_id, position):
    with get_conn() as c:
        r = c.execute("SELECT * FROM test_run_tasks WHERE run_id = ? AND position = ?", (run_id, position)).fetchone()
    return dict(r) if r else None

def get_run_tasks(run_id):
    with get_conn() as c:
        rows = c.execute("SELECT * FROM test_run_tasks WHERE run_id = ? ORDER BY position", (run_id,)).fetchall()
    return [dict(r) for r in rows]

def add_run_task(run_id, user_id, task_id, position, difficulty, category_slug):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO test_run_tasks (run_id, user_id, task_id, position, difficulty, category_slug) VALUES (?,?,?,?,?,?)",
            (run_id, user_id, task_id, position, difficulty, category_slug),
        )
        return cur.lastrowid

def apply_run_answer(run_id, run_task_id, user_index, is_correct, time_ms, difficulty, new_index, new_difficulty):
    """Atomarno: zapisi odgovor na zadatak runa i pomakni run naprijed."""
    with get_conn() as c:
        c.execute(
            "UPDATE test_run_tasks SET user_index = ?, is_correct = ?, time_ms = ?, answered_at = CURRENT_TIMESTAMP WHERE id = ?",
            (user_index, 1 if is_correct else 0, time_ms, run_task_id),
        )
        c.execute(
            "UPDATE test_runs SET current_index = ?, current_difficulty = ?, score = score + ?, time_ms = time_ms + ? WHERE id = ? AND status = 'active'",
            (new_index, new_difficulty, difficulty if is_correct else 0, time_ms, run_id),
        )

def finish_test_run(run_id, status='completed'):
    """Promijeni status aktivnog runa; vraca True ako je run stvarno promijenjen."""
    with get_conn() as c:
        cur = c.execute(
            "UPDATE test_runs SET status = ?, finished_at = CURRENT_TIMESTAMP WHERE id = ? AND status = 'active'",
            (status, run_id),
        )
        return cur.rowcount > 0

def get_test_run_elapsed_ms(run_id):
    with get_conn() as c:
        r = c.execute(
            "SELECT CAST((julianday('now') - julianday(started_at)) * 86400000 AS INTEGER) AS ms FROM test_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
    return max(0, (r["ms"] or 0)) if r else 0

def get_active_run_for_task(task_id, user_id):
    """Vrati id aktivnog test runa ako je zadatak dio aktivnog IQ testa ovog korisnika."""
    with get_conn() as c:
        r = c.execute(
            "SELECT r.id AS run_id FROM test_run_tasks rt JOIN test_runs r ON r.id = rt.run_id WHERE rt.task_id = ? AND r.user_id = ? AND r.status = 'active' LIMIT 1",
            (task_id, user_id),
        ).fetchone()
    return r["run_id"] if r else None

def generate_matrix_python(difficulty):
    """Progresija s VEĆOM raznolikošću na Level 10."""
    all_shapes = ['circle', 'square', 'triangle', 'pentagon', 'diamond', 'star']
    rotation_shapes = ['triangle', 'pentagon', 'star']
    
    if difficulty <= 2:
        selected = random.sample(all_shapes, 3)
        row1 = selected[:]
        random.shuffle(row1)
        row2 = row1[1:] + row1[:1]
        row3 = row2[1:] + row2[:1]
        grid = [[f"{s}_light" for s in row] for row in [row1, row2, row3]]
        rule = "Each shape appears exactly once in every row and every column."
        
    elif difficulty <= 4:
        selected = random.sample(all_shapes, 3)
        row1 = selected[:]
        random.shuffle(row1)
        row2 = row1[1:] + row1[:1]
        row3 = row2[1:] + row2[:1]
        grid = []
        for r, row in enumerate([row1, row2, row3]):
            cells = []
            for c, s in enumerate(row):
                fill = 'light' if (r + c) % 2 == 0 else 'dark'
                cells.append(f"{s}_{fill}")
            grid.append(cells)
        rule = "Each shape appears exactly once per row and column. The fill alternates light and dark in a checkerboard pattern."
        
    elif difficulty <= 6:
        s = random.choice(all_shapes)
        grid = [
            [f"{s}_light", f"{s}_dark", f"{s}_light"],
            [f"{s}_dark", f"{s}_light", f"{s}_dark"],
            [f"{s}_light", f"{s}_dark", f"{s}_light"]
        ]
        rule = "The shape stays the same, but the fill alternates light and dark in a checkerboard pattern."
        
    elif difficulty == 7:
        selected = random.sample(all_shapes, 3)
        row1 = selected[:]
        random.shuffle(row1)
        row2 = row1[1:] + row1[:1]
        row3 = row2[1:] + row2[:1]
        grid = []
        for r, row in enumerate([row1, row2, row3]):
            cells = []
            for c, s in enumerate(row):
                fill = 'dark' if c == 1 else 'light'
                cells.append(f"{s}_{fill}")
            grid.append(cells)
        rule = "Shapes Latin Square. ONE full column is dark."
        
    elif difficulty == 8:
        selected = random.sample(all_shapes, 3)
        row1 = selected[:]
        random.shuffle(row1)
        row2 = row1[1:] + row1[:1]
        row3 = row2[1:] + row2[:1]
        grid = []
        for r, row in enumerate([row1, row2, row3]):
            cells = []
            for c, s in enumerate(row):
                fill = 'dark' if (2 * r + c) % 3 == 2 else 'light'
                cells.append(f"{s}_{fill}")
            grid.append(cells)
        rule = "Shapes Latin Square. Diagonal pattern."
        
    else:
        # LEVEL 9-10: Dvije različite vrste zadataka za više raznolikosti!
        variant = random.choice(['rotation_3', 'rotation_progression'])
        
        selected = random.sample(rotation_shapes, 3)
        
        if variant == 'rotation_3':
            # VARIJANTA A: Klasična 3-pravila (shape + rotation + fill)
            row1 = selected[:]
            random.shuffle(row1)
            row2 = row1[1:] + row1[:1]
            row3 = row2[1:] + row2[:1]
            
            rotations = ['r0', 'r90', 'r180', 'r270']
            random.shuffle(rotations)
            fill_pattern = random.choice(['diagonal', 'row', 'column'])
            
            grid = []
            for r, row in enumerate([row1, row2, row3]):
                cells = []
                for c, s in enumerate(row):
                    rot = rotations[(r + 2 * c) % 3]
                    if fill_pattern == 'diagonal':
                        fill = 'dark' if (2 * r + c) % 3 == 1 else 'light'
                    elif fill_pattern == 'row':
                        fill = 'dark' if r == 1 else 'light'
                    else:
                        fill = 'dark' if c == 1 else 'light'
                    cells.append(f"{s}_{rot}_{fill}")
                grid.append(cells)
            rule = "Three patterns combine: each shape appears once per row/column, each rotation angle follows its own pattern, and the fill alternates."
            
        else:
            # VARIJANTA B: Progresija (nije Latin nego sekvencijalno)
            row1 = selected[:]
            row2 = [row1[1], row1[2], row1[0]]  # shift
            row3 = [row1[2], row1[0], row1[1]]  # shift again
            
            rotations = ['r0', 'r90', 'r180', 'r270']
            grid = []
            for r, row in enumerate([row1, row2, row3]):
                cells = []
                for c, s in enumerate(row):
                    # rotacija +90 po svakom koraku desno/dolje; 4 vrijednosti da oblik i rotacija ne budu vezani
                    rot = rotations[(r + c) % 4]
                    fill = 'dark' if (r + c) % 2 == 1 else 'light'
                    cells.append(f"{s}_{rot}_{fill}")
                grid.append(cells)
            rule = ("Each shape appears exactly once per row and column, the fill alternates in a checkerboard pattern, and every step to the right or down "
                    "turns the shape 90 degrees clockwise (after 270 degrees it starts again at 0 degrees).")
    
    correct = grid[2][2]
    grid[2][2] = "?"
    
    # ==========================================
    # DISTRAKTORI - svi vizualno različiti
    # ==========================================
    correct_parts = correct.split('_')
    correct_shape = correct_parts[0]
    
    if difficulty >= 9:
        correct_rot = correct_parts[1]
        correct_fill = correct_parts[2]
        
        wrong_fills = 'light' if correct_fill == 'dark' else 'dark'
        other_rotations = [r for r in ['r0', 'r90', 'r180', 'r270'] if r != correct_rot]
        other_shapes = [s for s in rotation_shapes if s != correct_shape]
        
        options = [
            correct,
            f"{other_shapes[0]}_{correct_rot}_{correct_fill}",  # pogrešan oblik
            f"{correct_shape}_{other_rotations[0]}_{correct_fill}",  # pogrešna rotacija
            f"{correct_shape}_{correct_rot}_{wrong_fills}",  # pogrešna ispuna
        ]
    else:
        other_shapes = [s for s in all_shapes if s != correct_shape]
        random.shuffle(other_shapes)
        actual_fill = correct_parts[-1]
        wrong_fill = 'light' if actual_fill == 'dark' else 'dark'
        
        options = [
            correct,
            f"{other_shapes[0]}_{actual_fill}",
            f"{other_shapes[1]}_{actual_fill}",
            f"{correct_shape}_{wrong_fill}",
        ]
    
    random.shuffle(options)
    
    # Validacija - sve 4 različite
    if len(set(options)) != 4:
        return generate_matrix_python(difficulty)
    
    return {
        "category": "matrices",
        "difficulty": difficulty,
        "stem": "What shape belongs in the missing cell?",
        "options": options,
        "correct_index": options.index(correct),
        "rule": rule,
        "derivation": "",
        "why_wrong": {},
        "grid": grid
    }
def get_calibration(user_id, category):
    """Provjeri postoji li aktivna kalibracija."""
    with get_conn() as c:
        r = c.execute(
            "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = ? AND is_calibrated = 0 ORDER BY id DESC LIMIT 1",
            (user_id, category)
        ).fetchone()
    return dict(r) if r else None

def start_calibration(user_id, category, starting_level):
    """Započni kalibraciju s odabranom razinom."""
    with get_conn() as c:
        # Obriši stare kalibracije za ovu kategoriju
        c.execute("DELETE FROM calibration_log WHERE user_id = ? AND category_slug = ?", (user_id, category))
        # Ubaci novu
        c.execute(
            "INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated) VALUES (?, ?, ?, ?, 0)",
            (user_id, category, starting_level, starting_level)
        )

def update_calibration(user_id, category, current_level, is_correct):
    """Kalibracijska logika po korisnikovoj specifikaciji:
    
    - Ispod start: netočno → -1 (nastavi), točno → STOP na trenutnom
    - Na start: točno → +1 (nastavi gore), netočno → -1 (nastavi dolje)
    - Iznad start: točno → +1 (nastavi), netočno → STOP na current-1
    """
    with get_conn() as c:
        cal = c.execute(
            "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = ? AND is_calibrated = 0 ORDER BY id DESC LIMIT 1",
            (user_id, category)
        ).fetchone()
        
        if not cal:
            return None
        
        starting = cal["starting_level"]
        current = cal["current_level"]
        
        if is_correct:
            if current < starting:
                # Going down, correct → STOP at current
                new_level = current
                calibrated = 1
            elif current >= 10:
                # Top level (10) reached and correct → STOP at 10 (cannot go to 11)
                new_level = 10
                calibrated = 1
            else:
                # Going up or at start, correct → UP, continue
                new_level = current + 1
                calibrated = 0
        else:
            if current < starting:
                # Going down, wrong → DOWN, continue
                new_level = max(1, current - 1)
                calibrated = 0
            elif current == starting:
                # At start, wrong → DOWN, continue
                new_level = max(1, current - 1)
                calibrated = 0
            else:
                # Going up, wrong → STOP at last success (current - 1)
                new_level = max(1, current - 1)
                calibrated = 1
        
        c.execute(
            "UPDATE calibration_log SET current_level = ?, is_calibrated = ? WHERE id = ?",
            (new_level, calibrated, cal["id"])
        )
        
        print(f"[CALIBRATION] start={starting} current={current} correct={is_correct} → new={new_level} calibrated={calibrated}")
        
        return new_level, bool(calibrated)

def get_all_calibrations(user_id):
    """Vraca dict SVIH kategorija -> {level, calibrated, starting_level}.
    Ako kategorija nema kalibraciju, vraća level=None, calibrated=False."""
    with get_conn() as c:
        result = {}
        for cat in ALL_CATEGORIES:
            r = c.execute(
                "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT 1",
                (user_id, cat)
            ).fetchone()
            if r:
                result[cat] = {
                    "level": r["current_level"],
                    "calibrated": bool(r["is_calibrated"]),
                    "starting_level": r["starting_level"],
                }
            else:
                result[cat] = {
                    "level": None,
                    "calibrated": False,
                    "starting_level": None,
                }
    return result

def _max_attempt_id(c, user_id, category):
    r = c.execute(
        "SELECT COALESCE(MAX(id), 0) AS m FROM pokusaji WHERE user_id = ? AND category_slug = ?",
        (user_id, category)
    ).fetchone()
    return int(r["m"] or 0) if r else 0


def set_level_all(user_id, level):
    """Rucno odabrana razina (Choose Practice Level) vrijedi za SVIH 5 kategorija.
    Brise nezavrsene kalibracije i upisuje calibrated baseline za svaku kategoriju."""
    level = max(1, min(10, int(level)))
    with get_conn() as c:
        c.execute("DELETE FROM calibration_log WHERE user_id = ? AND is_calibrated = 0", (user_id,))
        for cat in ALL_CATEGORIES:
            c.execute(
                "INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated, after_attempt_id) VALUES (?, ?, ?, ?, 1, ?)",
                (user_id, cat, level, level, _max_attempt_id(c, user_id, cat))
            )
    return level


def start_calibration_clean(user_id, category, starting_level):
    """Brise SVE nezavrsene kalibracije i zapocinje novu za kategoriju."""
    with get_conn() as c:
        c.execute("DELETE FROM calibration_log WHERE user_id = ? AND is_calibrated = 0", (user_id,))
        c.execute(
            "INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated, after_attempt_id) VALUES (?, ?, ?, ?, 0, ?)",
            (user_id, category, starting_level, starting_level, _max_attempt_id(c, user_id, category))
        )


def check_and_mark_mastery(user_id, category):
    """Level 10 mastery: 3 correct in a row at Level 10.

    Vraca {"category", "level": 10} kad je svjeza serija od 3 tocna u nizu na Levelu 10
    upravo zavrsena (4. odostraga nije Level 10 tocan), ili prvi put kad mastery jos
    nije bio prikazan korisniku (announced=0). Tako se poruka ne ponavlja na svaki
    sljedeci tocan odgovor u istoj seriji, ali se javi ponovno nakon novog niza.
    """
    with get_conn() as c:
        rows = c.execute(
            "SELECT difficulty, is_correct FROM pokusaji WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT 4",
            (user_id, category)
        ).fetchall()

        if len(rows) < 3:
            return None

        last3 = rows[:3]
        # Sva 3 moraju biti Level 10 i točna
        if not all(r["difficulty"] == 10 and r["is_correct"] for r in last3):
            return None

        fresh_streak = len(rows) >= 4 and not (rows[3]["difficulty"] == 10 and rows[3]["is_correct"])
        existing = c.execute(
            "SELECT id, announced FROM level_mastery WHERE user_id = ? AND category_slug = ? AND level = 10",
            (user_id, category)
        ).fetchone()

        if existing and existing["announced"] and not fresh_streak:
            return None  # vec prikazano, serija se nastavlja

        if not existing:
            c.execute(
                "INSERT INTO level_mastery (user_id, category_slug, level, announced) VALUES (?, ?, 10, 0)",
                (user_id, category)
            )
        c.execute(
            "UPDATE level_mastery SET announced = 1 WHERE user_id = ? AND category_slug = ? AND level = 10",
            (user_id, category)
        )
        return {"category": category, "level": 10}


def get_mastered_levels(user_id):
    """Vraca dict kategorija -> listu masteriranih levela."""
    with get_conn() as c:
        rows = c.execute(
            "SELECT category_slug, level FROM level_mastery WHERE user_id = ? ORDER BY level DESC",
            (user_id,)
        ).fetchall()
    result = {}
    for r in rows:
        cat = r["category_slug"]
        if cat not in result:
            result[cat] = []
        result[cat].append(r["level"])
    return result



# ==========================================
# WORKING MEMORY
# ==========================================
def generate_working_memory_python(difficulty):
    """Working Memory - testira pamćenje i manipulaciju.
    Format: "SEQUENCE ||| QUESTION" - frontend razdvaja."""
    
    if difficulty <= 3:
        length = 5 + difficulty  # 6-8 numbers
        sequence = [random.randint(1, 9) for _ in range(length)]
        pos = random.randint(0, length - 1)
        correct = str(sequence[pos])
        
        positions = ['first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth']
        pos_word = positions[pos] if pos < len(positions) else f"#{pos+1}"
        
        seq_display = ", ".join(map(str, sequence))
        question = f"What was the {pos_word} number?"
        rule = f"The {pos_word} number in the sequence was {correct}."
        memory_seconds = 4
        
    elif difficulty <= 7:
        length = 5 + (difficulty - 4)  # 6-8 numbers
        sequence = [random.randint(1, 9) for _ in range(length)]
        reversed_seq = list(reversed(sequence))
        pos = random.randint(0, 2)
        correct = str(reversed_seq[pos])
        
        positions = ['first', 'second', 'third']
        pos_word = positions[pos]
        
        seq_display = ", ".join(map(str, sequence))
        question = f"If you reverse this sequence, what is the {pos_word} number?"
        rule = f"Reversed: {', '.join(map(str, reversed_seq))}. The {pos_word} is {correct}."
        memory_seconds = 5
        
    elif difficulty == 8:
        # L8: 5 numbers, zbroj (prvi + zadnji ili tri srednja)
        length = 5
        sequence = [random.randint(2, 9) for _ in range(length)]
        op = random.choice(['sum_endpoints', 'sum_middle'])
        if op == 'sum_endpoints':
            correct = str(sequence[0] + sequence[-1])
            desc = "the sum of the first and last numbers"
            detail = f"{sequence[0]} + {sequence[-1]} = {correct}"
        else:
            correct = str(sequence[1] + sequence[2] + sequence[3])
            desc = "the sum of the three middle numbers"
            detail = f"{sequence[1]} + {sequence[2]} + {sequence[3]} = {correct}"
        seq_display = ", ".join(map(str, sequence))
        question = f"What is {desc}?"
        rule = f"In the sequence, {detail}."
        memory_seconds = 6

    elif difficulty == 9:
        # L9: 6 numbers, umnozak prvog i zadnjeg ili zbroj prvog, drugog i zadnjeg
        length = 6
        sequence = [random.randint(2, 9) for _ in range(length)]
        op = random.choice(['product_ends', 'sum_first_second_last'])
        if op == 'product_ends':
            correct = str(sequence[0] * sequence[-1])
            desc = "the product of the first and last numbers"
            detail = f"{sequence[0]} \u00d7 {sequence[-1]} = {correct}"
        else:
            correct = str(sequence[0] + sequence[1] + sequence[-1])
            desc = "the sum of the first, second, and last numbers"
            detail = f"{sequence[0]} + {sequence[1]} + {sequence[-1]} = {correct}"
        seq_display = ", ".join(map(str, sequence))
        question = f"What is {desc}?"
        rule = f"In the sequence, {detail}."
        memory_seconds = 6

    else:
        # Level 10: hardest - reverse and manipulate
        length = 6
        sequence = [random.randint(2, 9) for _ in range(length)]
        reversed_seq = list(reversed(sequence))
        
        op = random.choice(['sum_first_last_rev', 'diff_first_last_rev', 'sum_ends_rev'])
        
        if op == 'sum_first_last_rev':
            correct = str(reversed_seq[0] + reversed_seq[-1])
            desc = "the sum of the first and last numbers after reversing"
            detail = f"reversed: {', '.join(map(str, reversed_seq))}, so {reversed_seq[0]} + {reversed_seq[-1]} = {correct}"
        elif op == 'diff_first_last_rev':
            correct = str(abs(reversed_seq[0] - reversed_seq[-1]))
            desc = "the difference between the first and last numbers after reversing"
            detail = f"reversed: {', '.join(map(str, reversed_seq))}, so |{reversed_seq[0]} - {reversed_seq[-1]}| = {correct}"
        else:
            correct = str(reversed_seq[0] + reversed_seq[1] + reversed_seq[-1])
            desc = "the sum of the first, second, and last numbers after reversing"
            detail = f"reversed: {', '.join(map(str, reversed_seq))}, so {reversed_seq[0]} + {reversed_seq[1]} + {reversed_seq[-1]} = {correct}"
        
        seq_display = ", ".join(map(str, sequence))
        question = f"What is {desc}?"
        rule = f"Original: {', '.join(map(str, sequence))}. {detail.capitalize()}."
        memory_seconds = 7
    
    # Plausibilni distraktori: za pitanja o nizu samo jednoznamenkasti brojevi (1-9),
    # za racunska pitanja vrijednosti unutar stvarnog raspona operacije.
    options = _wm_build_options(question, sequence, str(correct), random)
    random.shuffle(options)
    correct = str(correct)
    
    return {
        "category": "working_memory",
        "difficulty": difficulty,
        "stem": f"{seq_display} ||| {question}",
        "options": options,
        "correct_index": options.index(correct),
        "rule": rule,
        "derivation": "",
        "why_wrong": {},
        "grid": [],
        "memory_seconds": memory_seconds
    }

def generate_processing_speed_python(difficulty):
    """Testira brzinu procesiranja - po razini dva srodna tipa racuna (kao u banci)."""
    d = max(1, min(10, int(difficulty)))
    if d == 1:
        if random.random() < 0.5:
            a, b = random.randint(2, 9), random.randint(2, 9)
            expr, correct = f"{a} + {b}", a + b
        else:
            a = random.randint(6, 18)
            b = random.randint(1, min(9, a - 1))
            expr, correct = f"{a} - {b}", a - b
    elif d == 2:
        a, b = random.randint(10, 30), random.randint(3, 9)
        if random.random() < 0.5:
            c = random.randint(3, 9)
            expr, correct = f"{a} + {b} + {c}", a + b + c
        else:
            c = random.randint(2, 8)
            expr, correct = f"{a} + {b} - {c}", a + b - c
    elif d == 3:
        a, b, c = random.randint(35, 60), random.randint(3, 9), random.randint(2, 8)
        if random.random() < 0.5:
            expr, correct = f"{a} - {b} - {c}", a - b - c
        else:
            expr, correct = f"{a} - {b} + {c}", a - b + c
    elif d == 4:
        a, b = random.randint(6, 12), random.randint(2, 7)
        if random.random() < 0.5:
            expr, correct = f"{a} \u00d7 2 - {b}", a * 2 - b
        else:
            expr, correct = f"{a} \u00d7 2 + {b}", a * 2 + b
    elif d == 5:
        a, b = random.randint(4, 9), random.randint(2, 9)
        if random.random() < 0.5:
            expr, correct = f"{a} \u00d7 3 + {b}", a * 3 + b
        else:
            expr, correct = f"{a} \u00d7 3 - {b}", a * 3 - b
    elif d == 6:
        div = random.randint(4, 9)
        if random.random() < 0.5:
            q = random.randint(6, 12)
            expr, correct = f"{div * q} \u00f7 {div}", q
        else:
            q, c = random.randint(4, 9), random.randint(2, 9)
            expr, correct = f"{div * q} \u00f7 {div} + {c}", q + c
    elif d == 7:
        b, c = random.randint(3, 9), random.randint(3, 9)
        if random.random() < 0.5:
            a = random.randint(10, 50)
            expr, correct = f"{a} + {b} \u00d7 {c}", a + b * c
        else:
            ans = random.randint(5, 40)
            a = b * c + ans
            expr, correct = f"{a} - {b} \u00d7 {c}", ans
    elif d == 8:
        a, b = random.randint(13, 29), random.randint(4, 9)
        if random.random() < 0.5:
            c = random.randint(12, min(60, a * b - 10))
            expr, correct = f"{a} \u00d7 {b} - {c}", a * b - c
        else:
            c = random.randint(12, 60)
            expr, correct = f"{a} \u00d7 {b} + {c}", a * b + c
    elif d == 9:
        a, b, c = random.randint(12, 35), random.randint(3, 9), random.randint(4, 9)
        if random.random() < 0.5:
            expr, correct = f"({a} + {b}) \u00d7 {c}", (a + b) * c
        else:
            a, b, c = random.randint(4, 9), random.randint(3, 9), random.randint(3, 9)
            expr, correct = f"{a} \u00d7 ({b} + {c})", a * (b + c)
    else:
        a, c = random.randint(11, 19), random.randint(11, 19)
        b, dd = random.randint(3, 8), random.randint(3, 8)
        if random.random() < 0.5:
            while a * b - c * dd <= 0:
                a, c = random.randint(11, 19), random.randint(11, 19)
                b, dd = random.randint(3, 8), random.randint(3, 8)
            expr, correct = f"{a} \u00d7 {b} - {c} \u00d7 {dd}", a * b - c * dd
        else:
            expr, correct = f"{a} \u00d7 {b} + {c} \u00d7 {dd}", a * b + c * dd

    stem = f"Quick math: {expr} = ?"
    rule = f"{expr} = {correct}."
    correct_str = str(correct)

    # Distraktori - blizu tocnom, nikad negativni
    options = [correct_str]
    deltas = [-20, -15, -10, -5, -2, -1, 1, 2, 5, 10, 15, 20]
    random.shuffle(deltas)
    for delta in deltas:
        if len(options) >= 4:
            break
        opt = str(correct + delta)
        if correct + delta > 0 and opt not in options:
            options.append(opt)
    random.shuffle(options)

    return {
        "category": "processing_speed",
        "difficulty": difficulty,
        "stem": stem,
        "options": options,
        "correct_index": options.index(correct_str),
        "rule": rule,
        "derivation": "",
        "why_wrong": {},
        "grid": []
    }


def delete_user(user_id):
    """Trajno obrisi korisnika i sve njegove podatke (brisanje racuna)."""
    tables = ["pokusaji", "iq_tests", "user_seen_tasks", "calibration_log", "level_mastery", "test_run_tasks", "zadaci", "daily_usage", "pro_interest", "entitlements"]
    with get_conn() as c:
        for t in tables:
            c.execute(f"DELETE FROM {t} WHERE user_id = ?", (user_id,))
        c.execute("DELETE FROM test_runs WHERE user_id = ?", (user_id,))
        c.execute("DELETE FROM users WHERE id = ?", (user_id,))


def reset_landing_stats():
    """Obrisi agregirane posjete landinga (landing_views) da promet krene od nule. Vraca broj obrisanih redova."""
    with get_conn() as c:
        cur = c.execute("DELETE FROM landing_views")
        return cur.rowcount or 0


def purge_users_except(keep_emails):
    """Obrisi sve korisnike osim onih s e-mailom u keep_emails (lowercase) i sve njihove podatke.
    Banka pitanja, landing_views i app_meta ostaju. Vraca broj obrisanih korisnika."""
    keep = {e.strip().lower() for e in (keep_emails or []) if e and e.strip()}
    with get_conn() as c:
        rows = c.execute("SELECT id, lower(email) AS email FROM users").fetchall()
        victims = [r["id"] for r in rows if r["email"] not in keep]
        if not victims:
            return 0
        user_tables = ["pokusaji", "iq_tests", "user_seen_tasks", "calibration_log", "level_mastery", "test_run_tasks",
                       "zadaci", "daily_usage", "pro_interest", "entitlements", "user_activity", "daily_answers"]
        for uid in victims:
            for t in user_tables:
                c.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
            c.execute("DELETE FROM test_runs WHERE user_id = ?", (uid,))
            c.execute("DELETE FROM users WHERE id = ?", (uid,))
    return len(victims)


def purge_guest_data():
    """Obrisi sve gostujuce korisnike (@guest.pallas.app) i njihove podatke (test runovi, odgovori...).
    Pravi korisnici, banka pitanja, landing_views i app_meta ostaju. Vraca broj obrisanih gostujucih racuna."""
    with get_conn() as c:
        rows = c.execute("SELECT id FROM users WHERE lower(email) LIKE ?", ("%@" + GUEST_EMAIL_DOMAIN,)).fetchall()
        victims = [r["id"] for r in rows]
        if not victims:
            return 0
        user_tables = ["pokusaji", "iq_tests", "user_seen_tasks", "calibration_log", "level_mastery", "test_run_tasks",
                       "zadaci", "daily_usage", "pro_interest", "entitlements", "user_activity", "daily_answers"]
        for uid in victims:
            for t in user_tables:
                try:
                    c.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
                except sqlite3.OperationalError:
                    pass
            c.execute("DELETE FROM test_runs WHERE user_id = ?", (uid,))
            c.execute("DELETE FROM users WHERE id = ?", (uid,))
    return len(victims)


def get_iq_test(test_id, user_id):
    with get_conn() as c:
        r = c.execute("SELECT * FROM iq_tests WHERE id = ? AND user_id = ?", (test_id, user_id)).fetchone()
    return dict(r) if r else None


def set_test_share_token(test_id, user_id, token):
    """Postavi token za javni link rezultata ako vec ne postoji; vrati konacni token."""
    with get_conn() as c:
        c.execute("UPDATE iq_tests SET share_token = ? WHERE id = ? AND user_id = ? AND share_token IS NULL", (token, test_id, user_id))
        r = c.execute("SELECT share_token FROM iq_tests WHERE id = ? AND user_id = ?", (test_id, user_id)).fetchone()
    return r["share_token"] if r else None


def get_iq_stats(estimated_iq, exclude_test_id=None, min_others=5):
    """Percentil i rang za estimated IQ u odnosu na sve spremljene IQ testove (samo quick/full, total 105/210).
    Vraca {"percentile": int|None, "rank": int|None, "total": int}; percentile/rang su None dok je manje od min_others drugih rezultata.
    Percentil = udio drugih rezultata strogo losijih + pola izjednacenih (0..99). Rang = 1 + broj strogo boljih rezultata."""
    if estimated_iq is None:
        return {"percentile": None, "rank": None, "total": 0}
    with get_conn() as c:
        rows = c.execute(
            "SELECT estimated_iq FROM iq_tests WHERE estimated_iq IS NOT NULL AND total IN (105, 210) AND id != ?",
            (exclude_test_id if exclude_test_id is not None else -1,),
        ).fetchall()
    vals = [r["estimated_iq"] for r in rows]
    others = len(vals)
    total = others + (1 if exclude_test_id is not None else 0)
    if others < min_others:
        return {"percentile": None, "rank": None, "total": total}
    lower = sum(1 for v in vals if v < estimated_iq)
    equal = sum(1 for v in vals if v == estimated_iq)
    pct = int(round(100.0 * (lower + 0.5 * equal) / others))
    pct = max(0, min(99, pct))
    rank = 1 + sum(1 for v in vals if v > estimated_iq)
    return {"percentile": pct, "rank": rank, "total": total}


def get_shared_test(token):
    if not token:
        return None
    with get_conn() as c:
        r = c.execute(
            "SELECT id, score, total, time_ms, estimated_iq, task_ids_json, user_answers_json, created_at FROM iq_tests WHERE share_token = ?",
            (token,),
        ).fetchone()
    return dict(r) if r else None


def get_shared_test_breakdown(test):
    """Tocnost po kategorijama za javnu stranicu rezultata (bez otkrivanja pitanja)."""
    ids = json.loads(test.get("task_ids_json") or "[]")
    answers = json.loads(test.get("user_answers_json") or "[]")
    stats = {}
    with get_conn() as c:
        for i, tid in enumerate(ids):
            t = c.execute("SELECT category_slug, correct_index FROM zadaci WHERE id = ?", (tid,)).fetchone()
            if not t:
                continue
            s = stats.setdefault(t["category_slug"], {"category_slug": t["category_slug"], "total": 0, "correct": 0})
            s["total"] += 1
            if i < len(answers) and answers[i] == t["correct_index"]:
                s["correct"] += 1
    order = ["sequences", "analogies", "matrices", "working_memory", "processing_speed"]
    return [stats[k] for k in order if k in stats]


def log_landing_view(source):
    """Agregirano, bez kolacica: zabiljezi posjet javnoj stranici i izvor (utm_source / referrer host)."""
    with get_conn() as c:
        c.execute("INSERT INTO landing_views (source) VALUES (?)", ((source or "direct")[:60],))


# ---------- PLAN / MONETIZACIJA ----------

def get_user_plan(user_id):
    """Vrati plan korisnika; 'pro' vrijedi samo dok je pro_expires_at u buducnosti (ili NULL = lifetime)."""
    with get_conn() as c:
        r = c.execute(
            "SELECT plan, pro_expires_at, CASE WHEN plan = 'pro' AND (pro_expires_at IS NULL OR datetime(pro_expires_at) > datetime('now')) THEN 1 ELSE 0 END AS active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not r:
        return {"plan": "free", "is_pro": False, "pro_expires_at": None}
    is_pro = bool(r["active"])
    return {"plan": "pro" if is_pro else "free", "is_pro": is_pro, "pro_expires_at": r["pro_expires_at"] if is_pro else None}


def set_user_plan(user_id, plan="pro", days=30):
    """Postavi plan: days=None -> bez isteka (lifetime), days<=0 -> odmah istekni; plan='free' -> free."""
    with get_conn() as c:
        if plan != "pro":
            c.execute("UPDATE users SET plan = 'free', pro_expires_at = NULL WHERE id = ?", (user_id,))
            return
        if days is None:
            exp = None
        else:
            from datetime import datetime, timedelta, timezone
            exp = (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        c.execute("UPDATE users SET plan = 'pro', pro_expires_at = ? WHERE id = ?", (exp, user_id))


def count_today(table, user_id):
    """Broj redaka u tablici s created_at danas (UTC)."""
    if table not in ("pokusaji", "iq_tests"):
        raise ValueError("unsupported table")
    with get_conn() as c:
        r = c.execute(f"SELECT COUNT(*) AS n FROM {table} WHERE user_id = ? AND date(created_at) = date('now')", (user_id,)).fetchone()
    return r["n"] if r else 0


def get_usage_today(user_id, metric):
    with get_conn() as c:
        r = c.execute("SELECT count FROM daily_usage WHERE user_id = ? AND day = date('now') AND metric = ?", (user_id, metric)).fetchone()
    return r["count"] if r else 0


def inc_usage(user_id, metric, n=1):
    with get_conn() as c:
        c.execute(
            "INSERT INTO daily_usage (user_id, day, metric, count) VALUES (?, date('now'), ?, ?) "
            "ON CONFLICT(user_id, day, metric) DO UPDATE SET count = count + ?",
            (user_id, metric, n, n),
        )


def add_pro_interest(user_id):
    with get_conn() as c:
        c.execute("INSERT OR IGNORE INTO pro_interest (user_id) VALUES (?)", (user_id,))


def is_pro_interested(user_id):
    with get_conn() as c:
        r = c.execute("SELECT 1 FROM pro_interest WHERE user_id = ?", (user_id,)).fetchone()
    return bool(r)


def get_pro_interest_count():
    with get_conn() as c:
        r = c.execute("SELECT COUNT(*) AS n FROM pro_interest").fetchone()
    return r["n"] if r else 0


def get_plan_counts():
    with get_conn() as c:
        rows = c.execute(
            "SELECT CASE WHEN plan = 'pro' AND (pro_expires_at IS NULL OR datetime(pro_expires_at) > datetime('now')) THEN 'pro' ELSE 'free' END AS p, COUNT(*) AS n FROM users GROUP BY p"
        ).fetchall()
    return {r["p"]: r["n"] for r in rows}


def mark_activity(user_id):
    """Zabiljezi da je korisnik danas (UTC) bio aktivan (za streak)."""
    with get_conn() as c:
        c.execute("INSERT OR IGNORE INTO user_activity (user_id, day) VALUES (?, date('now'))", (user_id,))


def get_streak(user_id):
    """Vrati {"current": niz uzastopnih dana do danas/jucer, "active_today": bool, "best": najdulji niz, "total_days": n}."""
    from datetime import date, timedelta
    with get_conn() as c:
        today = c.execute("SELECT date('now')").fetchone()[0]
        rows = [r[0] for r in c.execute("SELECT day FROM user_activity WHERE user_id = ? ORDER BY day DESC", (user_id,)).fetchall()]
    days = set(rows)
    active_today = today in days
    cur = date.fromisoformat(today)
    if not active_today:
        cur -= timedelta(days=1)
    current = 0
    while cur.isoformat() in days:
        current += 1
        cur -= timedelta(days=1)
    best = 0
    run = 0
    prev = None
    for d in sorted(days):
        try:
            dd = date.fromisoformat(d)
        except ValueError:
            continue
        run = run + 1 if (prev is not None and (dd - prev).days == 1) else 1
        if run > best:
            best = run
        prev = dd
    return {"current": current, "active_today": active_today, "best": best, "total_days": len(days)}


def get_daily_question_row(day):
    """Deterministicno dnevno pitanje (isto za sve korisnike taj dan): banka, L5-6, sequences/analogies/matrices."""
    import hashlib
    with get_conn() as c:
        rows = c.execute(
            "SELECT id, category_slug, difficulty, stem, options_json, correct_index, rule, grid_json FROM question_bank "
            "WHERE category_slug IN ('sequences', 'analogies', 'matrices') AND difficulty IN (5, 6) "
            "AND COALESCE(grid_json, '') NOT LIKE '[\"%' ORDER BY id"  # bez ravnih traka (serije / odd-one-out) u dnevnom pitanju
        ).fetchall()
    if not rows:
        return None
    h = int(hashlib.sha256(str(day).encode("utf-8")).hexdigest()[:12], 16)
    return dict(rows[h % len(rows)])


def get_daily_answer(user_id, day):
    with get_conn() as c:
        r = c.execute("SELECT question_id, user_index, is_correct FROM daily_answers WHERE user_id = ? AND day = ?", (user_id, day)).fetchone()
    return dict(r) if r else None


def save_daily_answer(user_id, day, question_id, user_index, is_correct):
    with get_conn() as c:
        c.execute(
            "INSERT INTO daily_answers (user_id, day, question_id, user_index, is_correct) VALUES (?,?,?,?,?) "
            "ON CONFLICT(user_id, day) DO UPDATE SET question_id = excluded.question_id, user_index = excluded.user_index, is_correct = excluded.is_correct",
            (user_id, day, question_id, user_index, 1 if is_correct else 0),
        )

