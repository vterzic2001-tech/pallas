# Play Console – Data Safety (draft odgovora)

Ovo je priprema za obrazac **App content → Data safety** u Google Play Console.
Uskladi s `templates/privacy.html` i stvarnim radom aplikacije.

## Pitanja i odgovori

- **Does your app collect or share any of the required user data types?** → Yes (collects).
- **Is all of the user data collected by your app encrypted in transit?** → Yes (HTTPS only in production).
- **Do you provide a way for users to request that their data is deleted?** → Yes.
  - In-app: Account → Delete my account (`/account`).
  - Web: `https://pallasiq.com/account` + e-mail (`CONTACT_EMAIL`).

### Data types

| Tip | Zbirka (Collected) | Dijeljenje (Shared) | Obavezan? | Svrha |
|---|---|---|---|---|
| Personal info → Email address | Yes | No | Yes (za račun) | Account management |
| App activity → Other actions (answers, scores, times, levels) | Yes | No | Yes | App functionality, Analytics (?) – najsigurnije samo App functionality |
| App activity → Other user-generated content (AI coach chat messages) | Yes | No | No (opcionalno) | App functionality |
| App info and performance → Crash logs / Diagnostics | No | No | – | ne skupljamo |

Napomene:
- **Ne** označavaj "Data is shared": podaci se obrađuju kod pružatelja usluga (hosting, AI model
  DeepSeek) isključivo u naše ime radi funkcionalnosti; u obrascu to je *collected*, ne *shared*.
  Ako Play podrška zatraži pojašnjenje, navedi pružatelje: hosting (Render), AI (DeepSeek).
- **Location, financial info, health, messages, photos, files, contacts, calendar:** ne skupljamo.
- **Advertising / tracking:** nema reklama, nema analitičkih SDK-ova, nema kolačića trećih strana.
- **Data deletion:** korisnik briše račun u aplikaciji; brisanje je trenutno i briše
  `users`, `zadaci`, `pokusaji`, `iq_tests`, `user_seen_tasks`, `calibration_log`,
  `level_mastery`, `test_runs`, `test_run_tasks` za tog korisnika.
- **Security practices:** podaci su šifrirani u prijenosu (HTTPS) i ne prodaju se.

## Prije objave obavezno provjeri

- [ ] `CONTACT_EMAIL` je stvarna adresa koja prima poštu.
- [ ] `https://pallasiq.com/privacy` i `https://pallasiq.com/account` su javno dostupni.
- [ ] Brisanje računa je testirano na produkciji (registriraj probni račun, obriši ga, provjeri da se ne može prijaviti).
- [ ] Aplikacija ne tvrdi da je "certified/official IQ test" – u opisu i politici stoji da su
      rezultati za zabavu i osobni razvoj (u Opisu je to već navedeno).
- [ ] Content rating upitnik: nema nasilja/alkohola/kockanja; "Digital purchases" – ne.
- [ ] Ads: dok su oglasi iskljuceni (prazan ADSENSE_CLIENT) moze "No ads"; kad ukljucis AdSense za free korisnike, promijeni u da aplikacija prikazuje oglase (Pro bez oglasa) i uskladi Data Safety.
