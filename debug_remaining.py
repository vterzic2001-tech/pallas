import storage
import sqlite3
import os
import json

DB_PATH = os.getenv("DB_PATH", "output/pallas.db")

def debug():
    conn = storage.get_conn()
    user = conn.execute("SELECT id FROM users ORDER BY id DESC LIMIT 1").fetchone()
    if not user:
        print("❌ Nema korisnika!")
        return
    
    uid = user["id"]
    print(f"👤 User ID: {uid}")
    print("=" * 70)
    
    # 1. get_all_calibrations
    print("\n1. storage.get_all_calibrations():")
    result = storage.get_all_calibrations(uid)
    print(json.dumps(result, indent=2, default=str))
    
    # 2. Simuliraj remaining
    print("\n2. Simulacija JS 'remaining':")
    remaining = [cat for cat, info in result.items() if not info.get("calibrated")]
    print(f"   remaining = {remaining}")
    
    if not remaining:
        print(f"   ⚠️  PRAZNO! Zato nema gumba.")
    
    # 3. Provjeri direktno u bazi
    print("\n3. Direktno iz baze:")
    rows = conn.execute(
        "SELECT * FROM calibration_log WHERE user_id = ? ORDER BY id",
        (uid,)
    ).fetchall()
    
    if not rows:
        print("   ❌ NEMA zapisa!")
    else:
        for r in rows:
            status = "✅ GOTOVA" if r["is_calibrated"] else "⏳ AKTIVNA"
            print(f"   ID {r['id']}: {r['category_slug']} | Level {r['current_level']} | starting={r['starting_level']} | {status}")

    # 4. get_calibration za svaku
    print("\n4. get_calibration za svaku kategoriju:")
    for cat in ["sequences", "analogies", "matrices"]:
        cal = storage.get_calibration(uid, cat)
        if cal:
            print(f"   {cat}: Level {cal['current_level']}, calibrated={cal['is_calibrated']}")
        else:
            print(f"   {cat}: NEMA (neće se pojaviti u remaining ni u get_all_calibrations!)")
    
    conn.close()
    
    # ==========================================
    # POPRAVAK: get_all_calibrations mora vraćati sve kategorije
    # ==========================================
    print("\n" + "=" * 70)
    print("🔧 POPRAVAK get_all_calibrations")
    print("=" * 70)
    
    storage_path = Path("storage.py")
    storage_src = storage_path.read_text(encoding="utf-8")
    
    # Provjeri vraća li funkcija sve kategorije
    if "get_all_calibrations" in storage_src:
        # Nađi funkciju
        import re
        pattern = r'def get_all_calibrations\(user_id\):.*?(?=def |\Z)'
        match = re.search(pattern, storage_src, re.DOTALL)
        
        if match:
            current_func = match.group(0)
            print("\n📋 TRENUTNA FUNKCIJA:")
            print(current_func[:500])
            
            # Nova verzija - uvijek vraća sve 3 kategorije
            new_func = '''def get_all_calibrations(user_id):
    """Vraca dict SVIH kategorija -> {level, calibrated, starting_level}.
    Ako kategorija nema kalibraciju, vraća level=None, calibrated=False."""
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
                result[cat] = {
                    "level": None,
                    "calibrated": False,
                    "starting_level": None,
                }
    return result

'''
            
            if current_func != new_func:
                storage_src = storage_src[:match.start()] + new_func + storage_src[match.end():]
                storage_path.write_text(storage_src, encoding="utf-8")
                print("\n✅ storage.py: get_all_calibrations popravljen (uvijek vraća sve 3 kategorije)")

if __name__ == "__main__":
    from pathlib import Path
    debug()