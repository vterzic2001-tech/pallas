# PALLAS – marketinški priručnik (englesko tržište)

Kratki operativni vodič: što je spremno u aplikaciji, kako mjeriti, koje kanale koristiti i kojim redom.

## 0. Što je već ugrađeno u aplikaciju

| Stvar | Gdje | Čemu služi |
|---|---|---|
| Javni landing na `/` | `templates/landing.html` | konverzija posjeta u registracije, SEO |
| OG slika 1200×630 | `/static/og-image.jpg` | lijep prikaz linka na WhatsApp/Viber/X/Redditu |
| `robots.txt`, `sitemap.xml` | rute u `api.py` | indeksiranje |
| SEO primjer-pitanja | `/practice`, `/practice/<slug>` (4 stranice po 10 pitanja s odgovorima) | besplatan organski promet s Googlea |
| Dijeljenje rezultata | gumb „Share my result" na ekranu rezultata → `/r/<token>` | viralni loop; javna stranica ima CTA „Can you beat 126?" |
| „Rate PALLAS" | gumb na ekranu rezultata (vidi se kad je postavljen env `PLAY_STORE_URL`) | ocjene na Playu |
| Mjerenje posjeta | tablica `landing_views` (bez kolačića: `utm_source` ili domena preporuke) | funnel izvještaj |
| Funnel izvještaj | `tools/funnel_report.py` | posjete → registracije → test → povratak |
| PALLAS Pro + oglasi | `/pro`, `/api/plan`, AdSense slotovi (env) | naplata i gating — detalji u `docs/monetization.md` |

## 1. Pozicioniranje i poruka

