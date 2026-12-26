# PALLAS – Deploy na produkciju (HTTPS)

Cilj: javni HTTPS URL (produkcija: `https://pallasiq.com`) na kojem aplikacija radi s
gunicornom, trajnom SQLite bazom i ispunjenim uvjetima za Google Play (privatnost, brisanje računa).

## 0. Što je već pripremljeno u repou

| Datoteka | Čemu služi |
|---|---|
| `Procfile` | start naredba za gunicorn (Render/Railway/Heroku) |
| `render.yaml` | Render Blueprint (web + disk + env varijable) |
| `.env.example` | popis svih env varijabli |
| `.python-version` | Python 3.12.8 za hosting |
| `data/question_bank_seed.json` | 1633 pitanja – pri prvom pokretanju se sama učitaju u praznu bazu |
| `api.py` rute `/privacy`, `/account`, `/api/account/delete`, `/.well-known/assetlinks.json` | uvjeti za Play + TWA |
| `android/twa-manifest.json` | Bubblewrap manifest za Play aplikaciju |
| `docs/play-listing.md`, `docs/play-data-safety.md` | tekstovi i Data Safety obrazac |

Aplikacija na startu (`api.py`) sama napravi tablice i napuni `question_bank` ako je baza prazna
(`storage.seed_question_bank()`), pa **nije potrebno ručno migrirati bazu**.

**Javna landing stranica:** neprijavljeni posjetitelji na `/` vide marketinšku stranicu
(hero, kako radi, 5 kategorija, screenshotovi, FAQ, CTA na `/register`) s meta/OG tagovima,
JSON-LD podacima i OG slikom `/static/og-image.jpg` (1200×630). Tu su i `/robots.txt`
i `/sitemap.xml` (uključuje `/practice` i 4 SEO stranice s primjer-pitanjima:
`/practice/matrix-reasoning`, `/practice/number-sequences`, `/practice/verbal-analogies`,
`/practice/processing-speed`). Ako je domena poznata, možeš postaviti env `SITE_URL` (npr.
`https://pallasiq.com`); bez njega se koristi domena iz zahtjeva (iza ProxyFixa je
to ionako `https://pallasiq.com`).

**Dijeljenje rezultata:** gumb „Share my result“ na ekranu rezultata stvara javni link
`/r/<token>` (tablica `iq_tests.share_token`; stranica prikazuje IQ, bodove, datum i
točnost po kategorijama — bez e-maila). „Rate PALLAS“ i „Get PALLAS on Google Play“
prikazuju se samo kad je postavljen env `PLAY_STORE_URL` (npr.
`https://play.google.com/store/apps/details?id=com.vterzic.pallas`); dok je prazan, nema
Play linkova (aplikacija još nije objavljena).

**Praćenje / marketing:** anonimne posjete landingu bilježe se u `landing_views` (bez
kolačića: `utm_source` ili domena preporuke). Izvještaj: `tools/funnel_report.py`
(lokalno `.\.venv\Scripts\python.exe tools\funnel_report.py --days 14`, na Renderu
`DB_PATH=/var/data/pallas.db python tools/funnel_report.py`). Cijeli marketinški plan,
UTM konvencija i tumačenje brojki su u `docs/marketing.md`.

**Admin dashboard (`/admin`):** pregledni dashboard u pregledniku — KPI kartice, funnel
(posjete → registracije → test → D1), dnevna tablica i graf, izvori posjeta, Pro planovi i
interes te procjena troškova (Render + domena + DeepSeek iz stvarne aktivnosti) i
pokrivenost/potencijalni MRR. Pristup imaju samo prijavljeni korisnici čiji je e-mail u
`ADMIN_EMAILS` (zarezom odvojeni popis); bez te varijable dashboard vraća 404. JSON verzija:
`/api/admin/stats?days=14`. Cijene/fiksni troškovi za procjenu: `RENDER_MONTHLY_USD`,
`DOMAIN_YEARLY_EUR`, `USD_EUR`, `DEEPSEEK_*_USD`, `PRO_PRICE_EUR`.

**Migracije baze:** `init_db()` na startu automatski dodaje nove tablice i stupce
(`share_token`, `landing_views`, ranije `test_runs`, `user_seen_tasks`, `level_mastery`,
`user_answers_json`, `zadaci.grid_json`/`why_wrong_json`/`derivation` i dr.) pa postojeći
deploy ne treba ručnu intervenciju.

