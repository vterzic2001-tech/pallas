# Play Store screenshotovi (1080×2400 JPEG)

Gotove slike za Play Console: `01-iq-test-start.jpg` … `08-progress.jpg` u ovoj mapi.

| # | Datoteka | Natpis | Što prikazuje |
|---|---|---|---|
| 1 | `01-iq-test-start.jpg` | Discover your IQ in 15 minutes | odabir Quick / Full testa |
| 2 | `02-dashboard.jpg` | 5 skills. One adaptive trainer. | početni ekran s trenutnim nivoima |
| 3 | `03-test-question.jpg` | Questions that adapt to you | pitanje iz matrice tijekom testa (Q 3/15, Level 4) |
| 4 | `04-test-result.jpg` | Get your estimated IQ | rezultat testa (126, 78/105) |
| 5 | `05-practice-explained.jpg` | Every answer, explained | The Rule + objašnjenje odgovora |
| 6 | `06-ai-coach.jpg` | Ask the AI Coach why | pravi AI Coach razgovor |
| 7 | `07-memory-study.jpg` | Train memory and speed | radna memorija (study faza) |
| 8 | `08-progress.jpg` | Track every level, 1 to 10 | Progress tab (Tested IQ, točnost po kategorijama) |

Slike su 1080×2400 (9:20), 24-bitni JPEG bez prozirnosti — zadovoljavaju Play uvjete
(min 320 px, omjer između 9:16 i 16:9).

## Kako su napravljene / kako ih obnoviti

- `src/` – sirovi ekrani (1080×2400 PNG) snimljeni iz žive aplikacije preko Edge headless (playwright-core).
- `build/` – HTML predlošci s natpisima (uredi tekst u `tools/compose.js` pa ponovi korak 3).
- `tools/seed_demo.py` – kopija baze + demo korisnik `you@example.com` / `lozinka123` s realnom poviješću (neutralan e-mail na screenshotovima).
- `tools/capture.js` – vozi aplikaciju (login → test → practice → chat → memory → progress) i snima `src/*.png`.
- `tools/compose.js` – slaže natpise, okvir telefona i pozadinu u finalne `*.jpg`.

```powershell
# iz korijena projekta (treba npm install playwright-core@1.49.1 u folderu s tools ili globalno)
python store/screenshots/tools/seed_demo.py
node store/screenshots/tools/capture.js
node store/screenshots/tools/compose.js
```

Napomene:
- `seed_demo.py` pokreći s venv Pythonom (`cron` .venv\Scripts\python.exe) jer koristi `werkzeug` iz projekta.
- `capture.js` i `compose.js` imaju apsolutnu putanju `PALLAS = 'C:/dev/universal-agent/builds/pallas'` – promijeni po potrebi.
- Screenshot 06 šalje jedan pravi upit AI Coachu (DeepSeek) ako je ključ postavljen; bez ključa automatski pokaže panel s predloženim pitanjima.
- Demo baza je kopija u `%TEMP%\pallas_play_shots\` – prava `output/pallas.db` se ne dira.
