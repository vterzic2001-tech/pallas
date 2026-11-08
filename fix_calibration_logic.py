from pathlib import Path
import re
import sqlite3
import os

storage_path = Path("storage.py")
storage_src = storage_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔧 POPRAVAK KALIBRACIJSKE LOGIKE")
print("=" * 70)

# Nađi update_calibration funkciju
pattern = r'def update_calibration\(user_id, category, current_level, is_correct\):.*?(?=def |\Z)'

new_func = '''def update_calibration(user_id, category, current_level, is_correct):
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

'''

match = re.search(pattern, storage_src, re.DOTALL)
if match:
    storage_src = storage_src[:match.start()] + new_func + storage_src[match.end():]
    storage_path.write_text(storage_src, encoding="utf-8")
    print("✅ storage.py: update_calibration popravljen")
else:
    print("❌ Nisam pronašao update_calibration")

# ==========================================
# Test logike
# ==========================================
print("\n" + "=" * 70)
print("🧪 TEST LOGIKE")
print("=" * 70)

def simulate(starting, answers):
    """Simulira kalibraciju s nizom odgovora."""
    current = starting
    for correct in answers:
        if correct:
            if current < starting:
                new_level = current
                calibrated = 1
            else:
                new_level = min(10, current + 1)
                calibrated = 0
        else:
            if current < starting:
                new_level = max(1, current - 1)
                calibrated = 0
            elif current == starting:
                new_level = max(1, current - 1)
                calibrated = 0
            else:
                new_level = max(1, current - 1)
                calibrated = 1
        
        status = "KALIBRIRANO" if calibrated else "nastavi"
        print(f"   Level {current} {'✅' if correct else '❌'} → Level {new_level} ({status})")
        current = new_level
        if calibrated:
            print(f"   🎯 KALIBRACIJA ZAVRŠILA na Levelu {new_level}")
            return new_level
    return current

print("\n1. Start L5, točno → točno → netočno:")
result = simulate(5, [True, True, False])
print(f"   Rezultat: Level {result} (očekivano 6)")
assert result == 6, f"FAIL: očekivano 6, dobio {result}"

print("\n2. Start L5, točno → točno → točno → netočno:")
result = simulate(5, [True, True, True, False])
print(f"   Rezultat: Level {result} (očekivano 7)")
assert result == 7, f"FAIL: očekivano 7, dobio {result}"

print("\n3. Start L5, netočno → netočno → točno:")
result = simulate(5, [False, False, True])
print(f"   Rezultat: Level {result} (očekivano 3)")
assert result == 3, f"FAIL: očekivano 3, dobio {result}"

print("\n4. Start L5, netočno → točno:")
result = simulate(5, [False, True])
print(f"   Rezultat: Level {result} (očekivano 4)")
assert result == 4, f"FAIL: očekivano 4, dobio {result}"

print("\n5. Start L5, točno → netočno:")
result = simulate(5, [True, False])
print(f"   Rezultat: Level {result} (očekivano 5)")
assert result == 5, f"FAIL: očekivano 5, dobio {result}"

print("\n✅ SVI TESTOVI PROŠLI!")

print("\n" + "=" * 70)
print("🚀 RESTARTAJ I TESTIRAJ")
print("=" * 70)
print("\n1. Restartaj Flask:")
print("   taskkill /F /IM python.exe")
print("   .venv\\Scripts\\activate")
print("   python api.py")
print("\n2. Obriši stare kalibracije:")
print("   python -c \"import storage; c=storage.get_conn(); c.execute('DELETE FROM calibration_log'); c.commit(); print('OK')\"")
print("\n3. Osvježi browser (Ctrl+Shift+R)")
print("\n4. Testiraj:")
print("   a) Choose Level → 5")
print("   b) Odgovori TOČNO")
print("      → Trebao bi dobiti Level 6 (bez modala!)")
print("      → CMD: [CALIBRATION] start=5 current=5 correct=True → new=6 calibrated=0")
print("   c) Odgovori TOČNO na Levelu 6")
print("      → Trebao bi dobiti Level 7")
print("   d) Odgovori NETOČNO na Levelu 7")
print("      → Trebao bi se pojaviti MODAL s 'Sequences Calibrated! Level 6'")