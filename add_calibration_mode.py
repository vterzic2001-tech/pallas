from pathlib import Path
import re

print("=" * 70)
print("🔧 DODAVANJE KALIBRACIJSKOG MODA")
print("=" * 70)

# ==========================================
# 1. STORAGE.PY - Kalibracijska logika
# ==========================================
storage_path = Path("storage.py")
storage_src = storage_path.read_text(encoding="utf-8")

# Provjeri postoji li već calibration_log
if "calibration_log" not in storage_src:
    # Dodaj tablicu
    old_init = "CREATE INDEX IF NOT EXISTS idx_pokusaji_user ON pokusaji(user_id);"
    new_init = """CREATE INDEX IF NOT EXISTS idx_pokusaji_user ON pokusaji(user_id);
            CREATE TABLE IF NOT EXISTS calibration_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                category_slug TEXT NOT NULL,
                starting_level INTEGER NOT NULL,
                current_level INTEGER NOT NULL,
                is_calibrated INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );"""
    if old_init in storage_src:
        storage_src = storage_src.replace(old_init, new_init)
        print("✅ storage.py: calibration_log tablica dodana")

# Dodaj funkcije za kalibraciju
new_funcs = '''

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
    """Ažuriraj kalibraciju nakon odgovora."""
    with get_conn() as c:
        cal = c.execute(
            "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = ? AND is_calibrated = 0 ORDER BY id DESC LIMIT 1",
            (user_id, category)
        ).fetchone()
        
        if not cal:
            return None
        
        starting = cal["starting_level"]
        current = cal["current_level"]
        
        # Kalibracijska logika
        if is_correct:
            if current < starting:
                # Ispod početne, pogodio si → ostaješ (kalibracija završava)
                new_level = current
                calibrated = 1
            elif current == starting:
                # Na početnoj, pogodio si → +1 (kalibracija završava)
                new_level = min(10, current + 1)
                calibrated = 1
            else:
                # Iznad početne, pogodio si → +1 (kalibracija već završila)
                new_level = min(10, current + 1)
                calibrated = 1
        else:
            if current < starting:
                # Ispod početne, pogriješio si → -1 (kalibracija traje)
                new_level = max(1, current - 1)
                calibrated = 0
            elif current == starting:
                # Na početnoj, pogriješio si → -1 (kalibracija traje)
                new_level = max(1, current - 1)
                calibrated = 0
            else:
                # Iznad početne, pogriješio si → ostaješ (kalibracija završila)
                new_level = current
                calibrated = 1
        
        c.execute(
            "UPDATE calibration_log SET current_level = ?, is_calibrated = ? WHERE id = ?",
            (new_level, calibrated, cal["id"])
        )
        
        return new_level, bool(calibrated)

'''
if "def get_calibration" not in storage_src:
    storage_src += new_funcs
    print("✅ storage.py: Kalibracijske funkcije dodane")

storage_path.write_text(storage_src, encoding="utf-8")

# ==========================================
# 2. API.PY - Koristi kalibraciju
# ==========================================
api_path = Path("api.py")
api_src = api_path.read_text(encoding="utf-8")

# Promijeni api_task_new da koristi kalibraciju
old_diff_logic = '''    req_diff = request.args.get("difficulty")
    if req_diff:
        try:
            difficulty = int(req_diff)
        except ValueError:
            difficulty = 3
    else:
        difficulty = storage.get_adaptive_difficulty(user_id, category)'''

new_diff_logic = '''    req_diff = request.args.get("difficulty")
    
    # Provjeri postoji li aktivna kalibracija
    cal = storage.get_calibration(user_id, category)
    
    if req_diff:
        try:
            difficulty = int(req_diff)
        except ValueError:
            difficulty = 3
        # Ako je korisnik ručno odabrao razinu, pokreni kalibraciju
        if req_diff and not cal:
            storage.start_calibration(user_id, category, difficulty)
    elif cal:
        # Kalibracija aktivna - koristi trenutnu razinu
        difficulty = cal["current_level"]
    else:
        difficulty = storage.get_adaptive_difficulty(user_id, category)'''

if old_diff_logic in api_src:
    api_src = api_src.replace(old_diff_logic, new_diff_logic)
    print("✅ api.py: api_task_new koristi kalibraciju")