## 1. Render.com (preporučeno, najmanje posla)

**Regija:** `render.yaml` postavlja `region: frankfurt` (EU) – bitno za GDPR i latenciju.
**Cijena:** `plan: starter` (~7 $/mj) + 1 GB diska (~0,25 $/mj) = **fiksno ~8 $/mj i ne raste s brojem korisnika** (Render samo naplaćuje prekoračenje bandwidtha iznad 100 GB/mj i veći disk ako zatreba).

1. Repozitorij `github.com/vterzic2001-tech/pallas` mora sadržavati ove izmjene:
   ```powershell
   cd C:\dev\universal-agent\builds\pallas
   git add -A
   git commit -m "Production readiness: server-side test, seed bank, privacy, TWA"
   git push
   ```
   (prije commita provjeri `git status` – u repou su i ranije necommitane izmjene).
2. Render → **New → Blueprint** → odaberi repo → Render pročita `render.yaml`.
3. Popuni varijable koje traži (`sync: false`):
   - `DEEPSEEK_API_KEY` – tvoj ključ,
   - `CONTACT_EMAIL` – e-mail za privatnost/brisanje računa (npr. tvoja adresa).
   `SECRET_KEY` Render generira sam.
4. **Disk / trajnost baze:** `render.yaml` koristi `plan: starter`, regiju `frankfurt` i 1 GB
   diska na `/var/data`. Na **free** planu Render ne podržava disk: baza je efemerna i briše
   se pri svakom restartu/deployu (free je samo za demo). Ako želiš prvo besplatni demo bez
   diska, obriši blok `disk:` i `plan: starter` iz `render.yaml` i u `DB_PATH` stavi
   `/tmp/pallas.db` (sve se resetira na restart).
   - Diskovi rade samo s **jednom instancijom** – ostavi 1 instancu; gunicorn ionako ima
     `--workers 1 --threads 4`.
   - **Kapacitet Startera:** 0,5 CPU / 512 MB RAM. Flask + SQLite + AI pozivi (čekanje na
     DeepSeek je I/O, ne CPU) podnose stotine aktivnih korisnika dnevno; ako chat postane
     sporiji, u startCommand povećaj `--threads 8` prije nego dižeš plan.
   - **1 GB diska:** korisnik sa ~100 pokušaja troši ~0,1 MB u SQLiteu, pa 1 GB pokriva
     tisuće korisnika; prije punjenja povećaj `sizeGB` (0,25 $/GB) ili prijeđi na Postgres.
   - **Backup:** povremeno preuzmi kopiju `/var/data/pallas.db` (Render Shell npr.
     `cat /var/data/pallas.db > /tmp/backup.db` pa preuzmi, ili periodično lokalno) – disk
     nije zamjena za backup.
5. Deploy → otvori `https://<ime>.onrender.com/health` → mora vratiti `{"status":"ok"}`.
6. U Render → Environment provjeri da su postavljeni: `SESSION_COOKIE_SECURE=1`, `TRUST_PROXY=1`,
   `DB_PATH=/var/data/pallas.db`, `FLASK_DEBUG=0`. Dodatno za javni rad: `SITE_URL` (kad imas
   domenu, npr. `https://pallasiq.com`), `ADMIN_EMAILS` (za `/admin`), `CONTACT_EMAIL`,
   `DEEPSEEK_API_KEY`. `PLAY_STORE_URL`, `BILLING_ENABLED` i AdSense varijable ostaju
   nepostavljene do Play launcha / naplate (vidi `docs/prelaunch.md`).
7. Produkcijska domena je `pallasiq.com` (Cloudflare) — TWA manifest je već na njoj.

### Custom domena (opcionalno, preporučeno za brend)

1. Render → Settings → Custom Domains → dodaj `pallasiq.com` i `www.pallasiq.com`, pa u
   Cloudflare → Websites → pallasiq.com → DNS upiši zapise koje Render pokaže (Proxy: DNS only);
   HTTPS certifikat Render izdaje automatski.
