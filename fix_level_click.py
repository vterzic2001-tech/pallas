from pathlib import Path
import re

html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔍 DIJAGNOSTIKA - CHOOSE LEVEL KLIK")
print("=" * 70)

# 1. Provjeri postoji li HTML za level gumbe
has_level_grid = 'setupLevel = i' in html or 'startFromLevel' in html
print(f"\n1. HTML level gumbi:")
print(f"   {'✅' if has_level_grid else '❌'} setupLevel/startFromLevel u HTML-u")

# 2. Provjeri postoji li startFromLevel funkcija
has_func = 'startFromLevel()' in html
print(f"\n2. startFromLevel() funkcija:")
print(f"   {'✅' if has_func else '❌'} {'postoji' if has_func else 'NEDOSTAJE'}")

# 3. Provjeri setupLevel state
has_state = 'setupLevel:' in html
print(f"\n3. setupLevel state:")
print(f"   {'✅' if has_state else '❌'} {'postoji' if has_state else 'NEDOSTAJE'}")

# 4. Pronađi točan @click u HTML-u
print(f"\n4. @click na level gumbima:")
click_pattern = r'@click="([^"]*(?:setupLevel|startFromLevel)[^"]*)"'
clicks = re.findall(click_pattern, html)
if clicks:
    for c in clicks:
        print(f"   ✅ @click=\"{c}\"")
else:
    print(f"   ❌ Nema @click sa setupLevel/startFromLevel")

# 5. Provjeri gdje je kraj pallasApp objekta
func_start = html.find('function pallasApp()')
if func_start != -1:
    return_idx = html.find('return {', func_start)
    if return_idx != -1:
        # Pronađi kraj objekta
        depth = 0
        pos = return_idx + 8
        while pos < len(html):
            if html[pos] == '{':
                depth += 1
            elif html[pos] == '}':
                if depth == 0:
                    obj_end = pos
                    break
                depth -= 1
            pos += 1
        
        if 'obj_end' in dir():
            obj_content = html[return_idx:obj_end]
            has_func_in_obj = 'startFromLevel()' in obj_content
            print(f"\n5. startFromLevel unutar pallasApp objekta:")
            print(f"   {'✅' if has_func_in_obj else '❌'} {'DA' if has_func_in_obj else 'NE (funkcija je izvan objekta ili nedostaje)'}")

print("\n" + "=" * 70)
print("🔧 POPRAVAK")
print("=" * 70)

fixed = False

# 1. Dodaj setupLevel state ako nedostaje
if not has_state:
    for anchor in ["manualDifficulty: null,", "showChat: false,", "view: 'welcome',"]:
        if anchor in html:
            html = html.replace(anchor, anchor + "\n        setupLevel: 3,", 1)
            print(f"✅ Dodan setupLevel state nakon '{anchor}'")
            fixed = True
            break

# 2. Dodaj startFromLevel funkciju ako nedostaje
if not has_func:
    method = '''        startFromLevel() {
            console.log('startFromLevel clicked, level =', this.setupLevel);
            this.category = 'sequences';
            this.manualDifficulty = this.setupLevel;
            this.mode = 'practice';
            this.view = 'train';
            this.nextTask();
        },

'''
    # Pronađi prvo mjesto gdje možemo ubaciti
    inserted = False
    for marker in ["        optionClass(i) {", "        getAverageLevel() {", "        async nextTask() {", "        async selectCategory(slug) {"]:
        if marker in html:
            html = html.replace(marker, method + marker, 1)
            print(f"✅ Dodan startFromLevel() prije '{marker.strip()}'")
            fixed = True
            inserted = True
            break
    
    if not inserted:
        # Fallback: ubaci prije zatvaranja objekta
        # Pronađi zadnju metodu unutar objekta
        last_method_end = html.rfind("        },\n    };")
        if last_method_end != -1:
            html = html[:last_method_end] + method + html[last_method_end:]
            print(f"✅ Dodan startFromLevel() na kraj objekta (fallback)")
            fixed = True
        else:
            print(f"❌ Nisam mogao pronaći mjesto za ubacivanje!")
else:
    print(f"ℹ️  startFromLevel() već postoji")

# 3. Provjeri da @click ima startFromLevel
if 'setupLevel = i' in html and 'startFromLevel' not in html.split('setupLevel = i')[1][:50]:
    # Zamijeni @click
    old_click = '@click="setupLevel = i"'
    new_click = '@click="setupLevel = i; startFromLevel()"'
    if old_click in html:
        html = html.replace(old_click, new_click)
        print(f"✅ @click sada poziva startFromLevel()")
        fixed = True
    else:
        # Probaj drugu varijantu
        old_click2 = '@click="setupLevel = i; startFromLevel();"'
        if old_click2 in html:
            print(f"ℹ️  @click već ima startFromLevel()")
        else:
            print(f"⚠️  Nisam pronašao @click=\"setupLevel = i\"")

if fixed:
    html_path.write_text(html, encoding="utf-8")
    print("\n" + "=" * 70)
    print("✅ POPRAVAK PRIMIJENJEN")
    print("=" * 70)
    print("\n🚀 Restartaj Flask:")
    print("   taskkill /F /IM python.exe")
    print("   .venv\\Scripts\\activate")
    print("   python api.py")
    print("\n🧪 Testiraj:")
    print("   1. Otvori http://localhost:5000")
    print("   2. Klikni 'Custom Practice'")
    print("   3. Klikni bilo koji level (npr. 5)")
    print("   4. Vježba bi trebala početi s Levelom 5")
    print("\n🔍 Ako i dalje ne radi:")
    print("   Otvori F12 → Console i javi mi greške!")
else:
    print("\n⚠️  Ništa nije popravljeno - provjeri output gore")