# Ažuriraj api_task_answer da pozove update_calibration
old_answer_logic = '''    storage.save_attempt(session["user_id"], task_id, task["category"], task["difficulty"], user_index, task["correct_index"], is_correct, time_ms, explanation)
    
    why_wrong = ""
    if not is_correct: why_wrong = task.get("why_wrong", {}).get(str(user_index), "")'''

new_answer_logic = '''    storage.save_attempt(session["user_id"], task_id, task["category"], task["difficulty"], user_index, task["correct_index"], is_correct, time_ms, explanation)
    
    # Ažuriraj kalibraciju ako je aktivna
    cal_result = storage.update_calibration(session["user_id"], task["category"], task["difficulty"], is_correct)
    
    why_wrong = ""
    if not is_correct: why_wrong = task.get("why_wrong", {}).get(str(user_index), "")'''

if old_answer_logic in api_src:
    api_src = api_src.replace(old_answer_logic, new_answer_logic)
    print("✅ api.py: api_task_answer ažurira kalibraciju")

# Dodaj calibration info u odgovor
old_return = '''    return jsonify({"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong})'''
new_return = '''    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    if cal_result:
        response["calibration"] = {"next_level": cal_result[0], "calibrated": cal_result[1]}
    return jsonify(response)'''

if old_return in api_src:
    api_src = api_src.replace(old_return, new_return)
    print("✅ api.py: kalibracija se vraća u odgovoru")

api_path.write_text(api_src, encoding="utf-8")

# ==========================================
# 3. INDEX.HTML - Prikaz kalibracije
# ==========================================
html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

# Dodaj prikaz kalibracije nakon rezultata
if "calibration-info" not in html:
    marker = '>Next Task</button>'
    idx = html.find(marker)
    if idx != -1:
        btn_start = html.rfind('<button', 0, idx)
        calibration_info = '''<div x-show="result && result.calibration && !result.calibration.calibrated" class="bg-indigo-50 border border-indigo-200 rounded-2xl p-3 mb-2 text-xs text-indigo-800 text-center">
                            <b>🎯 Calibration Mode</b><br>
                            Next question: <b>Level <span x-text="result?.calibration?.next_level"></span></b>
                        </div>
                        <div x-show="result && result.calibration && result.calibration.calibrated" class="bg-green-50 border border-green-200 rounded-2xl p-3 mb-2 text-xs text-green-800 text-center">
                            <b>✅ Calibrated!</b><br>
                            Your level is set to <b><span x-text="result?.calibration?.next_level"></span></b>. You can now progress normally.
                        </div>
                        '''
        html = html[:btn_start] + calibration_info + html[btn_start:]
        print("✅ index.html: Prikaz kalibracije dodan")

html_path.write_text(html, encoding="utf-8")

print("\n" + "=" * 70)
print("🎯 KALIBRACIJSKI MOD")
print("=" * 70)
print("\nKAKO RADI:")
print("\n1. Korisnik klikne 'Choose Level' → Level 5")
print("2. Sustav pokreće kalibraciju s početnom razinom 5")
print("\n3. Prvo pitanje na Levelu 5:")
print("   ✅ Točno → Level 6 (kalibracija završava)")
print("   ❌ Netočno → Level 4 (kalibracija traje)")
print("\n4. Ako je pao na Level 4:")
print("   ✅ Točno → ostaješ Level 4 (kalibracija završava)")
print("   ❌ Netočno → Level 3 (kalibracija traje)")
print("\n5. Ako je skočio na Level 6:")
print("   ✅ Točno → Level 7 (normalno napredovanje)")
print("   ❌ Netočno → ostaješ Level 6 (normalno)")
print("\n6. Nakon kalibracije, sustav se ponaša normalno:")
print("   ✅ = +1 level")
print("   ❌ = ostaješ na istom")
print("\n🚀 Restartaj Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n🧪 Testiraj:")
print("   1. Klikni 'Choose Level' → odaberi 5")
print("   2. Namjerno pogriješi → vidi 'Calibration Mode: Level 4'")
print("   3. Odgovori točno → vidi 'Calibrated! Your level is 4'")