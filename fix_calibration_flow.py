from pathlib import Path
import re
import sqlite3
import os

print("=" * 70)
print("🔧 POPRAVAK KALIBRACIJSKOG FLOW-A")
print("=" * 70)

# ==========================================
# 1. PROVJERI API RUTU
# ==========================================
api_path = Path("api.py")
api_src = api_path.read_text(encoding="utf-8")

if "/api/calibration/start" not in api_src:
    print("❌ /api/calibration/start NEDOSTAJE - dodajem")
    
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
    print(f"[CALIBRATION START] user={session['user_id']} category={category} level={starting_level}")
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
        api_path.write_text(api_src, encoding="utf-8")
        print("✅ api.py: /api/calibration/start + /status dodani")
else:
    print("✅ api.py: rute već postoje")

# Provjeri storage.start_calibration_clean
storage_path = Path("storage.py")
storage_src = storage_path.read_text(encoding="utf-8")

if "def start_calibration_clean" not in storage_src:
    print("❌ storage.start_calibration_clean NEDOSTAJE - dodajem")
    new_func = '''

def start_calibration_clean(user_id, category, starting_level):
    with get_conn() as c:
        c.execute("DELETE FROM calibration_log WHERE user_id = ? AND is_calibrated = 0", (user_id,))
        c.execute(
            "INSERT INTO calibration_log (user_id, category_slug, starting_level, current_level, is_calibrated) VALUES (?, ?, ?, ?, 0)",
            (user_id, category, starting_level, starting_level)
        )

def get_all_calibrations(user_id):
    with get_conn() as c:
        result = {}
        for cat in ["sequences", "analogies", "matrices"]:
            r = c.execute(
                "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = ? ORDER BY id DESC LIMIT 1",
                (user_id, cat)
            ).fetchone()
            if r:
                result[cat] = {"level": r["current_level"], "calibrated": bool(r["is_calibrated"]), "starting_level": r["starting_level"]}
            else:
                result[cat] = {"level": None, "calibrated": False, "starting_level": None}
    return result

'''
    storage_src += new_func
    storage_path.write_text(storage_src, encoding="utf-8")
    print("✅ storage.py: funkcije dodane")

# Provjeri calibration_log tablicu
DB_PATH = os.getenv("DB_PATH", "output/pallas.db")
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
conn.close()

# ==========================================
# 2. PROVJERI HTML - startFromLevel
# ==========================================
html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

# Provjeri je li startFromLevel ispravan
if 'startCategoryCalibration' not in html:
    print("❌ startCategoryCalibration NEDOSTAJE - dodajem")
    
    old_start = r'startFromLevel\(\) \{[^}]*\}'
    new_start = '''startFromLevel() {
            console.log('[CALIBRATION] startFromLevel called, level=' + this.setupLevel);
            this.startCategoryCalibration('sequences');
        },

        async startCategoryCalibration(category) {
            console.log('[CALIBRATION] Starting for ' + category + ' at level ' + this.setupLevel);
            try {
                const r = await fetch('/api/calibration/start', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        category: category,
                        starting_level: this.setupLevel
                    })
                });
                console.log('[CALIBRATION] Response:', r.status);
                if (!r.ok) {
                    const err = await r.json().catch(() => ({}));
                    alert('Calibration failed: ' + (err.error || r.status));
                    return;
                }
            } catch (e) {
                console.error('[CALIBRATION] Error:', e);
                alert('Network error: ' + e.message);
                return;
            }
            this.category = category;
            this.mode = 'practice';
            this.view = 'train';
            await this.nextTask();
        }'''
    
    match = re.search(old_start, html)
    if match:
        html = html[:match.start()] + new_start + html[match.end():]
        html_path.write_text(html, encoding="utf-8")
        print("✅ index.html: startFromLevel + startCategoryCalibration ažurirani")
    else:
        print("⚠️  Nisam pronašao startFromLevel u JS-u")
else:
    print("✅ index.html: startCategoryCalibration već postoji")

# Provjeri @click na level gumbima
if 'startFromLevel()' not in html.split('setupLevel = i')[1][:100] if 'setupLevel = i' in html else False:
    print("⚠️  @click možda ne poziva startFromLevel")

# ==========================================
# 3. TEST - simuliraj kalibraciju
# ==========================================
print("\n" + "=" * 70)
print("🧪 TEST - SIMULIRAM KALIBRACIJU")
print("=" * 70)

