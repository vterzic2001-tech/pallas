# PALLAS – promotivni materijali (EN, za englesko tržište)

10 kratkih videa (TikTok / Reels / Shorts, 20–35 s) i 3 objave za zajednice.
Svi linkovi idu s UTM-om (`?utm_source=tiktok`, `instagram`, `youtube`, `reddit`,
`producthunt`, `hn`) i vode na `https://pallasiq.com`. Za javni link iz videa
koristi `/get` (npr. `https://pallasiq.com/get?utm_source=tiktok`) — pokazuje Play gumb kad je
listing živ, inače uputu za dodavanje na početni ekran. Snimaj ekran telefona ili glasovni audio
+ snimka ekrana.

**Cover (naslovna slika) — uvijek pitanje, nikad rješenje.** TikTok/Reels/Shorts cover se bira
zasebno pri objavi (TikTok Studio → Posts → olovka → Cover → Upload). Ako se ne postavi, platforma
često uzme kadar s najviše pokreta ili zadnji kadar — a to je kod kviz-videa upravo odgovor.
Za Video 1 je gotov cover `promo/tiktok-video-1-cover.png` (1080×1920; izvor
`promo/tiktok-video-1-cover.html`): hook „Only 1 in 5 gets this." + niz `13, 20, 27, 34, 41, ?`
+ opcije + pill „Free IQ test" i `pallasiq.com`. Za svaki sljedeći video napravi cover istim
principom (hook + pitanje + opcije, bez otkrića).

## Video 1 – „Only 1 in 5 gets this" (number sequence) – v2 (koristi ovu)

v1 je imala uvodni tekst ~2,6 s prije pitanja: na plaćenoj promociji 11K pregleda, prosječno gledanje
1,6 s, 0,4 % do kraja — ljudi odu prije nego što vide zagonetku. v2 početak mijenja ovako:

- **Frame 0 (odmah, bez uvodnog ekrana):** `Only 1 in 5 gets this.` + `WHAT COMES NEXT?` +
  `13, 20, 27, 34, 41, ?` + opcije A 47 / B 48 / C 46 / D 45 + brojač 7 s.
- **Brojač:** 7 s, ring se vrti od prve sekunde.
- **Glas (TTS, Microsoft David, pitch −10 % — dublji glas uz bradati avatar):** 0,05 s „Only one in five gets this.", 2,3 s „What comes next?",
  7,1 s „Forty-eight! Add seven, every time.", 11,3 s „Comment your answer!" (skripta: `promo/tts-video-2.ps1`)
- **Reveal (7,0 s):** `48` + `The rule: +7 every time` + zeleni B 48; 8,3 s opcije nestaju;
  8,6 s kartica THE RULE.
- **End card (11,2 s):** `Did you get it? 48 / Comment your answer 👇` + PALLAS +
  `Free test — link in bio` + meta.
- **Trajanje:** 14,3 s, 1080×1920, H.264 + AAC.
- **Datoteke:** `promo/tiktok-video-2.html` (generirani HTML), `promo/tiktok-video-2-build.py`
  (generator HTML-a), `promo/audio-video-2.py` (glazba + SFX + TTS), `promo/tiktok-video-2-cover.png`
  (cover = kadar 0).
- **Caption:** `Only 1 in 5 gets this. Can you solve it in 10 seconds? #iqtest #brainteaser #puzzle #maths #quiz`
  (bez otkrića u opisu!).
- **Link:** `pallasiq.com/get?utm_source=tiktok`

## Video 2 – Matrix puzzle (pattern reasoning)

- **On screen:** `Can you find the missing shape?`
- **Show:** a 3×3 grid with shapes (circle / square / triangle, light & dark) and one `?`.
  (Use a screenshot of a real matrix task from the app.)
- **Text:** `Each shape appears once per row and column.` → `The answer is the light triangle.`
- **CTA:** `5 skills. 10 levels. One free test.`
- **Caption:** `Matrix reasoning is the most trainable part of an IQ test. #matrixreasoning #iqtest #puzzle`
- **Link:** `pallasiq.com/practice/matrix-reasoning?utm_source=tiktok`

## Video 3 – „Why was I wrong?" (AI Coach)

- **On screen:** `I picked the wrong answer. PALLAS told me why.`
- **Show:** practice screen: user picks a distractor → „Why … was tempting: …" + „The Rule:" card
  → „Ask PALLAS about this".
- **Voiceover:** `This is the part most IQ tests skip — the explanation.`
- **CTA:** `Free. Every answer explained.`
- **Caption:** `An IQ test that actually explains every answer. #iqtest #study #learnontiktok`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 4 – Working memory (the game show format)

- **On screen:** `Remember this sequence. It disappears in 5 seconds.`
- **Show:** study screen with 6 numbers and the countdown, then the question screen
  (`Sequence hidden — answer from memory`).
- **Reveal:** answer with the app's explanation.
- **CTA:** `How many can you hold in your head?`
- **Caption:** `Working memory test — most adults hold 5–7 numbers. #memorytest #brain #iqtest`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 5 – Level 10 „Mastered" (aspirational)