2. Ažuriraj novu domenu gdje se pojavljuje:
   - `android/twa-manifest.json` (`host`, `iconUrl`, `maskableIconUrl`, `webManifestUrl`,
     `fullScopeUrl`) – prije `bubblewrap build`,
   - `docs/play-listing.md` (Privacy i Account deletion URL).
3. `/.well-known/assetlinks.json` radi na novoj domeni bez izmjena jer ga servira ista
   aplikacija (samo upiši fingerprint u `ANDROID_ASSETLINKS` na Renderu).
4. Ako već imaš objavljen TWA na Playu s `onrender.com` domenom, promjena domene znači novi
   build i novi upload (`versionCode` +1). Zato je lakše odlučiti o domeni **prije** prvog uploada.

### Provjera nakon deploya

```powershell
curl https://pallasiq.com/health
curl https://pallasiq.com/static/manifest.json
curl https://pallasiq.com/privacy           # 200, politika privatnosti
curl https://pallasiq.com/login             # 200
# registriraj probni račun, odradi Quick test, provjeri da se rezultat pojavi u Progress
```

## 2. Alternative za hosting

- **Fly.io** – `fly launch` + `fly volumes create` → volume mount npr. `/data`, `DB_PATH=/data/pallas.db`.
  Start: `gunicorn api:app --bind 0.0.0.0:8080 --workers 1 --threads 4 --timeout 120` (Fly traži port 8080).
- **Railway** – repo + `Procfile`, dodaj Volume i varijable, `DB_PATH` na mountanu putanju.
- **VPS (npr. Hetzner/DigitalOcean)** – gunicorn iza nginx/Caddy (HTTPS), systemd servis,
  `DB_PATH=/var/lib/pallas/pallas.db`, `SESSION_COOKIE_SECURE=1`, `TRUST_PROXY=1`.

Za sve opcije vrijede iste env varijable iz `.env.example`. **Ne** pokreći `debug=True`
(`FLASK_DEBUG=0`) niti dijeli `.env`.

### Zašto jedan gunicorn worker

SQLite trpi jedan pisac; `--workers 1 --threads 4` izbjegava `database is locked` greške.
Ako broj korisnika naraste, prijeđi na Postgres.

## 3. Google Play (TWA)

Slijedi `android/README.md`:
1. zamijeni domenu u `android/twa-manifest.json`,
2. `bubblewrap init` + `bubblewrap build` → `.aab`,
3. SHA-256 fingerprint → `ANDROID_ASSETLINKS` env (ili `static/assetlinks.json`),
4. provjeri `https://pallasiq.com/.well-known/assetlinks.json`,
5. Play Console: upload `.aab`, politika privatnosti `https://pallasiq.com/privacy`,
   brisanje računa `https://pallasiq.com/account` (+ kontakt e-mail), Data Safety prema
   `docs/play-data-safety.md`, tekstovi iz `docs/play-listing.md`.

## 4. Frontend assete (bez CDN-a)

Aplikacija više ne učitava Tailwind, Alpine ni font s CDN-a – sve je lokalno u `static/vendor/`:

| Datoteka | Čemu služi |
|---|---|
| `static/vendor/tailwind.css` | kompajlirani Tailwind (minificirano) |
| `static/vendor/alpine.min.js` | Alpine.js 3.14.9 |
| `static/vendor/nunito.css` + `fonts/*.woff2` | Nunito font (latin + latin-ext) |
| `tailwind.config.js`, `static/vendor/tailwind.src.css` | izvor za rebuild |

Ako mijenjaš klase u `templates/*.html`, ponovno kompajliraj CSS:

```powershell
npx.cmd --yes tailwindcss@3.4.17 -c tailwind.config.js -i static/vendor/tailwind.src.css -o static/vendor/tailwind.css --minify
```

Service worker se registrira u `index.html` i servira s korijena (`/service-worker.js`),
pa PWA/TWA radi i s prekidima mreže za prethodno učitane stranice.

## 5. Poznato ograničenje prije javnog lansiranja

- AI objašnjenja i coach chat zovu DeepSeek – bez `DEEPSEEK_API_KEY` aplikacija radi, ali
  objašnjenja za sekvence/asocijacije vraćaju kratku poruku o nedostupnosti.
- `question_bank` na svježoj bazi ima 1633 pitanja iz seeda; za nove zadatke izvan banke
  treba DeepSeek ključ.