import api
client = api.app.test_client()

# Nađi korisnika
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
user = conn.execute("SELECT id FROM users ORDER BY id DESC LIMIT 1").fetchone()
uid = user["id"]
conn.close()

with client.session_transaction() as sess:
    sess['user_id'] = uid

print(f"\n👤 Testiram za user_id={uid}")

# Test 1: Start kalibracija Level 5
print("\n1. START kalibracija Level 5:")
res = client.post('/api/calibration/start', json={
    "category": "sequences",
    "starting_level": 5
})
print(f"   Status: {res.status_code}")
print(f"   Odgovor: {res.json}")

# Test 2: Provjeri status
print("\n2. STATUS nakon starta:")
res = client.get('/api/calibration/status')
print(f"   Status: {res.status_code}")
print(f"   Odgovor: {res.json}")

# Test 3: Zatraži zadatak - trebao bi biti Level 5
print("\n3. Zadatak nakon starta:")
res = client.get('/api/task/new?category=sequences')
if res.status_code == 200:
    print(f"   Level zadatka: {res.json['difficulty']} (trebao bi biti 5)")
else:
    print(f"   ❌ Greška: {res.status_code}")

# Test 4: Odgovori NETOČNO - trebao bi pasti na Level 4
print("\n4. Odgovaram NETOČNO:")
task_id = res.json['id']
# Nađi netočan indeks (nije correct_index)
res_check = client.get(f'/api/task/details/{task_id}')
# Ne postoji ta ruta, ali znamo da je correct_index u bazi
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
task_db = conn.execute("SELECT correct_index FROM zadaci WHERE id = ?", (task_id,)).fetchone()
conn.close()
wrong_index = (task_db["correct_index"] + 1) % 4

res = client.post('/api/task/answer', json={
    "task_id": task_id,
    "user_index": wrong_index,
    "time_ms": 3000
})
print(f"   Status: {res.status_code}")
print(f"   Odgovor: {res.json.get('calibration')}")

# Test 5: Provjeri status
print("\n5. STATUS nakon netočnog:")
res = client.get('/api/calibration/status')
print(f"   Sequences: {res.json['calibrations']['sequences']}")

# Test 6: Zatraži novi zadatak - trebao bi biti Level 4
print("\n6. Novi zadatak - trebao bi biti Level 4:")
res = client.get('/api/task/new?category=sequences')
if res.status_code == 200:
    print(f"   Level zadatka: {res.json['difficulty']} (trebao bi biti 4)")

# Test 7: Odgovori TOČNO - kalibracija bi trebala završiti
print("\n7. Odgovaram TOČNO:")
task_id = res.json['id']
conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
task_db = conn.execute("SELECT correct_index FROM zadaci WHERE id = ?", (task_id,)).fetchone()
conn.close()

res = client.post('/api/task/answer', json={
    "task_id": task_id,
    "user_index": task_db["correct_index"],
    "time_ms": 3000
})
print(f"   Status: {res.status_code}")
print(f"   Odgovor: {res.json.get('calibration')}")
print(f"   calibration_complete: {res.json.get('calibration_complete')}")

# Test 8: Status nakon točnog
print("\n8. FINALNI STATUS:")
res = client.get('/api/calibration/status')
print(f"   Sequences: {res.json['calibrations']['sequences']}")
print(f"   All done: {res.json['all_done']}")

# Obriši test kalibraciju
print("\n🧹 Brišem test kalibraciju...")
conn = sqlite3.connect(DB_PATH)
conn.execute("DELETE FROM calibration_log WHERE user_id = ?", (uid,))
conn.commit()
conn.close()
print("✅ Obrisano")

print("\n" + "=" * 70)
print("🎯 ŠTO SMO NAUČILI")
print("=" * 70)
print("\nAko je test prošao (Level 5 → 4 → kalibracija završena):")
print("   ✅ API i storage rade ispravno")
print("   ❌ Problem je u HTML/JS - klik na level ne poziva API")
print("\nAko test nije prošao:")
print("   ❌ Problem je u API/storage logici")
print("\n🚀 Restartaj Flask i otvori F12 → Console:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n   Klikni 'Choose Level' → Level 5")
print("   Javi mi što piše u konzoli (traži [CALIBRATION])")