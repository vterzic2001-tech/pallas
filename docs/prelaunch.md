# PALLAS – prije puštanja u promet (pre-launch checklist)

Cilj: sve što treba biti gotovo **prije** prvog prometnog vala (web/PWA, bez Playa).
Google Play (TWA, ASO, Play Billing) dolazi kasnije — vidi `docs/deploy.md`, `docs/marketing.md`
i `docs/play-listing.md`.

## 1. Render environment (Environment tab servisa)

| Varijabla | Vrijednost | Zašto |
|---|---|---|
| `SITE_URL` | `https://pallasiq.com` | canonical/OG/sitemap/assetlinks linkovi |
| `ADMIN_EMAILS` | tvoj e-mail (zarezom odvojeni za više) | `/admin` dashboard i `/api/admin/stats` |
| `CONTACT_EMAIL` | npr. `support@pallasiq.com` (Cloudflare Email Routing → tvoj inbox) | prikazuje se u `/privacy` i `/account` |
| `DEEPSEEK_API_KEY` | tvoj ključ | AI objašnjenja i AI Coach |
| `BILLING_ENABLED` | **ne postavljati** (default 0) | sve otvoreno, nema Pro ponuda do Play Billinga |
| `ADSENSE_CLIENT` / `ADSENSE_SLOT_INLINE` / `ADSENSE_SLOT_BANNER` | ne postavljati | nema oglasa |
| `PLAY_STORE_URL` | ne postavljati | „Rate PALLAS" / „Get PALLAS on Google Play" se prikazuju tek kad je Play listing živ |

Nakon spremanja varijabli Render radi redeploy (~1 min).

## 2. Custom domena (preporučeno prije prometa)

Domena je kupljena na Cloudflareu: **`pallasiq.com`**.

1. Render → servis → Settings → Custom Domains → dodaj `pallasiq.com` i `www.pallasiq.com`;
   Render prikaže DNS zapise.
2. Cloudflare → Websites → `pallasiq.com` → DNS → Records: upiši zapise koje Render pokaže
   (A za `@`, CNAME za `www` → `pallas-35de.onrender.com`), Proxy status **DNS only** (sivi oblak)
   dok Render ne izda certifikat; HTTPS Render izdaje automatski.
3. Render → Environment → `SITE_URL=https://pallasiq.com` (+ `CONTACT_EMAIL`).
4. Provjeri:
   - `https://pallasiq.com/` → canonical, `og:url`, `og:image` imaju novu domenu,
   - `https://pallasiq.com/sitemap.xml` i `robots.txt` → svi URL-ovi na novoj domeni,
   - `https://pallasiq.com/health` → `{"status":"ok"}`.
4. Za Play kasnije: `android/twa-manifest.json` (`host`, `iconUrl`, `maskableIconUrl`,
   `webManifestUrl`, `fullScopeUrl`) i `docs/play-listing.md` (Privacy/Account deletion URL)
   trebaju novu domenu. Zato je lakše odlučiti o domeni **prije** prvog TWA builda.

Stari `https://pallas-35de.onrender.com` ostaje raditi (Render ga ne gasi), pa postojeći linkovi
ne pucaju; novi linkovi u videima idu na `https://pallasiq.com`.

## 3. Provjera prije prometa (5 min)

- `/health` → `{"status":"ok"}`.
- `/` kao neprijavljeni → landing, canonical/OG na domeni, „1,500+", **bez** Play linka.
- Registracija → Quick test (15 pitanja) → rezultat (IQ, percentil/rang kad ima ≥6 rezultata,
  Share my result) → „Back to Training" / donji nav Train i Progress vidljivi na mobitelu.
- Share link `/r/<token>` → IQ + točnost po kategorijama, CTA „Can you beat X?", bez e-maila.
- Dnevno pitanje na dashboardu → odgovor → objašnjenje; streak se poveća.
- Praksa: svih 5 kategorija; radna memorija prva 2 puta „Show the sequence", 3. put niz ide
  odmah; na razini 10 nakon 3 točna u nizu „Level 10 Mastered!".
- PWA: Android Chrome → „Add to Home screen" (ikona, standalone); iOS Safari → Add to Home Screen.
- `/privacy`, `/account` (brisanje računa), `/pro` (najava + Notify me).
- `/admin` (s `ADMIN_EMAILS`) → posjete, registracije, testovi, procjena troška.

Brza automatska provjera s lokalnog stroja (PowerShell, zamijeni domenu po želji):

```powershell
$b = "https://pallasiq.com"
foreach ($p in "/", "/privacy", "/pro", "/practice", "/login", "/register", "/robots.txt", "/sitemap.xml", "/health") {
  $r = Invoke-WebRequest ($b + $p) -UseBasicParsing -TimeoutSec 30
  "{0} {1}" -f $r.StatusCode, $p
}
```

## 4. Backup i troškovi

- **Backup baze**: Render Shell → `cat /var/data/pallas.db > /tmp/pallas.db` pa preuzmi; ili
  download s diska. Raditi **tjedno** i prije svakog većeg prometnog vala (disk nije backup).
- **DeepSeek trošak**: `/admin` (ili `/api/admin/stats`) pokazuje procjenu po aktivnosti
  (`DEEPSEEK_IN_USD`, `DEEPSEEK_CACHE_IN_USD`, `DEEPSEEK_OUT_USD`). Matrice i IQ test ne
  zovu LLM; praksa za sequences/analogies zove jedno objašnjenje po odgovoru.
- **Kapacitet**: Starter 0,5 CPU / 512 MB; gunicorn `--workers 1 --threads 4`, SQLite u WAL
  načinu. Ako u prometu odgovori budu spori, povećaj `--threads 8` u `render.yaml`.

## 5. Prometni materijali (spremno za snimanje)

- 10 kratkih videa (TikTok / Reels / Shorts) + objave za PH / Show HN / Reddit:
  `docs/promo-scripts.md`.
- UTM linkovi — koristi **jedan naziv po kanalu** (funnel_report čita `utm_source`):

| Kanal | Link |
|---|---|
| TikTok | `https://pallasiq.com/?utm_source=tiktok` |
| Instagram Reels | `https://pallasiq.com/?utm_source=instagram` |
| YouTube Shorts | `https://pallasiq.com/?utm_source=youtube` |
| Reddit | `https://pallasiq.com/?utm_source=reddit` |
| Product Hunt | `https://pallasiq.com/?utm_source=producthunt` |
| Show HN | `https://pallasiq.com/?utm_source=hn` |
| SEO stranica (npr. matrice) | `https://pallasiq.com/practice/matrix-reasoning?utm_source=tiktok` |

## 6. Redoslijed na dan puštanja

1. Ujutro: `/admin` (0 posjeta), `/health`, backup baze.
2. Objavi 1. video + Reddit/PH po planu (svaki s UTM-om).
3. Nakon 2–3 h: `/admin` → posjete, registracije, prvi testovi.
4. Sljedeći dan: `python tools/funnel_report.py --days 2` (ili `/admin`) → vidiš koji kanal
   dovodi registracije; udvostruči ono što radi.
5. Plaćene oglase (Google App Campaigns) ne uključivati dok D7 nije izmjeren.
