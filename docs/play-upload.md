# Play upload – PALLAS TWA (što je gotovo i što još treba)

## Stanje (28. 12. 2026.)

- **TWA projekt je izgrađen**: `android/app-release-bundle.aab` (4,6 MB) i `android/app-release-signed.apk` (4,5 MB).
  Build je napravljen bubblewrapom 1.28.1 (AGP 8.9.1, Gradle 8.11.1, compileSdk/targetSdk 36, minSdk 24).
- **Signing key**: `android/android.keystore`, alias `android`.
  Lozinke i fingerprint su u `C:\Users\Korisnik\pallas-android-keystore-INFO.txt` (izvan repa — **spremi sigurnosnu kopiju**!).
  Upload key SHA-256: `94:30:0C:A9:2F:D5:FF:E6:C2:19:22:77:DA:25:E0:B6:E1:32:06:6E:E9:D3:D8:31:84:ED:36:75:69:F6:D5:DA`
- **Digital Asset Links je živ**: `static/assetlinks.json` (package `com.vterzic.pallas`, upload key fingerprint)
  → `https://pallasiq.com/.well-known/assetlinks.json`.
- Listing materijali: `docs/play-listing.md` (naslov, opisi, screenshot captions), `store/screenshots/`, `store/feature-graphic-1024x500.jpg`, ikona `static/icon-512.png`.
- Data Safety odgovori: `docs/play-data-safety.md`.

## Što treba napraviti (u Play Console)

1. **Play Console račun** (25 $ jednokratno). Osobni račun od 2023. traži **closed testing: 12 testera, 14 dana** prije produkcije.
2. **Create app**: naziv `PALLAS: IQ & Brain Training` (iz `docs/play-listing.md`), jezik English, *App*, *Free*.
3. **Upload `android/app-release-bundle.aab`** (Internal testing track za prvi upload). Uključi **Play App Signing** (default).
4. **App integrity → App signing key certificate → SHA-256**: kopiraj fingerprint i dodaj ga u
   `static/assetlinks.json` u listu `sha256_cert_fingerprints` (pored upload key fingerprinta) → commit + deploy.
   (Bez toga TWA instalirana s Play-a pokazuje adresnu traku umjesto punog ekrana.)
   Alternativa: env `ANDROID_ASSETLINKS` na Renderu s cijelim JSON-om (ima prednost pred datotekom).
5. **Listing** (Store presence → Main store listing): kopiraj iz `docs/play-listing.md`; upload ikonu 512, feature graphic, 8 screenshotova.
   Preporučeni naziv: `PALLAS: IQ & Brain Training` (27 znakova); alternativno `PALLAS: IQ Test & Brain Games`.
6. **App content**: Data safety (prema `docs/play-data-safety.md`), content rating (upitnik), target audience (18+ ili 13+, bez djece),
   privacy policy URL `https://pallasiq.com/privacy`, account deletion URL `https://pallasiq.com/account`, ads: „No ads" (AdSense još nije uključen).
7. **Closed testing** (za osobni račun): dodaj 12 testera (mailovi) u track, objavi, čekaj 14 dana, zatim **Apply for production**.
8. **Nakon odobrenja / objave**: na Renderu postavi `PLAY_STORE_URL=https://play.google.com/store/apps/details?id=com.vterzic.pallas`
   → gumbi „Get it on Google Play" sami se uključe na `/get`, ekranu rezultata, share stranici i `/pro`.

## Ponovni build (nakon promjene manifesta ili ikone)

Na ovom stroju su alati spremni: JDK 17 u `C:\Users\Korisnik\.bubblewrap\jdk\jdk-17.0.21.1+2`, Android SDK u `C:\Android\sdk`
(`C:\Users\Korisnik\.bubblewrap\config.json`). U PowerShellu iz `android/`:

```powershell
$env:JAVA_HOME="C:\Users\Korisnik\.bubblewrap\jdk\jdk-17.0.21.1+2"; $env:PATH="$env:JAVA_HOME\bin;$env:PATH"
$env:ANDROID_HOME="C:\Android\sdk"; $env:ANDROID_SDK_ROOT="C:\Android\sdk"
$env:BUBBLEWRAP_KEYSTORE_PASSWORD="<iz INFO datoteke>"; $env:BUBBLEWRAP_KEY_PASSWORD="<iz INFO datoteke>"
npx.cmd --yes @bubblewrap/cli build --skipPwaValidation
```

Prije builda `twa-manifest.json` mora imati ispravan `appVersionCode` (povećaj za svaki novi upload na Play).
`manifest-checksum.txt` mora odgovarati `twa-manifest.json` (sha1) — inače bubblewrap pita želiš li regenerirati projekt.
