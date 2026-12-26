# PALLAS – Android (TWA) paket za Google Play

PALLAS je PWA. Za Google Play se pakira kao **Trusted Web Activity (TWA)**: Android aplikacija
koja prikazuje web aplikaciju u punom ekranu, bez adresne trake.

## Prije builda

1. Aplikacija mora biti objavljena na **HTTPS** domeni (vidi `../docs/deploy.md`).
2. `twa-manifest.json` je već postavljen na `pallasiq.com` (provjeri da je `host` i URL-ovi točni; promijeni samo ako se domena mijenja)
   (`host`, `iconUrl`, `maskableIconUrl`, `webManifestUrl`, `fullScopeUrl`).
3. Po želji promijeni `packageId` (mora biti jedinstven na Playu, npr. `com.tvojeime.pallas`;
   nakon prvog uploada na Play se više ne može mijenjati).
4. Instaliraj: JDK 17, Android SDK (build-tools + platform-tools) i Node.js.
   Bubblewrap ih može i sam preuzeti pri prvom pokretanju.

## Build

```powershell
npm install -g @bubblewrap/cli
cd android
bubblewrap init --manifest twa-manifest.json     # traži lozinku za novi android.keystore
bubblewrap build                                  # daje app-release-bundle.aab (Google Play) + app-release-signed.apk (test)
```

`bubblewrap build` ispisuje **SHA-256 fingerprint** potpisnog ključa. Ako ga ne vidiš:

```powershell
keytool -list -v -keystore android.keystore -alias android
```

## Digital Asset Links (bez ovoga TWA prikazuje adresnu traku)

Na poslužitelju mora biti dostupno `https://pallasiq.com/.well-known/assetlinks.json`:

```json
[{
  "relation": ["delegate_permission/common.handle_all_urls"],
  "target": {
    "namespace": "android_app",
    "package_name": "com.vterzic.pallas",
    "sha256_cert_fingerprints": ["OVDJE:SHA256:FINGERPRINT"]
  }
}]
```

Dvije opcije (Flask ruta `/.well-known/assetlinks.json` podržava obje):

- **env varijabla** `ANDROID_ASSETLINKS` = cijeli JSON iznad (najlakše na hostingu), ili
- datoteka `static/assetlinks.json` (kopiraj `static/assetlinks.example.json` i popuni).

Provjera nakon deploya:

```powershell
curl https://pallasiq.com/.well-known/assetlinks.json
```

## Upload na Play

1. Play Console → Create app → kategorija *Educational* / *Puzzle* (ovisno o opisu),
   app se ne oglašava kao medicinski/dijagnostički test.
2. Upload `app-release-bundle.aab` (Play App Signing se preporučuje).
3. Ako uključiš Play App Signing, fingerprint iz Play Console → *App integrity* → *App signing key certificate*
   dodaj u `assetlinks.json` (uz fingerprint svog upload ključa).
4. Postavi politiku privatnosti: `https://pallasiq.com/privacy`.
5. Ispuni Data Safety prema `../docs/play-data-safety.md` i tekstove iz `../docs/play-listing.md`.
6. **Važno:** u Play Console postavi i *web* brisanje računa (`https://pallasiq.com/account`
   ili kontakt e-mail) – Play to traži za aplikacije s registracijom.

## Napomene

- `android.keystore` i lozinke **ne** commitaj u git (dodani su u `.gitignore`).
- Ikona za Play (512×512) je `../static/icon-512.png`; Play traži i *feature graphic* 1024×500.
- Ako `bubblewrap init` ne prepozna manifest, može se pokrenuti i bez njega:
  `bubblewrap init --manifest https://pallasiq.com/static/manifest.json` pa prepiši vrijednosti.
