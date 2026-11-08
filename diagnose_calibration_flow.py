from pathlib import Path
import re
import sqlite3
import os

print("=" * 70)
print("🔍 DIJAGNOSTIKA KALIBRACIJSKOG FLOW-A")
print("=" * 70)

# ==========================================
# 1. Provjeri API - vraća li calibration_complete
# ==========================================
api_path = Path("api.py")
api_src = api_path.read_text(encoding="utf-8")

print("\n1. API /api/task/answer:")
answer_match = re.search(r'@app\.route\("/api/task/answer".*?(?=\n@app\.route|\Z)', api_src, re.DOTALL)
if answer_match:
    answer_code = answer_match.group(0)
    
    checks = [
        ("update_calibration", "update_calibration" in answer_code),
        ("calibration_complete", "calibration_complete" in answer_code),
        ("calibration", 'response["calibration"]' in answer_code),
    ]
    
    for name, found in checks:
        print(f"   {'✅' if found else '❌'} {name}")
    
    if "calibration_complete" not in answer_code:
        print("\n   ⚠️  API NE VRAĆA 'calibration_complete'!")
        print("   → Modal se neće pojaviti")
else:
    print("   ❌ Nema /api/task/answer rute!")

# ==========================================
# 2. Provjeri storage.update_calibration
# ==========================================
storage_path = Path("storage.py")
storage_src = storage_path.read_text(encoding="utf-8")

print("\n2. storage.update_calibration:")
if "def update_calibration" in storage_src:
    print("   ✅ Postoji")
    # Provjeri vraća li tuple (level, calibrated)
    update_match = re.search(r'def update_calibration\(.*?\n(?=def |\Z)', storage_src, re.DOTALL)
    if update_match:
        update_code = update_match.group(0)
        returns_tuple = "return new_level, bool(calibrated)" in update_code or "return new_level, calibrated" in update_code
        print(f"   {'✅' if returns_tuple else '❌'} Vraća (level, calibrated) tuple")
else:
    print("   ❌ Nema update_calibration!")

# ==========================================
# 3. Provjeri HTML - handleCalibrationComplete
# ==========================================
html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("\n3. HTML/JS:")
checks = [
    ("handleCalibrationComplete metoda", "handleCalibrationComplete" in html),
    ("calibration_complete u answer()", "calibration_complete" in html),
    ("showCalibrationModal state", "showCalibrationModal" in html),
    ("calibrationModalInfo state", "calibrationModalInfo" in html),
    ("Modal HTML", 'x-show="showCalibrationModal"' in html),
    ("continueCalibration metoda", "continueCalibration" in html),
    ("startCategoryCalibration metoda", "startCategoryCalibration" in html),
]

for name, found in checks:
    print(f"   {'✅' if found else '❌'} {name}")

# ==========================================
# 4. Provjeri answer() - poziva li handleCalibrationComplete
# ==========================================
print("\n4. answer() funkcija:")
answer_js_match = re.search(r'async answer\(idx\).*?(?=\n        async |\n        [a-zA-Z]+\(|\n    \})', html, re.DOTALL)
if answer_js_match:
    answer_js = answer_js_match.group(0)
    
    has_calib_check = "calibration_complete" in answer_js
    has_handle = "handleCalibrationComplete" in answer_js
    
    print(f"   {'✅' if has_calib_check else '❌'} Provjerava calibration_complete")
    print(f"   {'✅' if has_handle else '❌'} Poziva handleCalibrationComplete")
    
    if not has_calib_check or not has_handle:
        print("\n   ⚠️  answer() NE obrađuje kalibraciju!")
        print("   → Kad kalibracija završi, ništa se ne dogodi")
else:
    print("   ❌ Nisam pronašao answer() funkciju!")

# ==========================================
# 5. Provjeri trenutno stanje u bazi
# ==========================================
print("\n5. Baza - trenutno stanje:")
DB_PATH = os.getenv("DB_PATH", "output/pallas.db")
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
user = conn.execute("SELECT id FROM users ORDER BY id DESC LIMIT 1").fetchone()

if user:
    uid = user["id"]
    cals = conn.execute(
        "SELECT * FROM calibration_log WHERE user_id = ? ORDER BY id DESC",
        (uid,)
    ).fetchall()
    
    print(f"   User ID: {uid}")
    for c in cals:
        status = "✅ GOTOVA" if c["is_calibrated"] else "⏳ AKTIVNA"
        print(f"   {c['category_slug']}: Level {c['current_level']} | {status}")
    
    if not cals:
        print("   ❌ NEMA kalibracijskih zapisa!")
else:
    print("   ❌ Nema korisnika!")
conn.close()

print("\n" + "=" * 70)
print("🔧 POPRAVAK")
print("=" * 70)

