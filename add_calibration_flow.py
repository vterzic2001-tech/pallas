from pathlib import Path
import re
import sqlite3
import os

DB_PATH = os.getenv("DB_PATH", "output/pallas.db")

# ==========================================
# 1. MIGRACIJA BAZE - provjeri calibration_log
# ==========================================
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='calibration_log'")
if not cursor.fetchone():
    cursor.execute('''
        CREATE TABLE calibration_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_slug TEXT NOT NULL,
            starting_level INTEGER NOT NULL,
            current_level INTEGER NOT NULL,
            is_calibrated INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    print("✅ Baza: calibration_log tablica kreirana")
else:
    print("ℹ️  Baza: calibration_log već postoji")
conn.close()

# ==========================================
# 2. STORAGE.PY - dodaj get_all_calibrations
# ==========================================
storage_path = Path("storage.py")
storage_src = storage_path.read_text(encoding="utf-8")

if "def get_all_calibrations" not in storage_src:
    new_funcs = '''

def get_all_calibrations(user_id):
    """Vraca dict svih kategorija -> {level, calibrated, starting_level}."""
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
                result[cat] = {"level": None, "calibrated": False, "starting_level": None}
    return result


def start_calibration_clean(user_id, category, starting_level):
    """Brise SVE nezavrsene kalibracije i zapocinje novu za kategoriju."""
    with get_conn() as c:
        c.execute("DELETE FROM calibration_log WHERE user_id = ? AND is_calibrated = 0", (user_id,))
        c.execute(
            "INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated) VALUES (?, ?, ?, ?, 0)",
            (user_id, category, starting_level, starting_level)
        )
'''
    storage_src += new_funcs
    storage_path.write_text(storage_src, encoding="utf-8")
    print("✅ storage.py: get_all_calibrations + start_calibration_clean dodani")
else:
    print("ℹ️  storage.py: funkcije već postoje")

# ==========================================
# 3. API.PY - rute za kalibraciju
# ==========================================
api_path = Path("api.py")
api_src = api_path.read_text(encoding="utf-8")

if "/api/calibration/start" not in api_src:
    new_routes = '''
@app.route("/api/calibration/start", methods=["POST"])
@login_required
def api_calibration_start():
    data = request.get_json() or {}
    category = data.get("category", "sequences")
    starting_level = int(data.get("starting_level", 5))
    starting_level = max(1, min(10, starting_level))
    if category not in ("sequences", "analogies", "matrices"):
        return jsonify({"error": "Invalid category"}), 400
    storage.start_calibration_clean(session["user_id"], category, starting_level)
    return jsonify({"ok": True, "category": category, "starting_level": starting_level})

@app.route("/api/calibration/status")
@login_required
def api_calibration_status():
    cals = storage.get_all_calibrations(session["user_id"])
    all_done = all(c["calibrated"] for c in cals.values())
    return jsonify({"calibrations": cals, "all_done": all_done})

'''
    marker = 'if __name__ == "__main__":'
    if marker in api_src:
        api_src = api_src.replace(marker, new_routes + marker, 1)
        print("✅ api.py: /api/calibration/start + /status dodani")

# Modificiraj answer da vrati calibration_complete
old_resp = '''    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    if cal_result:
        response["calibration"] = {"next_level": cal_result[0], "calibrated": cal_result[1]}
    return jsonify(response)'''

new_resp = '''    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    if cal_result:
        new_level, calibrated = cal_result
        response["calibration"] = {"next_level": new_level, "calibrated": calibrated}
        if calibrated:
            response["calibration_complete"] = {"category": task["category"], "level": new_level}
    return jsonify(response)'''

if old_resp in api_src:
    api_src = api_src.replace(old_resp, new_resp)
    print("✅ api.py: answer vraća calibration_complete")

# Počisti api_task_new - prioritet kalibracija
old_new = '''    # KLJUČNI POPRAVAK: Ako nema eksplicitnog difficulty, koristi adaptivni sustav
    req_diff = request.args.get("difficulty")
    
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

new_new = '''    # Prioritiziraj kalibraciju
    cal = storage.get_calibration(user_id, category)
    if cal:
        difficulty = cal["current_level"]
    else:
        req_diff = request.args.get("difficulty")
        if req_diff:
            try:
                difficulty = max(1, min(10, int(req_diff)))
            except ValueError:
                difficulty = 3
        else:
            difficulty = storage.get_adaptive_difficulty(user_id, category)'''

if old_new in api_src:
    api_src = api_src.replace(old_new, new_new)
    print("✅ api.py: api_task_new prioritizira kalibraciju")

api_path.write_text(api_src, encoding="utf-8")

# ==========================================
# 4. INDEX.HTML - state, modal, metode
# ==========================================
html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

# 4a. State varijable
if "showCalibrationModal:" not in html:
    for anchor in ["setupLevel: 3,", "setupCategory: 'sequences',", "showChat: false,"]:
        if anchor in html:
            html = html.replace(
                anchor,
                anchor + "\n        showCalibrationModal: false, calibrationStatus: {}, calibrationModalInfo: null,",
                1
            )
            print("✅ index.html: calibration state dodan")
            break

# 4b. Zamijeni startFromLevel
old_start = '''        startFromLevel() {
            this.category = 'sequences';
            this.manualDifficulty = this.setupLevel;
            this.mode = 'practice';
            this.view = 'train';
            this.nextTask();
        },'''

new_start = '''        async startFromLevel() {
            await this.startCategoryCalibration('sequences');
        },

        async startCategoryCalibration(category) {
            await fetch('/api/calibration/start', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    category: category,
                    starting_level: this.setupLevel
                })
            });
            this.category = category;
            this.mode = 'practice';
            this.view = 'train';
            await this.nextTask();
        },

        async handleCalibrationComplete(info) {
            const r = await fetch('/api/calibration/status');
            if (!r.ok) return;
            const status = await r.json();
            this.calibrationStatus = status.calibrations;
            
            const remaining = Object.entries(status.calibrations)
                .filter(([cat, i]) => !i.calibrated)
                .map(([cat]) => cat);
            
            this.calibrationModalInfo = {
                category: info.category,
                level: info.level,
                remaining: remaining,
                all_done: status.all_done
            };
            this.showCalibrationModal = true;
        },

        async continueCalibration(nextCategory) {
            this.showCalibrationModal = false;
            await this.startCategoryCalibration(nextCategory);
        },

        async skipCalibration() {
            this.showCalibrationModal = false;
            this.view = 'dashboard';
            await this.refreshProgress();
        },'''

if old_start in html:
    html = html.replace(old_start, new_start)
    print("✅ index.html: startFromLevel + kalibracijske metode")
else:
    print("⚠️  startFromLevel nije pronađen (provjeri strukturu)")

# 4c. U answer() pozovi handleCalibrationComplete
old_answer = '''            } else {
                await this.refreshProgress();
            }
        },'''

new_answer = '''            } else {
                await this.refreshProgress();
                if (this.result && this.result.calibration_complete) {
                    await this.handleCalibrationComplete(this.result.calibration_complete);
                }
            }
        },'''

if old_answer in html:
    html = html.replace(old_answer, new_answer, 1)
    print("✅ index.html: answer() poziva handleCalibrationComplete")

# 4d. Modal HTML - ubaci prije </body>
if 'calibrationModalInfo' not in html or 'x-show="showCalibrationModal"' not in html:
    modal = '''
    <!-- CALIBRATION COMPLETE MODAL -->
    <div x-show="showCalibrationModal" class="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" x-cloak>
        <div class="bg-white rounded-3xl p-6 w-full max-w-sm shadow-2xl text-center space-y-4">
            
            <!-- Single category complete -->
            <template x-if="calibrationModalInfo && !calibrationModalInfo.all_done">
                <div>
                    <div class="text-5xl mb-2">🎯</div>
                    <h3 class="text-xl font-extrabold text-gray-800 capitalize">
                        <span x-text="calibrationModalInfo.category"></span> Calibrated!
                    </h3>
                    <p class="text-gray-600 mt-1">Your level: <b class="text-pink-500" x-text="'Level ' + calibrationModalInfo.level"></b></p>
                    <p class="text-sm text-gray-500 mt-3">Calibrate next category:</p>
                    <div class="space-y-2 mt-2">
                        <template x-for="cat in calibrationModalInfo.remaining" :key="cat">
                            <button @click="continueCalibration(cat)" class="w-full bg-pink-500 hover:bg-pink-600 text-white py-3 rounded-2xl font-bold capitalize transition-colors" x-text="cat"></button>
                        </template>
                    </div>
                    <button @click="skipCalibration()" class="text-gray-400 text-sm mt-3 hover:text-gray-600">Skip and start training</button>
                </div>
            </template>

            <!-- All done -->
            <template x-if="calibrationModalInfo && calibrationModalInfo.all_done">
                <div>
                    <div class="text-5xl mb-2">🎉</div>
                    <h3 class="text-xl font-extrabold text-gray-800">All Calibrated!</h3>
                    <p class="text-sm text-gray-500 mt-1">Your baseline:</p>
                    <div class="space-y-2 mt-3 text-left">
                        <template x-for="(info, cat) in calibrationStatus" :key="cat">
                            <div class="flex justify-between p-3 bg-gray-50 rounded-xl">
                                <span class="capitalize font-bold text-gray-700" x-text="cat"></span>
                                <span class="text-pink-500 font-bold" x-text="'Level ' + info.level"></span>
                            </div>
                        </template>
                    </div>
                    <button @click="skipCalibration()" class="w-full bg-pink-500 hover:bg-pink-600 text-white py-3 rounded-2xl font-bold mt-4 transition-colors">Start Training</button>
                </div>
            </template>
        </div>
    </div>
'''
    if "</body>" in html:
        html = html.replace("</body>", modal + "\n</body>", 1)
        print("✅ index.html: Kalibracijski modal dodan")

html_path.write_text(html, encoding="utf-8")

print("\n" + "=" * 70)
print("🎯 NOVI KALIBRACIJSKI FLOW")
print("=" * 70)
print("\n1. Korisnik klikne 'Choose Level' → odabere Level 5")
print("2. Sustav pokreće kalibraciju za SEQUENCES na Level 5")
print("3. Korisnik odgovara:")
print("   ✅ Točno → Level 6 → KALIBRACIJA GOTOVA")
print("   ❌ Netočno → Level 4 → kalibracija traje")
print("\n4. Kad Sequences kalibracija završi - MODAL:")
print("   🎯 Sequences Calibrated! Level 6")
print("   Kalibriraj sljedeću:")
print("   [Analogies]  [Matrices]")
print("   [Skip and start training]")
print("\n5. Klik 'Analogies' → kalibracija za Analogies na Level 5")
print("   ... isti postupak ...")
print("\n6. Kad sve 3 završe - MODAL:")
print("   🎉 All Calibrated!")
print("   Sequences: Level 6")
print("   Analogies: Level 4")
print("   Matrices: Level 8")
print("   [Start Training]")
print("\n🚀 Restartaj Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("   Ctrl+Shift+R u browseru")