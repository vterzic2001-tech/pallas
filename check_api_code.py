from pathlib import Path
import re

print("=" * 70)
print("🔍 PROVJERA api_task_new LOGIKE")
print("=" * 70)

api_path = Path("api.py")
api_src = api_path.read_text(encoding="utf-8")

# Nađi api_task_new funkciju
match = re.search(r'@app\.route\("/api/task/new"\).*?(?=\n@app\.route|\Z)', api_src, re.DOTALL)

if not match:
    print("❌ Nisam pronašao /api/task/new rutu!")
    exit(1)

func_code = match.group(0)

print("\n📋 TRENUTNI KOD /api/task/new:")
print("─" * 70)
print(func_code)
print("─" * 70)

# Provjeri ključne dijelove
print("\n🔍 PROVJERE:")
checks = [
    ("get_calibration", "get_calibration" in func_code, "Čita kalibraciju"),
    ("cal['current_level']", "current_level" in func_code, "Koristi kalibracijski level"),
    ("get_adaptive_difficulty", "get_adaptive_difficulty" in func_code, "Koristi adaptivni"),
]

for name, found, desc in checks:
    print(f"   {'✅' if found else '❌'} {name}: {desc}")

# Provjeri prioritet - kalibracija bi trebala biti PRIJE adaptivnog
cal_pos = func_code.find("get_calibration")
adaptive_pos = func_code.find("get_adaptive_difficulty")

if cal_pos != -1 and adaptive_pos != -1:
    if cal_pos < adaptive_pos:
        print(f"\n✅ Kalibracija se provjerava PRIJE adaptivnog")
    else:
        print(f"\n❌ Kalibracija se provjerava POSLIJE adaptivnog - KRIVA LOGIKA!")
elif cal_pos != -1:
    print(f"\n✅ Samo kalibracija (nema adaptivnog)")
elif adaptive_pos != -1:
    print(f"\n❌ Samo adaptivni (kalibracija NEDOSTAJE!)")

# Provjeri storage.py
print("\n" + "=" * 70)
print("🔍 PROVJERA storage.py")
print("=" * 70)

storage_path = Path("storage.py")
storage_src = storage_path.read_text(encoding="utf-8")

storage_checks = [
    ("get_calibration", "def get_calibration" in storage_src),
    ("start_calibration_clean", "def start_calibration_clean" in storage_src),
    ("get_all_calibrations", "def get_all_calibrations" in storage_src),
    ("update_calibration", "def update_calibration" in storage_src),
]

for name, found in storage_checks:
    print(f"   {'✅' if found else '❌'} {name}")

# ==========================================
# POPRAVAK - prepiši api_task_new
# ==========================================
print("\n" + "=" * 70)
print("🔧 POPRAVAK /api/task/new")
print("=" * 70)

new_func = '''@app.route("/api/task/new")
@login_required
def api_task_new():
    category = request.args.get("category", "sequences")
    if category not in ("sequences", "analogies", "matrices"):
        return jsonify({"error": "Unknown category"}), 400
    
    user_id = session["user_id"]
    
    # 1. PRVO provjeri aktivnu kalibraciju (najviši prioritet)
    cal = storage.get_calibration(user_id, category)
    if cal:
        difficulty = cal["current_level"]
        print(f"[TASK NEW] Kalibracija aktivna za {category}: Level {difficulty}")
    else:
        # 2. Ako nema kalibracije, koristi request ili adaptivni
        req_diff = request.args.get("difficulty")
        if req_diff:
            try:
                difficulty = max(1, min(10, int(req_diff)))
            except ValueError:
                difficulty = 3
        else:
            difficulty = storage.get_adaptive_difficulty(user_id, category)
        print(f"[TASK NEW] Adaptivni za {category}: Level {difficulty}")
    
    prev = storage.get_last_stem(user_id, category)
    
    try:
        task = storage.get_bank_task(category, difficulty)
        if not task:
            if category == "matrices":
                task = storage.generate_matrix_python(difficulty)
            else:
                task = generate_task(category, difficulty, previous_stem=prev)
    except Exception as e:
        return jsonify({"error": f"Task generation failed: {e}"}), 500
    
    task_id = storage.save_task(user_id, task)
    return jsonify({
        "id": task_id, 
        "category": task["category"], 
        "difficulty": task["difficulty"], 
        "stem": task["stem"], 
        "options": task["options"], 
        "grid": task.get("grid", [])
    })

'''

# Zamijeni funkciju
new_src = api_src[:match.start()] + new_func + api_src[match.end():]
api_path.write_text(new_src, encoding="utf-8")
print("✅ api_task_new prepisan s prioritetom kalibracije")

# Provjeri da je zamjena uspjela
verify_src = api_path.read_text(encoding="utf-8")
verify_match = re.search(r'@app\.route\("/api/task/new"\).*?(?=\n@app\.route|\Z)', verify_src, re.DOTALL)
verify_code = verify_match.group(0)

if "get_calibration" in verify_code and "current_level" in verify_code:
    print("✅ Potvrda: kalibracija je sada u kodu")
else:
    print("❌ Potvrda nije prošla - nešto je pošlo po zlu")

print("\n" + "=" * 70)
print("🚀 RESTARTAJ I TESTIRAJ")
print("=" * 70)
print("\n1. Restartaj Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n2. Osvježi stranicu (Ctrl+Shift+R)")
print("3. Klikni 'Choose Level' → Level 5")
print("4. U CMD-u (Flask) vidjet ćeš:")
print("   [CALIBRATION START] user=... category=sequences level=5")
print("   [TASK NEW] Kalibracija aktivna za sequences: Level 5")
print("\nAko vidiš 'Level 5' u [TASK NEW] - radi!")
print("Ako vidiš 'Level 3' - kalibracija se ne čita")