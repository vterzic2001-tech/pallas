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
script_content = script[8:-9]  # bez <script> i </script>

print(f"\n📏 Duljina JS-a: {len(script_content)} znakova")

# 1. Provjeri balans zagrada
open_braces = script_content.count('{')
close_braces = script_content.count('}')
open_parens = script_content.count('(')
close_parens = script_content.count(')')
open_brackets = script_content.count('[')
close_brackets = script_content.count(']')

print(f"\n📊 Balans:")
print(f"   {{ }}: {open_braces} / {close_braces} {'✅' if open_braces == close_braces else '❌'}")
print(f"   ( ): {open_parens} / {close_parens} {'✅' if open_parens == close_parens else '❌'}")
print(f"   [ ]: {open_brackets} / {close_brackets} {'✅' if open_brackets == close_brackets else '❌'}")

# 2. Provjeri ključne elemente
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
]

for name, marker in checks:
    found = marker in script_content
    print(f"   {'✅' if found else '❌'} {name}")

# 3. Provjeri ima li dvostrukih zareza ili nedostajućih zareza
print(f"\n🔍 Provjera zareza između metoda:")
# Tražimo `},` između metoda
method_pattern = r'        (\w+)\([^)]*\) \{'
methods = re.findall(method_pattern, script_content)
print(f"   Pronađeno metoda: {len(methods)}")
print(f"   {methods[:10]}...")

# 4. Provjeri ima li `},` na kraju svake async metode
# Ovo je heuristika
lines = script_content.split('\n')
suspicious = []
for i, line in enumerate(lines):
    stripped = line.strip()
    # Ako linija počinje s async ili imenom metode
    if re.match(r'^(async\s+)?\w+\([^)]*\)\s*\{', stripped):
        # Provjeri ima li prethodna metoda zatvaranje `},`
        # (preskačemo, previše kompleksno)

# 5. Provjeri je li `return {` i `};` balansiran
return_count = script_content.count('return {')
print(f"\n🔍 'return {{' count: {return_count}")

# 6. Provjeri ima li očiglednih grešaka
print(f"\n🚨 Očigledne greške:")
if ',,,,' in script_content:
    print("   ❌ Pronađen ', , , ,' - mogući dupli zarezi!")
if 'return { {' in script_content:
    print("   ❌ Pronađen 'return { {' - mogući nested return!")
if script_content.count('function pallasApp') > 1:
    print("   ❌ VIŠE 'function pallasApp' - duplikat!")

# 7. Ispiši prvih i zadnjih 500 znakova
print(f"\n📝 PRVIH 500 znakova:")
print(script_content[:500])
print(f"\n...\n")
print(f"📝 ZADNJIH 500 znakova:")
print(script_content[-500:])

# 8. Provjeri ima li `view === 'welcome'` i `view === 'dashboard'` u HTML-u
print(f"\n🔍 HTML x-show uvjeti:")
views = ['welcome', 'dashboard', 'practice_setup', 'train']
for v in views:
    count = html.count(f"view === '{v}'")
    print(f"   view === '{v}': {count}x")

# 9. Provjeri je li `view: 'welcome'` u JS-u
print(f"\n🔍 JS view state:")
if "view: 'welcome'" in script_content:
    print("   ✅ view: 'welcome' u JS-u")
elif "view: 'dashboard'" in script_content:
    print("   ✅ view: 'dashboard' u JS-u")
else:
    print("   ❌ Nema view state! (možda je problem)")

# 10. Provjeri ima li `x-data="pallasApp()"` u HTML-u
if 'x-data="pallasApp()"' in html:
    print(f"\n✅ x-data='pallasApp()' postoji u HTML-u")
else:
    print(f"\n❌ x-data='pallasApp()' NEDOSTAJE!")

print("\n" + "=" * 70)
print("📋 SAŽETAK")
print("=" * 70)
print("\nAko su svi balansi ✅, ali stranica je prazna:")
print("   → Problem je u HTML strukturi (nedostaje </div> ili slično)")
print("   → Ili u Alpine.js inicijalizaciji (x-init)")
print("\nAko neki balans nije ✅:")
print("   → Problem je u JS sintaksi")