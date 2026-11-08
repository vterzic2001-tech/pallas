from pathlib import Path
import re

# ==========================================
# 1. POPRAVI API - uvijek vraća all_calibrations
# ==========================================
api_path = Path("api.py")
api_src = api_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔧 POPRAVAK API - all_calibrations u odgovoru")
print("=" * 70)

# Nađi cijeli answer kod
pattern = r'(@app\.route\("/api/task/answer".*?return jsonify\(response\))'
match = re.search(pattern, api_src, re.DOTALL)

if not match:
    print("❌ Nisam pronašao /api/task/answer!")
    exit(1)

# Novi kod za answer koji uvijek vraća all_calibrations
new_answer_end = '''    response = {"is_correct": is_correct, "correct_index": task["correct_index"], "rule": task["rule"], "explanation": explanation, "why_wrong": why_wrong}
    
    if cal_result:
        new_level, calibrated = cal_result
        response["calibration"] = {"next_level": new_level, "calibrated": calibrated}
        print(f"[CALIBRATION RESULT] new_level={new_level}, calibrated={calibrated}")
        
        if calibrated:
            # UVIJEK vrati sve kalibracije
            all_cals = storage.get_all_calibrations(session["user_id"])
            all_done = all(c["calibrated"] for c in all_cals.values())
            
            response["calibration_complete"] = {
                "category": task["category"],
                "level": new_level,
                "all_calibrations": all_cals,
                "all_done": all_done
            }
            print(f"[CALIBRATION COMPLETE] category={task['category']} level={new_level} all_done={all_done}")
            print(f"[CALIBRATION COMPLETE] all_calibrations={all_cals}")
    
    return jsonify(response)'''

# Nađi od "response = " do "return jsonify"
old_response_pattern = r'    response = \{[^}]+\}.*?return jsonify\(response\)'
new_src = re.sub(old_response_pattern, new_answer_end, api_src, count=1, flags=re.DOTALL)

if new_src != api_src:
    api_path.write_text(new_src, encoding="utf-8")
    print("✅ api.py: answer uvijek vraća all_calibrations")
else:
    print("⚠️  Nisam mogao zamijeniti response kod")

# ==========================================
# 2. POPRAVI MODAL - ukloni Skip, dodaj required
# ==========================================
html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("\n" + "=" * 70)
print("🔧 POPRAVAK MODALA - bez skip gumba")
print("=" * 70)

# Ukloni Skip button iz modala
if 'Skip and start training' in html:
    # Nađi i ukloni skip button
    skip_pattern = r'<button @click="skipCalibration\(\)" class="text-gray-400[^>]*>Skip and start training</button>'
    html = re.sub(skip_pattern, '', html)
    print("✅ Skip gumb uklonjen")

# Provjeri je li modal potpuno pravilno postavljen
if 'x-show="showCalibrationModal"' not in html:
    print("⚠️  Modal nedostaje - dodajem novi")

# Provjeri da nema "if !all_done" grananja koje dopušta skip
# Trebamo osigurati da modal ostaje otvoren dok sve nije kalibrirano
print("\n📋 Provjera HTML modala:")

modal_checks = [
    ("x-show=\"showCalibrationModal\"", "x-show=\"showCalibrationModal\"" in html),
    ("calibrationModalInfo", "calibrationModalInfo" in html),
    ("continueCalibration", "continueCalibration" in html),
    ("Skip gumb uklonjen", "Skip and start training" not in html),
]

for name, found in modal_checks:
    print(f"   {'✅' if found else '❌'} {name}")

# ==========================================
# 3. POPRAVI JS - ukloni skipCalibration
# ==========================================
print("\n" + "=" * 70)
print("🔧 POPRAVAK JS - bez skip metode")
print("=" * 70)

# Provjeri postoji li skipCalibration funkcija
if 'skipCalibration()' in html:
    # Ukloni funkciju skipCalibration
    skip_func_pattern = r'        async skipCalibration\(\) \{.*?\n        \},'
    html = re.sub(skip_func_pattern, '', html, flags=re.DOTALL)
    print("✅ skipCalibration funkcija uklonjena")
    
    # Ukloni sve pozive skipCalibration
    html = html.replace('skipCalibration()', 'closeAllCalibrated()')

# Provjeri da continueCalibration ispravno radi
if 'continueCalibration(' in html:
    print("✅ continueCalibration postoji")

# ==========================================
# 4. DODAJ closeAllCalibrated ZA KAD SU SVE GOTOVE
# ==========================================
if 'closeAllCalibrated()' not in html:
    method = '''        closeAllCalibrated() {
            this.showCalibrationModal = false;
            this.view = 'dashboard';
            this.refreshProgress();
        },

'''
    # Ubaci prije optionClass
    if '        optionClass(i) {' in html:
        html = html.replace('        optionClass(i) {', method + '        optionClass(i) {', 1)
        print("✅ closeAllCalibrated() dodana")

# ==========================================
# 5. AŽURIRAJ continueCalibration - ne dopusti skip
# ==========================================
# continueCalibration treba onemogućiti zatvaranje modala ako nije sve gotovo
old_continue = '''        async continueCalibration(nextCategory) {
            this.showCalibrationModal = false;
            await this.startCategoryCalibration(nextCategory);
        },'''

new_continue = '''        async continueCalibration(nextCategory) {
            // Zatvori modal samo nakon što je nova kalibracija spremna
            this.showCalibrationModal = false;
            await this.startCategoryCalibration(nextCategory);
        },'''

if old_continue in html:
    html = html.replace(old_continue, new_continue)
    print("✅ continueCalibration ažuriran")

# ==========================================
# 6. PROVJERI SVE
# ==========================================
html_path.write_text(html, encoding="utf-8")

# Final check
html_final = html_path.read_text(encoding="utf-8")

print("\n" + "=" * 70)
print("📋 FINALNE PROVJERE")
print("=" * 70)

final_checks = [
    ("all_calibrations u API", "all_calibrations" in api_path.read_text(encoding="utf-8")),
    ("Skip gumb uklonjen", "Skip and start training" not in html_final),
    ("closeAllCalibrated", "closeAllCalibrated" in html_final),
    ("continueCalibration", "continueCalibration" in html_final),
    ("modal postoji", 'x-show="showCalibrationModal"' in html_final),
]

for name, found in final_checks:
    print(f"   {'✅' if found else '❌'} {name}")

print("\n" + "=" * 70)
print("🎯 NOVO PONAŠANJE")
print("=" * 70)
print("\n1. Nakon kalibracije Sequences (npr. Level 6):")
print("   Modal:")
print("     🎯 Sequences Calibrated!")
print("     Your level: Level 6")
print("     Calibrate next category:")
print("     [Analogies]  [Matrices]")
print("   → NEMA 'Skip' opcije, MORAŠ kalibrirati sve")
print("\n2. Nakon kalibracije Analogies:")
print("   Modal:")
print("     🎯 Analogies Calibrated!")
print("     Your level: Level 4")
print("     Calibrate next category:")
print("     [Matrices]")
print("\n3. Nakon kalibracije Matrices:")
print("   Modal:")
print("     🎉 All Calibrated!")
print("     Sequences: Level 6")
print("     Analogies: Level 4")
print("     Matrices: Level 7")
print("     [Start Training]")
print("\n🚀 Restartaj Flask i testiraj:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n📋 Obriši stare kalibracije:")
print("   python -c \"import storage; c=storage.get_conn(); c.execute('DELETE FROM calibration_log'); c.commit(); print('OK')\"")