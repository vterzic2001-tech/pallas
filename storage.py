import json
import os
import sqlite3
import random

DB_PATH = os.getenv("DB_PATH", "output/pallas.db")

def get_conn():
    d = os.path.dirname(DB_PATH)
    if d: os.makedirs(d, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_conn() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS categories (id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE NOT NULL, name TEXT NOT NULL, description TEXT);
            CREATE TABLE IF NOT EXISTS zadaci (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, category_slug TEXT NOT NULL, difficulty INTEGER NOT NULL, stem TEXT NOT NULL, options_json TEXT NOT NULL, correct_index INTEGER NOT NULL, rule TEXT NOT NULL, derivation TEXT, why_wrong_json TEXT, grid_json TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS pokusaji (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, zadatak_id INTEGER, category_slug TEXT NOT NULL, difficulty INTEGER NOT NULL, user_index INTEGER NOT NULL, correct_index INTEGER NOT NULL, is_correct INTEGER NOT NULL, time_ms INTEGER, explanation TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS iq_tests (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL, time_ms INTEGER, estimated_iq INTEGER, task_ids_json TEXT, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS question_bank (id INTEGER PRIMARY KEY AUTOINCREMENT, category_slug TEXT NOT NULL, difficulty INTEGER NOT NULL, stem TEXT NOT NULL, options_json TEXT NOT NULL, correct_index INTEGER NOT NULL, rule TEXT NOT NULL, derivation TEXT, why_wrong_json TEXT, grid_json TEXT, times_served INTEGER DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
            CREATE INDEX IF NOT EXISTS idx_pokusaji_user ON pokusaji(user_id);
            CREATE TABLE IF NOT EXISTS calibration_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category_slug TEXT NOT NULL,
                starting_level INTEGER NOT NULL,
                current_level INTEGER NOT NULL,
                is_calibrated INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

def seed_db():
    cats = [("sequences", "Number Sequences", "Find the rule governing a numeric sequence."), ("analogies", "Verbal Analogies", "Identify the semantic relation between word pairs."), ("matrices", "Matrix Reasoning", "Detect the pattern in a 3x3 grid.")]
    with get_conn() as c:
        for slug, name, desc in cats:
            c.execute("INSERT OR IGNORE INTO categories (slug, name, description) VALUES (?,?,?)", (slug, name, desc))

def create_user(email, password_hash):
    try:
        with get_conn() as c:
            cur = c.execute("INSERT INTO users (email, password_hash) VALUES (?,?)", (email, password_hash))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        return None

def get_user_by_email(email):
    with get_conn() as c:
        r = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return dict(r) if r else None

def get_user_by_id(uid):
    with get_conn() as c:
        r = c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return dict(r) if r else None

def save_task(user_id, task):
    with get_conn() as c:
        cur = c.execute("INSERT INTO zadaci (user_id, category_slug, difficulty, stem, options_json, correct_index, rule, derivation, why_wrong_json, grid_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (user_id, task["category"], task["difficulty"], task["stem"], json.dumps(task["options"]), task["correct_index"], task["rule"], task.get("derivation", ""), json.dumps(task.get("why_wrong", {})), json.dumps(task.get("grid", []))))
        return cur.lastrowid

def get_task_by_id(task_id):
    with get_conn() as c:
        r = c.execute("SELECT * FROM zadaci WHERE id = ?", (task_id,)).fetchone()
    if not r: return None
    return {"id": r["id"], "category": r["category_slug"], "difficulty": r["difficulty"], "stem": r["stem"], "options": json.loads(r["options_json"]), "correct_index": r["correct_index"], "rule": r["rule"], "derivation": r["derivation"] or "", "why_wrong": json.loads(r["why_wrong_json"] or "{}"), "grid": json.loads(r["grid_json"] or "[]")}

def get_last_stem(user_id, category):
    with get_conn() as c:
        r = c.execute("SELECT stem FROM zadaci WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT 1", (user_id, category)).fetchone()
    return r["stem"] if r else None

def get_bank_task(category, difficulty):
    with get_conn() as c:
        rows = c.execute("SELECT * FROM question_bank WHERE category_slug = ? AND difficulty = ? ORDER BY times_served ASC, RANDOM() LIMIT 5", (category, difficulty)).fetchall()
        for r in rows:
            options = json.loads(r["options_json"])
            if category == 'matrices' and len(set(options)) < 4:
                c.execute("DELETE FROM question_bank WHERE id = ?", (r["id"],))
                continue
            c.execute("UPDATE question_bank SET times_served = times_served + 1 WHERE id = ?", (r["id"],))
            return {"category": r["category_slug"], "difficulty": r["difficulty"], "stem": r["stem"], "options": options, "correct_index": r["correct_index"], "rule": r["rule"], "derivation": r["derivation"], "why_wrong": json.loads(r["why_wrong_json"] or "{}"), "grid": json.loads(r["grid_json"] or "[]")}
    return None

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
    """FER adaptivni sustav s pamćenjem maksimuma:
    - 3/3 točno → napreduj (+1)
    - 2/3 točno → OSTANI, ali vrati se na max-2 ako si ispod
    - 1/3 točno → OSTANI, ali vrati se na max-2 ako si ispod
    - 0/3 točno → padni (-1), ali ne ispod max-2
    """
    with get_conn() as c:
        rows = c.execute(
            "SELECT difficulty, is_correct FROM pokusaji WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT 3",
            (user_id, category)
        ).fetchall()
        
        max_row = c.execute(
            "SELECT MAX(difficulty) as max_lvl FROM pokusaji WHERE user_id = ? AND category_slug = ?",
            (user_id, category)
        ).fetchone()
    
    if not rows:
        return 1
    
    max_level = max_row["max_lvl"] if max_row and max_row["max_lvl"] else 1
    current_diff = rows[0]["difficulty"]
    
    # KLJUČNO: ako si ikada bio na visokom levelu, vrati se tamo
    # Čak i ako si trenutno na Levelu 1, sustav te vraća na max-2 (npr. Level 3)
    restore_level = max(1, max_level - 2)
    
    if len(rows) < 3:
        if rows[0]["is_correct"]:
            return min(10, max(current_diff + 1, restore_level))
        else:
            return restore_level
    
    correct_count = sum(1 for r in rows if r["is_correct"])
    
    if correct_count == 3:
        # 3/3 točno → napreduj (ali ne ispod max-2)
        return min(10, max(current_diff + 1, restore_level))
    elif correct_count in (1, 2):
        # 1/3 ili 2/3 točno → ostani, ALI vrati se na max-2 ako si ispod
        return min(10, max(current_diff, restore_level))
    else:
        # 0/3 točno → padni jedan, ali ne ispod max-2
        return max(restore_level, max(1, current_diff - 1))

def get_total_attempts(user_id):
    with get_conn() as c:
        r = c.execute("SELECT COUNT(*) as count FROM pokusaji WHERE user_id = ?", (user_id,)).fetchone()
    return r["count"] if r else 0

def save_iq_test(user_id, score, total, time_ms, estimated_iq, task_ids=None, user_answers=None):
    with get_conn() as c:
        c.execute(
            "INSERT INTO iq_tests (user_id, score, total, time_ms, estimated_iq, task_ids_json, user_answers_json) VALUES (?,?,?,?,?,?,?)",
            (user_id, score, total, time_ms, estimated_iq, json.dumps(task_ids) if task_ids else "[]", json.dumps(user_answers) if user_answers else "[]")
        )

def get_best_iq_test(user_id):
    with get_conn() as c:
        r = c.execute("SELECT estimated_iq, score, total, created_at FROM iq_tests WHERE user_id = ? ORDER BY estimated_iq DESC LIMIT 1", (user_id,)).fetchone()
    return dict(r) if r else None

def get_test_history(user_id, limit=10):
    with get_conn() as c:
        rows = c.execute("SELECT id, score, total, time_ms, estimated_iq, created_at, task_ids_json, user_answers_json FROM iq_tests WHERE user_id = ? ORDER BY created_at DESC LIMIT ?", (user_id, limit)).fetchall()
    return [dict(r) for r in rows]

def generate_matrix_python(difficulty):
    all_shapes = ['circle', 'square', 'triangle', 'pentagon', 'hexagon', 'star']
    
    if difficulty <= 4:
        logic = random.choice(['latin', 'progression', 'fill_pattern'])
    else:
        logic = random.choice(['latin', 'progression', 'fill_pattern', 'dual_rule', 'size_prog'])
    
    if logic == 'latin':
        pool = random.sample(all_shapes, 3)
        row1 = pool[:]
        random.shuffle(row1)
        row2 = row1[1:] + row1[:1]
        row3 = row2[1:] + row2[:1]
        grid = []
        for r, row in enumerate([row1, row2, row3]):
            row_cells = []
            for c, s in enumerate(row):
                fill = 'light' if (r + c) % 2 == 0 else 'dark'
                row_cells.append(f"{s}_{fill}")
            grid.append(row_cells)
        correct = grid[2][2]
        rule_text = "Each shape appears exactly once in every row and column. Fills alternate in a checkerboard."
        
    elif logic == 'progression':
        s1, s2, s3 = random.sample(all_shapes, 3)
        grid = [
            [f"{s1}_light", f"{s2}_light", f"{s3}_light"],
            [f"{s2}_light", f"{s3}_light", f"{s1}_light"],
            [f"{s3}_light", f"{s1}_light", f"{s2}_light"]
        ]
        correct = grid[2][2]
        rule_text = "Shapes follow a diagonal progression (each diagonal has the same shape)."
        
    elif logic == 'fill_pattern':
        s = random.choice(all_shapes)
        grid = [
            [f"{s}_light", f"{s}_dark", f"{s}_light"],
            [f"{s}_dark", f"{s}_light", f"{s}_dark"],
            [f"{s}_light", f"{s}_dark", f"{s}_light"]
        ]
        correct = f"{s}_light"
        rule_text = "The fill alternates in a checkerboard pattern."
        
    elif logic == 'dual_rule':
        pool = random.sample(all_shapes, 3)
        row1 = pool[:]
        random.shuffle(row1)
        row2 = row1[1:] + row1[:1]
        row3 = row2[1:] + row2[:1]
        grid = []
        for r, row in enumerate([row1, row2, row3]):
            row_cells = []
            for c, s in enumerate(row):
                fill = 'light' if (r * 3 + c) % 2 == 0 else 'dark'
                row_cells.append(f"{s}_{fill}")
            grid.append(row_cells)
        correct = grid[2][2]
        rule_text = "Shapes follow a Latin Square pattern. Fills alternate independently."
        
    else:
        s = random.choice(all_shapes)
        grid = [
            [f"{s}_small", f"{s}_small", f"{s}_medium"],
            [f"{s}_small", f"{s}_medium", f"{s}_large"],
            [f"{s}_medium", f"{s}_large", f"{s}_large"]
        ]
        correct = f"{s}_large"
        rule_text = "The shapes grow progressively larger (small to large)."
    
    grid[2][2] = "?"
    
    options = [correct]
    attempts = 0
    while len(options) < 4 and attempts < 100:
        attempts += 1
        s = random.choice(all_shapes)
        if logic == 'size_prog':
            opt = f"{s}_{random.choice(['small','medium','large'])}"
        else:
            opt = f"{s}_{random.choice(['light','dark'])}"
        if opt not in options:
            options.append(opt)
    
    while len(options) < 4:
        options.append("circle_light")
    
    random.shuffle(options)
    
    return {
        "category": "matrices", "difficulty": difficulty, "stem": "What shape belongs in the missing cell?",
        "options": options, "correct_index": options.index(correct), "rule": rule_text,
        "derivation": "", "why_wrong": {}, "grid": grid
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
            else:
                # Going up or at start, correct → UP, continue
                new_level = min(10, current + 1)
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
        for cat in ["sequences", "analogies", "matrices"]:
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

def start_calibration_clean(user_id, category, starting_level):
    """Brise SVE nezavrsene kalibracije i zapocinje novu za kategoriju."""
    with get_conn() as c:
        c.execute("DELETE FROM calibration_log WHERE user_id = ? AND is_calibrated = 0", (user_id,))
        c.execute(
            "INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated) VALUES (?, ?, ?, ?, 0)",
            (user_id, category, starting_level, starting_level)
        )
