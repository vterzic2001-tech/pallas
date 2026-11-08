from pathlib import Path
import re

html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔧 PRISILNI POPRAVAK KALIBRACIJSKOG MODALA")
print("=" * 70)

# ==========================================
# 1. PRONAĐI I ZAMIJENI answer() FUNKCIJU
# ==========================================
answer_pattern = r'async answer\(idx\) \{.*?\n        \},'
answer_match = re.search(answer_pattern, html, re.DOTALL)

if not answer_match:
    print("❌ Nisam pronašao answer()!")
    exit(1)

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
            console.log('[ANSWER] Result:', this.result);
            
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
                    this.calibrationStatus = info.all_calibrations || {};
                    
                    const remaining = Object.entries(this.calibrationStatus)
                        .filter(([cat, i]) => !i.calibrated)
                        .map(([cat]) => cat);
                    
                    this.calibrationModalInfo = {
                        category: info.category,
                        level: info.level,
                        remaining: remaining,
                        all_done: info.all_done
                    };
                    console.log('[CALIBRATION] Modal info:', this.calibrationModalInfo);
                    this.showCalibrationModal = true;
                    console.log('[CALIBRATION] showCalibrationModal set to', this.showCalibrationModal);
                } else {
                    console.log('[CALIBRATION] No calibration_complete in result');
                }
            }
        },'''

html = re.sub(answer_pattern, new_answer, html, flags=re.DOTALL)
print("✅ answer() prepisan s debug logovima")

# ==========================================
# 2. PROVJERI STATE VARIJABLE
# ==========================================
state_checks = [
    ("showCalibrationModal", "showCalibrationModal:"),
    ("calibrationStatus", "calibrationStatus:"),
    ("calibrationModalInfo", "calibrationModalInfo:"),
]

for name, marker in state_checks:
    if marker not in html:
        # Dodaj nakon setupLevel
        if 'setupLevel:' in html:
            idx = html.find('setupLevel:')
            end_idx = html.find(',', idx)
            if end_idx != -1:
                html = html[:end_idx+1] + f"\n        {name}: {'false' if 'show' in name else 'null' if 'Info' in name else '{}' if 'Status' in name else 'null'}," + html[end_idx+1:]
                print(f"✅ State dodan: {name}")
                break

# ==========================================
# 3. PROVJERI METODE
# ==========================================
methods_needed = [
    ("continueCalibration", '''        async continueCalibration(nextCategory) {
            this.showCalibrationModal = false;
            this.startCategoryCalibration(nextCategory);
        },

        async skipCalibration() {
            this.showCalibrationModal = false;
            this.view = 'dashboard';
            await this.refreshProgress();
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
        },'''),
]

for name, code in methods_needed:
    if f"{name}(" not in html:
        # Ubaci prije optionClass
        if '        optionClass(i) {' in html:
            html = html.replace('        optionClass(i) {', code + '\n\n        optionClass(i) {', 1)
            print(f"✅ Metode dodane: {name}")

# ==========================================
# 4. PROVJERI MODAL HTML - DODAJ AKO NEDOSTAJE
# ==========================================
if 'x-show="showCalibrationModal"' not in html:
    print("⚠️  Modal NEDOSTAJE - dodajem...")
    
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
    
    if "</body>" in html:
        html = html.replace("</body>", modal + "\n</body>", 1)
        print("✅ Modal dodan prije </body>")
else:
    print("✅ Modal već postoji")

# ==========================================
# 5. SPREMI I PROVJERI
# ==========================================
html_path.write_text(html, encoding="utf-8")

# Provjeri
html_new = html_path.read_text(encoding="utf-8")

checks = [
    ("[CALIBRATION] Complete!", "[CALIBRATION] Complete!" in html_new),
    ("showCalibrationModal = true", "showCalibrationModal = true" in html_new),
    ("x-show=\"showCalibrationModal\"", 'x-show="showCalibrationModal"' in html_new),
    ("handleCalibrationComplete", "handleCalibrationComplete" in html_new),
    ("continueCalibration", "continueCalibration(" in html_new),
    ("startCategoryCalibration", "startCategoryCalibration(" in html_new),
]

print("\n📋 FINALNE PROVJERE:")
for name, found in checks:
    print(f"   {'✅' if found else '❌'} {name}")

print("\n" + "=" * 70)
print("🚀 RESTARTAJ I TESTIRAJ")
print("=" * 70)
print("\n1. Restartaj Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n2. Osvježi (Ctrl+Shift+R)")
print("\n3. Obriši stare kalibracije:")
print("   python -c \"import storage; c=storage.get_conn(); c.execute('DELETE FROM calibration_log'); c.commit(); print('OK')\"")
print("\n4. Testiraj:")
print("   a) Klikni 'Choose Level' → Level 5")
print("   b) Odgovori TOČNO")
print("   c) U F12 Console trebaš vidjeti:")
print("      [ANSWER] Result: {...calibration_complete...}")
print("      [CALIBRATION] Complete! {...}")
print("      [CALIBRATION] Modal info: {...}")
print("      [CALIBRATION] showCalibrationModal set to true")
print("   d) Trebao bi se pojaviti modal s 'Sequences Calibrated!'")