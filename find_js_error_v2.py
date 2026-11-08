from pathlib import Path
import re

html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔍 ANALIZA JS GREŠKE")
print("=" * 70)

# Pronađi <script> blok s pallasApp
script_match = re.search(r'<script>\s*function pallasApp\(\).*?</script>', html, re.DOTALL)

if not script_match:
    print("❌ Nema <script> s pallasApp!")
    exit(1)

script = script_match.group(0)
script_content = script[8:-9]

print(f"\n📏 Duljina JS-a: {len(script_content)} znakova")

# 1. Balans zagrada
open_braces = script_content.count('{')
close_braces = script_content.count('}')
open_parens = script_content.count('(')
close_parens = script_content.count(')')
open_brackets = script_content.count('[')
close_brackets = script_content.count(']')

print(f"\n📊 Balans:")
print(f"   {{ }}: {open_braces} / {close_braces} {'✅' if open_braces == close_braces else '❌ RAZLIKA ' + str(open_braces - close_braces)}")
print(f"   ( ): {open_parens} / {close_parens} {'✅' if open_parens == close_parens else '❌ RAZLIKA ' + str(open_parens - close_parens)}")
print(f"   [ ]: {open_brackets} / {close_brackets} {'✅' if open_brackets == close_brackets else '❌ RAZLIKA ' + str(open_brackets - close_brackets)}")

# 2. Ključni elementi
print(f"\n📋 Ključni elementi:")
checks = [
    ("startFromLevel()", "startFromLevel()"),
    ("startCustomPractice()", "startCustomPractice()"),
    ("setupLevel:", "setupLevel:"),
    ("setupCategory:", "setupCategory:"),
    ("openChat()", "openChat()"),
    ("sendChat(", "sendChat("),
    ("fetchTestDetails(", "fetchTestDetails("),
    ("renderShape(", "renderShape("),
    ("init()", "init()"),
    ("refreshProgress()", "refreshProgress()"),
    ("startSuggestedPractice()", "startSuggestedPractice()"),
]

for name, marker in checks:
    found = marker in script_content
    print(f"   {'✅' if found else '❌'} {name}")

# 3. Broj metoda
method_pattern = r'        (\w+)\([^)]*\) \{'
methods = re.findall(method_pattern, script_content)
print(f"\n🔢 Pronađeno metoda: {len(methods)}")
print(f"   {methods}")

# 4. Očigledne greške
print(f"\n🚨 Očigledne greške:")
issues = []
if ',,,,' in script_content:
    issues.append("❌ Dupli zarezi ',,,,'")
if 'function pallasApp' in script_content and script_content.count('function pallasApp') > 1:
    issues.append("❌ Više 'function pallasApp' - duplikat!")
if 'return { {' in script_content:
    issues.append("❌ 'return { {' - nested return")
# Provjeri ima li `},` na kraju svake metode - heuristika
if '},        ' in script_content:
    issues.append("⚠️  Čudni razmaci između metoda")

if issues:
    for i in issues:
        print(f"   {i}")
else:
    print("   ✅ Nema očiglednih grešaka")

# 5. Provjeri x-data
print(f"\n🔍 Alpine provjere:")
if 'x-data="pallasApp()"' in html:
    print("   ✅ x-data='pallasApp()' postoji")
else:
    print("   ❌ x-data='pallasApp()' NEDOSTAJE!")

if 'x-init="init()"' in html:
    print("   ✅ x-init='init()' postoji")
else:
    print("   ❌ x-init='init()' NEDOSTAJE!")

# 6. Provjeri view state
print(f"\n🔍 View state u JS-u:")
for v in ['welcome', 'dashboard', 'train']:
    if f"view: '{v}'" in script_content:
        print(f"   ✅ view: '{v}'")
        break
else:
    print("   ❌ Nema view state!")

# 7. Provjeri HTML x-show
print(f"\n🔍 HTML x-show uvjeti:")
for v in ['welcome', 'dashboard', 'practice_setup', 'train']:
    count = html.count(f"view === '{v}'")
    print(f"   view === '{v}': {count}x")

# 8. Ispiši strukturu - prvih i zadnjih 800 znakova
print(f"\n📝 PRVIH 800 znakova JS-a:")
print("─" * 70)
print(script_content[:800])
print("─" * 70)

print(f"\n📝 ZADNJIH 800 znakova JS-a:")
print("─" * 70)
print(script_content[-800:])
print("─" * 70)

# 9. Provjeri je li "return {" i njegov kraj balansiran
print(f"\n🔍 Provjera return {{ ... }}:")
return_pos = script_content.find('return {')
if return_pos != -1:
    # Broji zagrade od return {
    depth = 0
    for i in range(return_pos + 8, len(script_content)):
        if script_content[i] == '{':
            depth += 1
        elif script_content[i] == '}':
            if depth == 0:
                print(f"   return {{ završava na poziciji {i} (od {return_pos})")
                print(f"   Duljina objekta: {i - return_pos} znakova")
                # Provjeri je li to kraj prije '};' ili '}'
                after = script_content[i:i+20]
                print(f"   Nakon: {repr(after)}")
                break
            depth -= 1
else:
    print("   ❌ Nema return {!")

print("\n" + "=" * 70)
print("📋 SAŽETAK")
print("=" * 70)
print("\nAko su zagrade ✅, ali stranica prazna:")
print("   → Otvori F12 → Console, javi mi crvenu grešku")
print("\nAko zagrade nisu balansirane:")
print("   → Problem je u JS sintaksi (nedostaje } ili ))")