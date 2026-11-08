import storage
import sqlite3
import os

DB_PATH = os.getenv("DB_PATH", "output/pallas.db")

def diagnose():
    conn = storage.get_conn()
    
    # Nađi korisnika
    user = conn.execute("SELECT id, email FROM users ORDER BY id DESC LIMIT 1").fetchone()
    if not user:
        print("❌ Nema korisnika!")
        return
    
    uid = user["id"]
    print(f"👤 Korisnik: {user['email']} (ID: {uid})")
    print("=" * 70)
    
    # 1. Kalibracijski log
    print("\n📊 KALIBRACIJSKI LOG:")
    cals = conn.execute(
        "SELECT * FROM calibration_log WHERE user_id = ? ORDER BY id DESC",
        (uid,)
    ).fetchall()
    
    if not cals:
        print("   ❌ NEMA kalibracijskih zapisa!")
    else:
        for c in cals:
            status = "✅ ZAVRŠENA" if c["is_calibrated"] else "⏳ AKTIVNA"
            print(f"\n   ID {c['id']}: {c['category_slug']} | Starting: {c['starting_level']} | Current: {c['current_level']} | {status}")
    
    # 2. Zadnjih 10 pokušaja za sequences
    print("\n" + "=" * 70)
    print("📊 ZADNJIH 10 POKUŠAJA (Sequences):")
    attempts = conn.execute(
        "SELECT difficulty, is_correct, created_at FROM pokusaji WHERE user_id = ? AND category_slug = 'sequences' ORDER BY id DESC LIMIT 10",
        (uid,)
    ).fetchall()
    
    if not attempts:
        print("   ❌ Nema pokušaja")
    else:
        for a in attempts:
            status = "✅" if a["is_correct"] else "❌"
            print(f"   {status} Level {a['difficulty']} ({a['created_at']})")
    
    # 3. Što bi get_calibration vratio
    print("\n" + "=" * 70)
    print("📊 ŠTO BI SUSTAV SADA VRATIO:")
    
    for cat in ["sequences", "analogies", "matrices"]:
        # Provjeri aktivnu kalibraciju
        cal = conn.execute(
            "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = ? AND is_calibrated = 0 ORDER BY id DESC LIMIT 1",
            (uid, cat)
        ).fetchone()
        
        if cal:
            print(f"   {cat}: AKTIVNA kalibracija → Level {cal['current_level']}")
        else:
            # Provjeri adaptivni
            adaptive = storage.get_adaptive_difficulty(uid, cat)
            print(f"   {cat}: NEMA kalibracije → adaptivni Level {adaptive}")
    
    # 4. Provjeri API logiku za sljedeći zadatak
    print("\n" + "=" * 70)
    print("📊 KAKO ĆE API IZRAČUNATI SLJEDEĆI ZADATAK:")
    
    for cat in ["sequences", "analogies", "matrices"]:
        cal = storage.get_calibration(uid, cat)
        if cal:
            print(f"   {cat}: Kalibracija → Level {cal['current_level']}")
        else:
            req = None  # nema requesta
            adaptive = storage.get_adaptive_difficulty(uid, cat)
            print(f"   {cat}: Adaptivni → Level {adaptive}")
    
    # 5. Provjeri je li stara kalibracija ostala
    print("\n" + "=" * 70)
    print("🚨 MOGUĆI PROBLEM:")
    
    sequences_cal = conn.execute(
        "SELECT * FROM calibration_log WHERE user_id = ? AND category_slug = 'sequences' AND is_calibrated = 0 ORDER BY id DESC LIMIT 1",
        (uid,)
    ).fetchone()
    
    if sequences_cal:
        print(f"   ⚠️  Postoji AKTIVNA kalibracija za sequences!")
        print(f"      Starting: {sequences_cal['starting_level']}")
        print(f"      Current: {sequences_cal['current_level']}")
        print(f"      → Svaki novi zadatak ide na Level {sequences_cal['current_level']}")
        print(f"      → Ako je pao na 3, ostaje na 3 dok ne pogodiš")
    else:
        print(f"   ✅ Nema aktivne kalibracije za sequences")
    
    conn.close()

if __name__ == "__main__":
    diagnose()