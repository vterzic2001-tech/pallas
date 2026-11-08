from pathlib import Path
import re

html_path = Path("templates/index.html")
html = html_path.read_text(encoding="utf-8")

print("=" * 70)
print("🔧 POPRAVAK JS STRUKTURE")
print("=" * 70)

# Točan pattern koji treba zamijeniti
old_block = '''        async startSuggestedPractice() {
            let weak = this.getWeakestCategory();
            this.category = weak.slug; this.mode = 'practice'; this.view = 'train';
            this.manualDifficulty = weak.level;
            await this.nextTask();
        }
    }
        startFromLevel() {
            this.category = 'sequences';
            this.manualDifficulty = this.setupLevel;
            this.mode = 'practice';
            this.view = 'train';
            this.nextTask();
        };
}'''

new_block = '''        async startSuggestedPractice() {
            let weak = this.getWeakestCategory();
            this.category = weak.slug; this.mode = 'practice'; this.view = 'train';
            this.manualDifficulty = weak.level;
            await this.nextTask();
        },

        startFromLevel() {
            this.category = 'sequences';
            this.manualDifficulty = this.setupLevel;
            this.mode = 'practice';
            this.view = 'train';
            this.nextTask();
        }
    };
}'''

if old_block in html:
    html = html.replace(old_block, new_block)
    html_path.write_text(html, encoding="utf-8")
    print("✅ JS struktura popravljena!")
    print("\n   startFromLevel() je sada UNUTAR return { ... } objekta")
else:
    print("⚠️  Nisam pronašao točan pattern.")
    print("\n🔍 Provjeravam alternativne varijante...")
    
    # Pokušaj s manje strogim regexom
    # Pronađi zadnjih 1500 znakova
    script_match = re.search(r'<script>\s*function pallasApp\(\).*?</script>', html, re.DOTALL)
    if script_match:
        script = script_match.group(0)
        last_part = script[-1500:]
        
        # Regex: startSuggestedPractice završava s }, a startFromLevel je van objekta
        pattern = r'(\s*async startSuggestedPractice\(\) \{.*?\n        \})\s*\n    \}\s*\n(\s*startFromLevel\(\) \{.*?\n        \});?\s*\n\}'
        
        match = re.search(pattern, script, re.DOTALL)
        if match:
            print("\n✅ Pronašao alternativni pattern")
            
            suggested_part = match.group(1)
            startfrom_part = match.group(2)
            
            replacement = f"{suggested_part}\n,\n\n        {startfrom_part.strip().rstrip(';')}\n    }};\n}}"
            
            new_script = script[:match.start()] + replacement + script[match.end():]
            new_html = html.replace(script, new_script)
            html_path.write_text(new_html, encoding="utf-8")
            print("✅ Popravljeno s regexom!")
        else:
            print("\n❌ Nisam mogao pronaći pattern.")
            print("\n📝 Zadnjih 1500 znakova:")
            print(last_part)
    else:
        print("❌ Nema <script> s pallasApp!")

# Provjeri strukturu nakon popravka
html = html_path.read_text(encoding="utf-8")

script_match = re.search(r'<script>\s*function pallasApp\(\).*?</script>', html, re.DOTALL)
if script_match:
    script = script_match.group(0)
    
    # Provjeri balans
    open_b = script.count('{')
    close_b = script.count('}')
    print(f"\n📊 Zagrade nakon popravka: {open_b}/{close_b} {'✅' if open_b == close_b else '❌'}")
    
    # Provjeri da startFromLevel nije više izvan objekta
    # Tražimo '}\n    }' (kraj objekta) i 'startFromLevel' nakon toga
    end_obj_idx = script.find('    }\n')
    if end_obj_idx != -1:
        after_obj = script[end_obj_idx:end_obj_idx+200]
        if 'startFromLevel' in after_obj:
            print("❌ startFromLevel je još izvan objekta!")
        else:
            print("✅ startFromLevel više nije izvan objekta!")
    
    # Provjeri ima li valid JavaScript
    # Broji `return {` i `    };`
    return_count = script.count('return {')
    obj_end_count = script.count('    };')
    print(f"   'return {{' count: {return_count}")
    print(f"   '    }};' count: {obj_end_count}")

print("\n" + "=" * 70)
print("🚀 RESTARTAJ")
print("=" * 70)
print("\ntaskkill /F /IM python.exe")
print(".venv\\Scripts\\activate")
print("python api.py")
print("\nOtvori http://localhost:5000, pritisni Ctrl+Shift+R")