- **One-liner:** „An adaptive IQ test and brain trainer that explains every answer — get your score in 15 minutes."
- **Diferencijatori (ponavljati svugdje):** svaki odgovor objašnjen • AI Coach objašnjava zašto je odgovor pogrešan • adaptivna težina 1–10 • 1.500+ pitanja / 5 kategorija • besplatan osnovni dio (dnevne kvote) • PALLAS Pro bez limita i bez reklama.
- **Publike:** znatiželjni („Can you solve this in 10 seconds?"), studenti i kandidati za posao (psihometrijski testovi), ljubitelji mozgalica.
- **Nikad ne tvrdi:** „official/certified IQ", medicinske dobrobiti. Disclaimer je na landing pageu, share stranici, Play opisu i u aplikaciji.

## 2. UTM konvencija (obavezno za svaki kanal)

Link uvijek ide na landing s oznakom izvora, npr.:

```
https://pallas-35de.onrender.com/?utm_source=tiktok
https://pallas-35de.onrender.com/?utm_source=reddit&utm_campaign=launch
https://pallas-35de.onrender.com/?utm_source=producthunt
https://pallas-35de.onrender.com/?utm_source=youtube
https://pallas-35de.onrender.com/?utm_source=instagram
https://pallas-35de.onrender.com/?utm_source=hn
```

(Zamijeni domenu svojom kad je postaviš — vidi `docs/prelaunch.md`. `utm_source=play` tek kad
izlazi Play verzija.)

Bez `utm_source` sustav upisuje domenu preporuke (npr. `reddit.com`, `t.co`) ili `direct`. Koristi jedan naziv po kanalu (malim slovima, bez razmaka) da izvještaj ostane čist.

## 3. Funnel: kako čitati brojke i što popraviti

Pokretanje lokalno (PowerShell, iz korijena projekta):

```powershell
.\.venv\Scripts\python.exe tools\funnel_report.py --days 14
```

Na Renderu (Shell): `DB_PATH=/var/data/pallas.db python tools/funnel_report.py --days 30`.

| Korak | Definicija u izvještaju | Što ako je nizak |
|---|---|---|
| Posjeta → registracija | `signups / views` u periodu | landing: jasniji hero, kraća registracija, društveni dokaz (screenshotovi, broj pitanja) |
| Registracija → prvi test | udio novih korisnika s dovršenim testom u 7 dana | onboarding: odmah nakon registracije ponudi Quick test jednim klikom |
| D1 / D7 povratak | korisnici koji su aktivni 1. odnosno do 7. dana nakon registracije | proizvod: dnevni izazov, podsjetnik, „nastavi gdje si stao"; ne troši novac na oglase dok je ovo nisko |
| Izvori posjeta | udio pregleda po `utm_source`/referreru | udvostruči kanal koji donosi posjete koji se registriraju (gledaj i dnevni trend nakon objave) |

Napomene: brojevi posjeta su pregledi (ne unikatni ljudi) jer nema kolačića; registracije se ne pripisuju izvoru (bez kolačića) — zato uspoređuj volumen i trend po kanalu, a ne „zadnji klik". Za ozbiljniju atribuciju kasnije: dobrovoljni `?ref=` u registraciji ili self-hosted analytics (uz ažuriranje politike privatnosti).

## 4. Kanali po odnosu uloženog i rezultata

1. **TikTok / Reels / Shorts (organski, najveći doseg).** 1 video dnevno, svi vode na landing s `utm_source`. Formati koji rade: „Only 1 in 5 gets this" (pitanje iz banke → 3 s → odgovor + kratko objašnjenje), „Can you beat Level 10?", serija „IQ test question #47", „POV: you ask the AI Coach why". 20–30 videa mjesečno je izvedivo iz 1.400 pitanja. Prvih 30 dana je test formatâ — udvostruči onaj koji donosi klikove.
2. **Reddit (pažljivo, po pravilima subova).** Vrijednost prvo: odgovaraj na „kako vježbati matrix reasoning" u r/cognitivetesting, r/puzzles, r/GetStudying; za launch: r/InternetIsBeautiful, r/SideProject, r/alphaandbetausers, r/webgames. Uvijek naznači da si developer, besplatno i bez reklama; provjeri pravila suba o self-promociji.
3. **Product Hunt + Show HN.** „Show HN: I built an adaptive IQ trainer where every answer is explained" — tehnički, iskren ugao, bez hypea. Uto–čet, europsko jutro.
4. **Play / ASO (nakon odobrenja TWA).** Tekstovi i screenshotovi su u `docs/play-listing.md` i `store/`. Traži ocjenu nakon završenog testa (gumb „Rate PALLAS"); cilj 4,0+ i redovni odgovori na recenzije.
5. **SEO primjer-pitanja.** `/practice/*` stranice ciljaju upite tipa „matrix reasoning practice with answers", „number sequence test". Link s landinga i iz videa može ići i na konkretnu practice stranicu (npr. `/practice/matrix-reasoning?utm_source=tiktok`).
6. **Influenceri (tek kad D7 pokaže da ljudi ostaju).** Mikro (10–50k) u nišama study tips / memory / puzzles; dogovori kod ili mali fee, traži `utm_source=ime_influencera`.
7. **Google App Campaigns (kasnije).** Tek kad su konverzija i D7 poznati; tada ima smisla plaćati instalaciju.

## 5. Plan prvih 30 dana

- **Tjedan 1 – priprema:** odradi `docs/prelaunch.md` (Render env: `SITE_URL`, `ADMIN_EMAILS`;
  domena; backup), snimi 10 videa po `docs/promo-scripts.md` (3 pitanja, 3 objašnjenja,
  2 AI Coach, 2 „Level 10"), pripremi PH/Show HN/Reddit objave iz iste datoteke.
  `PLAY_STORE_URL` i `BILLING_ENABLED` **ne** postavljati dok nema Play listinga / naplate.
- **Tjedan 2 – launch:** 1 video/dan + Product Hunt + Show HN + 2–3 Reddit objave (svi s UTM-om).
- **Tjedan 3–4 – iteracija:** svaki tjedan pokreni `funnel_report.py --days 7`; udvostruči format/kanal koji konvertira; kad Play odobri aplikaciju, uključi „Rate PALLAS" i ASO.

## 6. Poruke / primjeri naslova

- „Can you solve this in 10 seconds? (Most people miss the fill pattern)"
- „I built an IQ test that actually explains why you were wrong"
- „5 skills. 10 levels. How far can you get?"
- „Your IQ test score is in — can your friend beat 126?"
- „Free IQ test, every answer explained."

## 7. Compliance podsjetnik

- Nikakve tvrdnje o „official IQ" ili medicinskim dobrobitima; uvijek „estimated IQ" + disclaimer.
- GDPR: newsletter/e-mail lista traži privolu (double opt-in) — zasad je nema; za promociju koristi samo landing/linkove.
- Share linkovi: javna stranica prikazuje samo IQ, bodove, datum i točnost po kategorijama — bez e-maila; korisnik odlučuje hoće li ga uopće stvoriti.
