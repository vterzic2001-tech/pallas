# PALLAS – monetizacija: mjesečna pretplata (PALLAS Pro) + oglasi

Odabrani model: **besplatan osnovni dio (s dnevnim kvotama i oglasima) + mjesečna pretplata PALLAS Pro (bez limita i bez oglasa)**, naplata kroz Google Play Billing, oglasi kroz Google AdSense.

## 1. Što je besplatno, a što je Pro

| | Free | PALLAS Pro ({% raw %}`PRO_PRICE_EUR`{% endraw %}, default 2,99 €/mj) |
|---|---|---|
| IQ test | 1 Quick test dnevno (15 pitanja) | neograničeno, uključujući **Full test** (30 pitanja) |
| Praksa | 15 zadataka dnevno | neograničeno |
| AI Coach chat | 5 poruka dnevno | neograničeno |
| Objašnjenja svakog odgovora | ✓ | ✓ |
| Povijest i analitika | ✓ | ✓ |
| Oglasi | prikazuju se (ako je AdSense uključen) | **nema oglasa** |

Limiti se postavljaju env varijablama (bez redeploya koda): `FREE_PRACTICE_PER_DAY` (15), `FREE_CHAT_PER_DAY` (5), `FREE_TESTS_PER_DAY` (1), `PRO_PRICE_EUR` (2.99). Sve je vidljivo u `.env.example`.

**Prekidac naplate: `BILLING_ENABLED` (default `0`).** Dok je `0`, paywall je iskljucen: nema dnevnih limita, Full test je dostupan svima, a u aplikaciji se ne prikazuju Pro baneri, Pro modal, brojac poruka ni oglasni banner za free korisnike (nema smisla nuditi Pro koji se jos ne moze kupiti). `/pro` i dalje postoji kao stranica najave i skuplja `pro_interest`. Kad je Google Play Billing spojen, postavi `BILLING_ENABLED=1` na Renderu - sva ogranicenja i Pro poruke tada se automatski aktiviraju.

## 2. Kako je implementirano

**Baza (automatska migracija u `storage.init_db()`):**
- `users.plan` (`free`/`pro`), `users.pro_expires_at` (NULL = lifetime; istekla vrijednost automatski znači free),
- `daily_usage (user_id, day, metric, count)` — broji chat poruke po danu (UTC),
- `pro_interest (user_id, created_at)` — tko je kliknuo „Notify me when Pro launches",
- `entitlements (user_id, product, purchase_token, status, expires_at)` — pripremljeno za Play Billing (pohrana tokena kupnje).

**Gateovi u `api.py`** (vraćaju `403` s JSON-om `{error, message, plan}`):
- `daily_practice_limit` — `/api/task/new` i `/api/task/answer` (praksa; broji današnje redove u `pokusaji`),
- `daily_chat_limit` — `/api/task/chat` (broji uspješne odgovore u `daily_usage.metric='chat'`),
- `daily_test_limit` — `/api/test/start` (quick; broji današnje redove u `iq_tests`),
- `pro_required` — `/api/test/start` s `mode=full`.
Pro plan zaobilazi sve gateove (`_plan_blocked` vraća `None`).