# ==========================================
# POPRAVAK 1: API - uvijek vraća calibration_complete
# ==========================================
if "calibration_complete" not in answer_code:
    print("\n⚠️  Popravljam API odgovor...")
    
    old_resp = '''    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    if cal_result:
        response["calibration"] = {"next_level": cal_result[0], "calibrated": cal_result[1]}
    return jsonify(response)'''
    
    new_resp = '''    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    
    if cal_result:
        new_level, calibrated = cal_result
        response["calibration"] = {"next_level": new_level, "calibrated": calibrated}
        print(f"[CALIBRATION RESULT] new_level={new_level}, calibrated={calibrated}")
        
        if calibrated:
            # Provjeri sve kalibracije za ovog korisnika
            all_cals = storage.get_all_calibrations(session["user_id"])
            all_done = all(c["calibrated"] for c in all_cals.values())
            
            response["calibration_complete"] = {
                "category": task["category"],
                "level": new_level,
                "all_calibrations": all_cals,
                "all_done": all_done
            }
            print(f"[CALIBRATION COMPLETE] category={task['category']} level={new_level} all_done={all_done}")
    
    return jsonify(response)'''
    
    if old_resp in api_src:
        api_src = api_src.replace(old_resp, new_resp)
        api_path.write_text(api_src, encoding="utf-8")
        print("   ✅ API popravljen - uvijek vraća calibration_complete")
    else:
        print("   ⚠️  Nisam pronašao točan response kod")

# ==========================================
# POPRAVAK 2: JS - answer() poziva handleCalibrationComplete
# ==========================================
if answer_js_match and ("calibration_complete" not in answer_js or "handleCalibrationComplete" not in answer_js):
    print("\n⚠️  Popravljam JS answer()...")
    
    # Pronađi postojeći answer() i zamijeni
    old_answer_pattern = r'async answer\(idx\) \{.*?\n        \},'
    
    new_answer = '''async answer(idx) {
            if (this.answered && this.mode === 'practice') return;
            this.lastAnswer = idx;
            this.elapsedMs = performance.now() - this.startTime;
            if (this.timerHandle) clearInterval(this.timerHandle);
            const r = await fetch('/api/task/answer', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    task_id: this.task.id,
                    user_index: idx,
                    time_ms: Math.round(this.elapsedMs)
                })
            });
            if (!r.ok) { alert('Failed to submit answer'); return; }
            this.result = await r.json();
            this.answered = true;
            
            if (this.mode === 'test') {
                if (this.result.is_correct) this.testScore += this.task.difficulty;
                this.testTaskIds.push(this.task.id);
                this.testUserAnswers.push(idx);
                this.testTotalTime += this.elapsedMs;
                setTimeout(async () => {
                    this.testIndex++;
                    if (this.testIndex >= 15) { this.finishTest(); } else { await this.nextTask(); }
                }, 300);
            } else {
                await this.refreshProgress();
                
                // KALIBRACIJA - provjeri je li završila
                if (this.result && this.result.calibration_complete) {
                    console.log('[CALIBRATION] Complete!', this.result.calibration_complete);
                    const info = this.result.calibration_complete;
                    this.calibrationStatus = info.all_calibrations;
                    
                    const remaining = Object.entries(info.all_calibrations)
                        .filter(([cat, i]) => !i.calibrated)
                        .map(([cat]) => cat);
                    
                    this.calibrationModalInfo = {
                        category: info.category,
                        level: info.level,
                        remaining: remaining,
                        all_done: info.all_done
                    };
                    this.showCalibrationModal = true;
                    console.log('[CALIBRATION] Modal shown for', info.category);
                }
            }
        },'''
    
    html_new, count = re.subn(old_answer_pattern, new_answer, html, flags=re.DOTALL)
    
    if count > 0:
        html_path.write_text(html_new, encoding="utf-8")
        print(f"   ✅ answer() popravljen (zamijenjen {count})")
    else:
        print("   ⚠️  Nisam pronašao answer() za zamjenu")

# ==========================================
# POPRAVAK 3: Provjeri modal HTML
# ==========================================
if 'x-show="showCalibrationModal"' not in html:
    print("\n⚠️  Modal NEDOSTAJE - dodajem...")
    
    modal = '''
    <!-- CALIBRATION COMPLETE MODAL -->
    <div x-show="showCalibrationModal" class="fixed inset-0 bg-black/50 z-50 flex items-center justify-center p-4" x-cloak>
        <div class="bg-white rounded-3xl p-6 w-full max-w-sm shadow-2xl text-center space-y-4">
            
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
    
    html = html_path.read_text(encoding="utf-8")
    if "</body>" in html:
        html = html.replace("</body>", modal + "\n</body>", 1)
        html_path.write_text(html, encoding="utf-8")
        print("   ✅ Modal dodan")

print("\n" + "=" * 70)
print("🚀 TESIRAJTE PONOVNO")
print("=" * 70)
print("\n1. Restartajte Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n2. Osvježite stranicu (Ctrl+Shift+R)")
print("\n3. Testirajte:")
print("   a) Obrišite postojeće kalibracije (pokrenite: python reset_calibrations.py)")
print("   b) Kliknite 'Choose Level' → Level 5")
print("   c) Odgovorite na pitanje (točno ili netočno)")
print("   d) Kad kalibracija završi - trebao bi se pojaviti modal")
print("   e) U CMD-u vidjet ćete:")
print("      [CALIBRATION RESULT] new_level=X, calibrated=True")
print("      [CALIBRATION COMPLETE] category=sequences level=X all_done=False")
print("\n4. Ako modal ne reagira, otvorite F12 → Console:")
print("   Tražite: [CALIBRATION] Complete! {...}")