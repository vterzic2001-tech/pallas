from pathlib import Path
import re

html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔍 DIJAGNOSTIKA pallasApp OBJEKTA")
print("=" * 70)

# Pronađi pallasApp funkciju
func_start = html.find('function pallasApp()')
if func_start == -1:
    print("❌ function pallasApp() nije pronađena!")
    exit(1)

# Pronađi kraj pallasApp funkcije (matching brace)
func_open = html.find('{', func_start)
depth = 0
pos = func_open
func_end = None
while pos < len(html):
    if html[pos] == '{':
        depth += 1
    elif html[pos] == '}':
        depth -= 1
        if depth == 0:
            func_end = pos + 1
            break
    pos += 1

if func_end is None:
    print("❌ Nisam pronašao kraj pallasApp!")
    exit(1)

print(f"✅ pallasApp: {func_start} do {func_end} ({func_end - func_start} znakova)")

# Provjeri je li startFromLevel UNUTAR pallasApp
pallas_content = html[func_start:func_end]

if 'startFromLevel()' in pallas_content:
    print("\n⚠️  startFromLevel() JE unutar pallasApp - ali Alpine ga ne vidi")
    print("   To znači da je funkcija dodana na pogrešno mjesto unutar objekta")
    print("   (npr. između metoda bez zareza, ili nakon return a)")
    # Prikaži kontekst
    idx = pallas_content.find('startFromLevel()')
    print(f"\n   Kontekst oko startFromLevel:")
    print(pallas_content[max(0, idx-100):idx+300])
else:
    print("\n❌ startFromLevel() NIJE unutar pallasApp - dodajem...")

# Pronađi return { unutar pallasApp
return_idx = pallas_content.find('return {')
if return_idx == -1:
    print("❌ Nema return { unutar pallasApp!")
    exit(1)

print(f"✅ return {{ na poziciji: {func_start + return_idx}")

# Pronađi kraj objekta (matching brace za return {)
obj_open = pallas_content.find('{', return_idx)
depth = 0
pos = obj_open
obj_end = None
while pos < len(pallas_content):
    if pallas_content[pos] == '{':
        depth += 1
    elif pallas_content[pos] == '}':
        depth -= 1
        if depth == 0:
            obj_end = pos
            break
    pos += 1

if obj_end is None:
    print("❌ Nisam pronašao kraj objekta!")
    exit(1)

print(f"✅ Objekt: {func_start + return_idx} do {func_start + obj_end}")

# Provjeri je li startFromLevel unutar OBJEKTA
obj_content = pallas_content[return_idx:obj_end + 1]

if 'startFromLevel()' in obj_content:
    print("\n⚠️  startFromLevel JE unutar objekta")
    idx = obj_content.find('startFromLevel()')
    print(f"   Kontekst:")
    print(obj_content[max(0, idx-150):idx+300])
    
    # Ovo je čudno - funkcija postoji ali Alpine je ne vidi
    # Možda je unutar NESTED objekta ili STRINGA?
    print("\n🔍 Provjera - je li unutar nested objekta?")
    # Prikaži broj { prije startFromLevel
    before = obj_content[:idx]
    opens = before.count('{')
    closes = before.count('}')
    print(f"   { '}' * 0} Prije: {{ = {opens}, }} = {closes}")
    if opens > closes:
        print(f"   ⚠️  Moguće unutar nested objekta! (razlika {opens - closes})")
else:
    print("\n❌ startFromLevel NIJE unutar objekta - DODAJEM")
    
    # Provjeri setupLevel state
    if 'setupLevel:' not in obj_content:
        print("\n⚠️  setupLevel state nedostaje - dodajem")
        # Nađi prvi property (email: '',)
        state_anchor = obj_content.find("email: ''")
        if state_anchor != -1:
            # Ubaci nakon zareza
            comma_pos = obj_content.find(',', state_anchor)
            if comma_pos != -1:
                obj_content = obj_content[:comma_pos+1] + "\n        setupLevel: 3," + obj_content[comma_pos+1:]
                print("✅ setupLevel dodan")
    
    # Dodaj startFromLevel PRIJE zadnjeg } objekta
    new_method = '''
        startFromLevel() {
            this.category = 'sequences';
            this.manualDifficulty = this.setupLevel;
            this.mode = 'practice';
            this.view = 'train';
            this.nextTask();
        }'''
    
    # Ubaci prije zadnjeg }
    obj_content = obj_content[:obj_end] + new_method + obj_content[obj_end:]
    
    # Rebuild pallasApp
    pallas_content = pallas_content[:return_idx] + obj_content + pallas_content[obj_end + 1:]
    
    # Rebuild html
    html = html[:func_start] + pallas_content + html[func_end:]
    html_path.write_text(html, encoding="utf-8")
    
    print("\n✅ startFromLevel dodan u pallasApp objekt!")
    print(f"   Na poziciji: {func_start + obj_end}")

print("\n" + "=" * 70)
print("🔍 PROVJERA NAKON POPRAVKA")
print("=" * 70)

# Re-read html
html = html_path.read_text(encoding="utf-8")
func_start = html.find('function pallasApp()')
func_open = html.find('{', func_start)
depth = 0
pos = func_open
func_end = None
while pos < len(html):
    if html[pos] == '{':
        depth += 1
    elif html[pos] == '}':
        depth -= 1
        if depth == 0:
            func_end = pos + 1
            break
    pos += 1

pallas_content = html[func_start:func_end]

print(f"startFromLevel unutar pallasApp: {'✅ DA' if 'startFromLevel()' in pallas_content else '❌ NE'}")
print(f"setupLevel unutar pallasApp: {'✅ DA' if 'setupLevel:' in pallas_content else '❌ NE'}")

# Provjeri da nije izvan
html_bez_pallasa = html[:func_start] + html[func_end:]
print(f"startFromLevel IZVAN pallasApp: {'⚠️ DA (loše!)' if 'startFromLevel()' in html_bez_pallasa else '✅ NE'}")

print("\n" + "=" * 70)
print("🚀 RESTARTAJ")
print("=" * 70)
print("\ntaskkill /F /IM python.exe")
print(".venv\\Scripts\\activate")
print("python api.py")
print("\nOtvori http://localhost:5000, pritisni Ctrl+Shift+R")
print("Klikni 'Custom Practice' → klikni level → vježba bi trebala početi")