**Rute:**
- `GET /api/plan` — `{plan, is_pro, pro_expires_at, limits, usage, pro_price_eur, play_url}` (frontend zove u `init()`),
- `POST /api/pro/interest` — bilježi zainteresiranost (idempotentno),
- `GET /pro` — javna cjenovna stranica (Free vs Pro, CTA, „Notify me" za prijavljene),
- `GET /ads.txt` — AdSense potvrda domene (samo kad je `ADSENSE_CLIENT` postavljen).

**UI (`templates/index.html`, `account.html`, `pro.html`):**
- u aplikaciji: `planInfo` iz `/api/plan`; PRO oznaka u headeru; kod limita modal „Today's free practice is done / Daily test limit reached / Full IQ Test is part of PALLAS Pro" s linkom na `/pro`; u chatu „X of Y free messages left today"; na ekranu rezultata Pro kartica; oglasni banner samo za free korisnike (kad je AdSense uključen),
- `Account` stranica: prikaz plana i današnje potrošnje, link na `/pro`, gumb „Notify me when Pro launches",
- `/pro`: cijena, tablica Free vs Pro, „Why go Pro", napomena o naplati kroz Google Play.

**Ručno upravljanje Pro planom** (`tools/pro_admin.py`):
```powershell
.\.venv\Scripts\python.exe tools\pro_admin.py --email korisnik@example.com --days 30
.\.venv\Scripts\python.exe tools\pro_admin.py --email korisnik@example.com --lifetime
.\.venv\Scripts\python.exe tools\pro_admin.py --email korisnik@example.com --revoke
.\.venv\Scripts\python.exe tools\pro_admin.py --list
# na Renderu: DB_PATH=/var/data/pallas.db python tools/pro_admin.py --list
```
Koristi se za testiranje, nagrade (npr. prvim korisnicima / influencerima) i support.

## 3. Google Play Billing – kad krene naplata

1. **Play Console → Monetize → Subscriptions**: kreiraj pretplatu `pallas_pro_monthly` s base planom (auto-renewing, monthly, cijena npr. €2.99; Google sam prilagođava lokalne cijene).
2. **TWA build**: uključi Play Billing u Bubblewrap/TWA buildu (Trusted Web Activity podržava Digital Goods API kad je billing omogućen).
3. **Frontend (web)** — tok kupnje:
 ```js
 const service = await window.getDigitalGoodsService('https://play.google.com/billing');
 const details = await service.getDetails(['pallas_pro_monthly']);
 const request = new PaymentRequest([{ supportedMethods: 'https://play.google.com/billing', data: { sku: 'pallas_pro_monthly' } }],
                                    { total: { label: 'PALLAS Pro (monthly)', amount: { currency: 'EUR', value: '2.99' } } });
 const response = await request.show();
 await response.complete('success');
 // purchaseToken = response.details.purchaseToken -> poslati na server
 ```
 (za pretplatu se ne zove `consume`; za eventualni jednokratni proizvod bi se zvalo.)
4. **Server**: novi endpoint npr. `POST /api/billing/play` prima `purchaseToken`, verificira ga Google Play Developer API-jem (`purchases.subscriptionsv2.get`, service account) i zatim postavi plan: `storage.set_user_plan(uid, 'pro', days=<preostalo trajanje>)` i upiše red u `entitlements`. Za obnove/otkaze može se uključiti RTDN (Pub/Sub) ili periodična re-verifikacija.
5. **Politika**: digitalni sadržaj prodan unutar Android aplikacije mora ići kroz Play Billing. Googleova provizija je 15% na prvih 1 M$ godišnje. Za EEA vanjske ponude provjeri aktualna pravila (External offers program) — za start se drži Play Billinga.

Dok Billing nije spojen, `/pro` pošteno piše da pretplata stiže na Google Play i skuplja zainteresirane (`pro_interest`) — možeš mjeriti interes prije razvoja.

## 4. Oglasi (Google AdSense)

- **Uključivanje:** u Render Environment postavi `ADSENSE_CLIENT=ca-pub-XXXXXXXXXXXXXXXX`, `ADSENSE_SLOT_INLINE=<slot ID>` (SEO `/practice` stranice) i `ADSENSE_SLOT_BANNER=<slot ID>` (banner u aplikaciji za free korisnike). Bez tih varijabli oglasi se **ne renderiraju nigdje** (nema skripti ni praznih okvira).
- **Gdje se prikazuju:** `_ads_head.html` (AdSense skripta) + `_ads_slot.html` (responsive `<ins>`) na `/practice` i `/practice/<slug>`; u aplikaciji banner s oznakom „Advertisement", vidljiv samo kad `planInfo.is_pro` nije true. Pro korisnici nikad ne vide oglas.
- **`/ads.txt`** se sam generira iz `ADSENSE_CLIENT` (`google.com, pub-..., DIRECT, f08c47fec0942fa0`) — dodaj domenu u AdSense.
- **GDPR / CMP (obavezno prije uključivanja u EU):** u AdSenseu postavi Google-certificirani CMP (Privacy & messaging → GDPR poruka) koji traži pristanak za personalizirane oglase; `privacy.html` već opisuje oglase i pristanak. Provjeri PoliticalV8/ostale postavke prema svojim zahtjevima.
- **Politike:** ne klikći sam na oglase, ne postavljaj oglase na stranice bez sadržaja, ne potiči klikove; tijekom razvoja koristi AdSense testne oglase.
- **Realna očekivanja:** RPM za quiz/edukaciju ~1–4 $ na 1.000 pregleda → 10.000 pregleda/mj = ~10–40 $, što već pokriva Render. Bez prometa oglasi su simbolični; zato je Pro primarni prihod.

## 5. Praćenje konverzije

`tools/funnel_report.py` u sekciji **„4) PLANOVI"** ispisuje broj aktivnih Pro korisnika, free korisnika, udio Pro, broj zainteresiranih (`pro_interest`, ukupno i u periodu te konverziju zainteresirani → Pro), a dnevna tablica ima i kolonu **`pro_int`** (novi klikovi „Notify me" po danu). Na `/pro` se prikazuje i social proof brojač („X people are already on the Pro interest list") — koristi ga kao pokazatelj potražnje prije registracije poslovnog subjekta. Uz to u bazi imaš dnevne kvote (`daily_usage`) i `usage` u `/api/plan` pa možeš vidjeti koliko korisnika udara u limitu (dnevni limit = prilika za Pro upsell).

## 6. Checklist prije javnog uključivanja

- [ ] Odaberi cijenu (`PRO_PRICE_EUR`) i limite (`FREE_*`) — mogu se mijenjati bez deploya.
- [ ] Play Console: pretplata `pallas_pro_monthly`, TWA build s billingom, verifikacija tokena na serveru.
- [ ] AdSense: odobren račun, CMP/GDPR poruka, `ADSENSE_CLIENT` + slotovi na Renderu, provjera `/ads.txt`.
- [ ] Politika privatnosti (već sadrži odjeljke o oglasima i pretplati) provjerena na produkciji.
- [ ] Test na produkciji: free korisnik udari u limit → vidi Pro modal; Pro korisnik (grant preko `pro_admin.py`) nema limita i ne vidi oglase.
- [ ] Porez/isplate: Play Console podaci o primatelju isplata, porezni obrazac; knjigovođa za unos prihoda.