- **On screen:** `Level 10. Top level. 3 in a row to master it.`
- **Show:** Level 10 task → correct answers → `🏆 Level 10 Mastered!` banner.
- **Voiceover:** `People quit at Level 6. Getting to 10 means the training is working.`
- **Caption:** `5 skills × 10 levels. Can you master any skill? #brainTraining #iqtest`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 6 – Verbal analogies (quick-fire)

- **On screen:** `kitten : cat :: puppy : ?` (options: dog / horse / fish / bird) — 5 s.
- **Reveal:** `dog — a puppy becomes a dog.`
- **Then:** `Analogy questions are 1 of 5 skills in the PALLAS test.`
- **Caption:** `Quick analogy check. Answer before the timer runs out. #analogies #wordpuzzle #iqtest`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 7 – Processing speed („Quick math" challenge)

- **On screen:** `Quick math: 9 × 6 − 14 = ?` — 4 seconds, timer on screen.
- **Reveal:** `40. Processing speed is about accuracy under time pressure.`
- **CTA:** `Beat the 6-second clock at Level 10.`
- **Caption:** `Speed + accuracy. Level 10 gives you 6 seconds. #quickmath #braintraining #iqtest`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 8 – IQ test result + „Can you beat me?" (share loop)

- **On screen:** `My estimated IQ: 118. Be honest — higher or lower than you expected?`
- **Show:** result screen with IQ score and `Share my result` → public result page.
- **Voiceover:** `15 questions, 15 minutes, adaptive — it gets harder when you're right.`
- **CTA:** `Take the free test and share your score.`
- **Caption:** `Estimated IQ, 15 minutes, free. Share your score and challenge a friend. #iqtest #challenge`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 9 – Daily question / streak

- **On screen:** `Day 7 of my daily brain streak.`
- **Show:** dashboard with STREAK card, DAILY GOAL (`3 / 10`), Daily question card → answer → rule.
- **Voiceover:** `One puzzle a day, same for everyone. No pressure.`
- **CTA:** `Start your streak — it takes 60 seconds.`
- **Caption:** `One daily puzzle is easier to keep than a 30-minute workout. #habits #brainteaser`
- **Link:** `pallasiq.com/?utm_source=tiktok`

## Video 10 – „I built an IQ test that explains your mistakes" (founder story)

- **On screen:** `I built an IQ test. The thing I hate about IQ tests? They never tell you why you were wrong.`
- **Show:** landing page → quick test → explanation → progress tab with IQ trend.
- **Voiceover:** `So I made one that explains every answer, adapts to your level across 5 skills, and is free on the web. Feedback welcome.`
- **Caption:** `Built a free adaptive IQ trainer — would love your feedback. #buildinpublic #sideproject #iqtest`
- **Link:** `pallasiq.com/?utm_source=youtube`

## Objave za zajednice

### Product Hunt
- **Name:** PALLAS – Adaptive IQ Test & Brain Training
- **Tagline:** An adaptive IQ test and brain trainer that explains every answer.
- **Description:** PALLAS measures five cognitive skills (sequences, analogies, matrices, working memory, processing speed) across 10 adaptive levels. Unlike most IQ tests, every answer comes with the rule behind it and an AI Coach that explains why a wrong answer was tempting. 1,500+ questions, daily puzzle, streaks, progress trend, free to start — no ads, no signup wall before your first test. *Estimated IQ for entertainment and self-development, not a clinical assessment.*
- **First comment:** `Hi PH! I built this because every IQ test I tried only gave me a number — never the reasoning. Happy to answer anything about the adaptive ladder or the question bank.`
- **Link:** `pallasiq.com/?utm_source=producthunt`

### Show HN
- **Title:** `Show HN: PALLAS – an adaptive IQ trainer that explains every answer`
- **Body:** `I built a web app that tests five cognitive skills (sequences, analogies, matrices, working memory, processing speed) at 10 adaptive levels, and — the part I missed in other tests — explains the rule behind every question and why the wrong option was tempting. 1,500+ questions, daily puzzle, streaks, PWA installable. It runs on Flask + SQLite; the test itself is server-adaptive. Free, no ads. Estimated IQ only — not a clinical assessment. Feedback very welcome.`
- **Link:** `pallasiq.com/?utm_source=hn`

### Reddit (r/InternetIsBeautiful, r/SideProject, r/cognitivetesting – po pravilima suba)
- **Title:** `I built a free adaptive IQ test that explains every answer (no ads, no signup wall)`
- **Body:** `I got tired of IQ tests that just hand you a number, so I built PALLAS: 15-question adaptive test across 5 skills (sequences, analogies, matrices, memory, speed), 10 levels, 1,500+ questions. After every answer you see the rule, and an AI Coach explains why the wrong choice was tempting. There is a daily puzzle and a streak if you want to train. It's a PWA, works on mobile, free, no ads, no e-mail needed to try the test. It's an estimated score for fun/self-development, not a clinical test. I'd love feedback on the question difficulty and the explanations.`
- **Link:** `pallasiq.com/?utm_source=reddit`

## Pravila

- Uvijek „estimated IQ", nikad „official / certified / clinically proven".
- Ako objavljuješ u zajednici, naznači da si developer i provjeri pravila suba o self-promociji.
- Jedan kanal = jedan `utm_source` (malim slovima, bez razmaka) da funnel izvještaj ostane čist.
