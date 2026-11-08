from pathlib import Path
import re

html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔍 DIJAGNOSTIKA continueCalibration")
print("=" * 70)

# 1. Provjeri postoji li metoda u JS
print("\n1. JS metode:")
checks = [
    ("continueCalibration(", "continueCalibration(" in html),
    ("startCategoryCalibration(", "startCategoryCalibration(" in html),
    ("closeAllCalibrated(", "closeAllCalibrated(" in html),
]

for name, found in checks:
    print(f"   {'✅' if found else '❌'} {name}")

# 2. Provjeri @click binding
print("\n2. @click na gumbima:")
clicks = re.findall(r'@click="(continueCalibration\([^"]*\))"', html)
if clicks:
    for c in clicks:
        print(f"   ✅ @click=\"{c}\"")
else:
    print("   ❌ Nema @click s continueCalibration")

# 3. Pronađi gdje su funkcije definirane
print("\n3. Gdje su funkcije u JS-u:")

# Nađi pallasApp objekt
func_start = html.find('function pallasApp()')
if func_start != -1:
    return_idx = html.find('return {', func_start)
    
    if return_idx != -1:
        # Nađi kraj objekta
        depth = 0
        pos = return_idx + 8
        obj_end = None
        while pos < len(html):
            if html[pos] == '{':
                depth += 1
            elif html[pos] == '}':
                if depth == 0:
                    obj_end = pos
                    break
                depth -= 1
            pos += 1
        
        if obj_end:
            obj_content = html[return_idx:obj_end]
            
            print(f"   Objekt od {return_idx} do {obj_end}")
            print(f"   continueCalibration unutar objekta: {'✅' if 'continueCalibration(' in obj_content else '❌'}")
            
            # Ako nije unutra, gdje je?
            if 'continueCalibration(' in html and 'continueCalibration(' not in obj_content:
                idx = html.find('continueCalibration(')
                print(f"   ⚠️  continueCalibration je IZVAN objekta na poziciji {idx}")
                print(f"   Kontekst: {html[max(0, idx-100):idx+100]}")

# 4. Provjeri setupLevel state
print("\n4. setupLevel state:")
if 'setupLevel:' in html:
    match = re.search(r'setupLevel:\s*(\d+)', html)
    if match:
        print(f"   ✅ setupLevel: {match.group(1)}")
else:
    print("   ❌ setupLevel NEDOSTAJE!")

# 5. Provjeri showCalibrationModal state
print("\n5. showCalibrationModal state:")
print(f"   {'✅' if 'showCalibrationModal:' in html else '❌'} postoji")

# ==========================================
# POPRAVAK - prepiši cijeli blok s modal logikom
# ==========================================
print("\n" + "=" * 70)
print("🔧 POPRAVAK - dodajem sve potrebne metode")
print("=" * 70)

# Ukloni postojeće continueCalibration/startCategoryCalibration ako postoje
html = re.sub(r'        async continueCalibration\([^)]*\) \{.*?\n        \},', '', html, flags=re.DOTALL)
html = re.sub(r'        async startCategoryCalibration\([^)]*\) \{.*?\n        \},', '', html, flags=re.DOTALL)
html = re.sub(r'        closeAllCalibrated\([^)]*\) \{.*?\n        \},', '', html, flags=re.DOTALL)

# Nađi pallasApp
func_start = html.find('function pallasApp()')
return_idx = html.find('return {', func_start)
depth = 0
pos = return_idx + 8
obj_end = None
while pos < len(html):
    if html[pos] == '{':
        depth += 1
    elif html[pos] == '}':
        if depth == 0:
            obj_end = pos
            break
        depth -= 1
    pos += 1

# Dodaj sve metode PRIJE zadnjeg } objekta
new_methods = '''
        async continueCalibration(nextCategory) {
            console.log('[CALIBRATION] continueCalibration called with:', nextCategory);
            console.log('[CALIBRATION] setupLevel is:', this.setupLevel);
            this.showCalibrationModal = false;
            
            try {
                console.log('[CALIBRATION] Sending start request...');
                const res = await fetch('/api/calibration/start', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        category: nextCategory,
                        starting_level: this.setupLevel
                    })
                });
                console.log('[CALIBRATION] Start response status:', res.status);
                
                if (!res.ok) {
                    const err = await res.json().catch(() => ({}));
                    alert('Failed to start calibration: ' + (err.error || res.status));
                    return;
                }
                
                const data = await res.json();
                console.log('[CALIBRATION] Start response:', data);
                
                this.category = nextCategory;
                this.mode = 'practice';
                this.view = 'train';
                
                console.log('[CALIBRATION] Loading task for category:', nextCategory);
                await this.nextTask();
                console.log('[CALIBRATION] Task loaded successfully');
                
            } catch (e) {
                console.error('[CALIBRATION] Error:', e);
                alert('Error: ' + e.message);
            }
        },

        closeAllCalibrated() {
            this.showCalibrationModal = false;
            this.view = 'dashboard';
            this.refreshProgress();
        },

'''

html = html[:obj_end] + new_methods + html[obj_end:]

html_path.write_text(html, encoding="utf-8")
print("✅ Metode dodane PRIJE zadnjeg } objekta")

# Provjera
html_new = html_path.read_text(encoding="utf-8")
func_start = html_new.find('function pallasApp()')
return_idx = html_new.find('return {', func_start)
depth = 0
pos = return_idx + 8
while pos < len(html_new):
    if html_new[pos] == '{':
        depth += 1
    elif html_new[pos] == '}':
        if depth == 0:
            obj_end_new = pos
            break
        depth -= 1
    pos += 1

obj_content = html_new[return_idx:obj_end_new]
print(f"\n📋 Provjera nakon popravka:")
print(f"   continueCalibration unutar objekta: {'✅' if 'continueCalibration(' in obj_content else '❌'}")
print(f"   closeAllCalibrated unutar objekta: {'✅' if 'closeAllCalibrated(' in obj_content else '❌'}")

print("\n" + "=" * 70)
print("🚀 RESTARTAJ I TESTIRAJ")
print("=" * 70)
print("\n1. Restartaj Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n2. Obriši kalibracije:")
print("   python -c \"import storage; c=storage.get_conn(); c.execute('DELETE FROM calibration_log'); c.commit(); print('OK')\"")
print("\n3. Osvježi browser (Ctrl+Shift+R)")
print("\n4. Otvori F12 → Console")
print("\n5. Testiraj:")
print("   a) Choose Level → 5")
print("   b) Kalibriraj Sequences (točno → netočno)")
print("   c) Modal se pojavi s gumbima")
print("   d) Klikni 'Analogies'")
print("\n6. U F12 Console ćeš vidjeti:")
print("   [CALIBRATION] continueCalibration called with: analogies")
print("   [CALIBRATION] setupLevel is: 5")
print("   [CALIBRATION] Sending start request...")
print("   [CALIBRATION] Start response status: 200")
print("   [CALIBRATION] Start response: {ok: true, ...}")
print("   [CALIBRATION] Loading task for category: analogies")
print("   [CALIBRATION] Task loaded successfully")