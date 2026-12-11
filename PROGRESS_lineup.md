# PROGRESS: Line Up (`lineup`)

Phase and task tracking for the Line Up client (data-driven card ordering game). Update whenever a task is done or the plan changes.
Rules live in `CLAUDE.md` (Core Design Rule 8). Original brief (input only): `docs/BRIEF_lineup.md`.
Legend: `[x]` done · `[~]` in progress / waiting on user · `[ ]` todo · Size: S / M / L (L = split before starting)

---

## ⏳ Waiting on user (pending commands)

```powershell
# Phase 10 on this PC (= production): after backend changes reload the code (and migrate when a phase says so)
docker compose restart web

# Push is not delivered from this PC (= production): the Firebase key is missing; copy it, then restart
#   copy firebase-lineup.json into  backend/secrets/   (old dev PC: backend/secrets/firebase-lineup.json)
docker compose restart web celery_worker celery_beat

# Try by hand on the phone (build/test-apk/LineUp-test-2026-12-03d.apk is installed; a test can't): rewarded ad, push
#  (after the key), purchase and Google sign-in once their store / OAuth ids are set

# Left from Phase 6 (user tests on 2026-11-23):
#  - Reminders: Profil > Bildirimler on. With LINEUP_ENERGY_GRACE_DAYS=0 + LINEUP_ENERGY_REFILL_MINUTES=2 in .env
#    (`docker compose up -d web`) spend energy, close the app -> "Enerjin doldu" ~10 min later (inexact);
#    "Günlük bulmaca hazır" at 07:30. Remove the .env lines afterwards.
#  - Invite link on the phone + its web page (http://localhost/lineup/c/KOD):
adb shell am start -a android.intent.action.VIEW -d "https://appmanager.com.tr/lineup/c/KOD" tr.com.appmanager.lineup

# Phase 7 (admin, dev PC): restart web (code changed; migrations already applied)
docker compose restart web
#  - Kart türleri: template links "Excel · JSON"; Kartlar içe aktar accepts .xlsx / .csv / .json -> preview with checks
#  - Kart türleri > "Dağılım raporu" (+ set "hedef kart sayısı")
#  - 7.5 / 7.6 real card sets (deletes the demo pool, puzzles and challenges, so yours to run; try --dry-run first):
docker compose exec web python manage.py load_lineup_sets --reset --dry-run
docker compose exec web python manage.py load_lineup_sets --reset
#    rebuild a set from its sources (TÜİK each February, goals as they change):
docker compose exec web python lineup_cards/datasets/build_sets.py provinces
```

---

## Phase 0: Foundation + plugin proof
Goal: `lineup` exists as a client, a guest can log in from a Flutter app on a real device, and the risky plugins (rewarded ad, FCM) are proven before game work.

- [x] **0.1** Docs (S): per-client `PROGRESS_<slug>.md` / `docs/FLOW_<slug>.md`, CLAUDE.md rules for Line Up, commit scopes.
- [x] **0.2** Register client (S) · after 0.1
  - `settings.CLIENT_APPS["lineup"] = "Line Up"`; `bootstrap` creates it; `legal_texts/lineup/` privacy + kvkk drafts.
  - Done when: `bootstrap` is idempotent and shows `lineup` in admin; `publish_legal_documents lineup` works.
- [x] **0.3** Guest accounts in shared `accounts` (M) · after 0.2 (migration 0005 applied on dev)
  - `ClientApp.allow_guests` (from `CLIENT_APPS` via bootstrap), `User.is_guest`, email unique per app only when set,
    `POST /api/v1/auth/guest/` {app, accepted_documents} → user + credentials (once) + JWT pair (throttle `guest` 10/hour),
    `is_guest` in `/auth/me/`, admin filters. Saving: email still required, guests refused (`guests_not_allowed`).
- [x] **0.4** Flutter toolchain (S, user): Flutter SDK, Android SDK, VS Code Dart/Flutter extensions, `flutter doctor` clean, phone in USB debugging.
  - Done: Flutter 3.50.1 at `C:\dev\flutter`, shares Flet's Android SDK (`C:\Users\anilc\Android\sdk`, API 34-37), licenses OK.
  - Honor VKJ-NX9 (wireless adb): logcat was blocked → `flutter run` hung after install. Fixed by enabling logs on the
    phone; hot reload + logs work. Keep "Select debug app" = none ("Waiting for debugger" otherwise).
  - Device → dev backend: `tool/adb_reverse.ps1` (device localhost:8000 → PC port 80), lost on every reconnect;
    VS Code F5 "Line Up (dev backend)" runs it first (local `.vscode/`, git-ignored).
  - [x] Emulator: `hello_test` runs and hot reload works (first install may time out on a slow first boot; re-run).
- [x] **0.5** `mobile_lineup/` skeleton (M) · after 0.3, 0.4 — checked on the Honor phone over USB (`adb reverse`):
  consent → guest → home, "Sunucu: ok"
  - Flutter 3.50 project, applicationId `tr.com.appmanager.lineup` (final, 2026-12-11), label "Line Up".
    Packages: flutter_riverpod 3, go_router 18, dio 5, flutter_secure_storage 11, material_ui (Material moved out of
    the framework in Flutter 3.47: import `package:material_ui/material_ui.dart`, not `flutter/material.dart`).
  - `config.dart` (debug → `http://10.0.2.2`, release → production, `--dart-define=API_URL`); debug-only cleartext HTTP.
  - `ApiClient`: Bearer token, on 401 renew once (refresh → guest re-login) and repeat; Turkish `detail` → `ApiException`.
  - `SessionController` (AsyncNotifier): stored session → `/auth/me/` (pending texts → consent) else legal texts → guest.
    Router redirects follow it: `/` (loading/error + retry), `/consent`, `/home` (mode placeholders + server health).
  - Production check with `flutter run --release` after the server deploy (Phase 9).
- [x] **0.6** Plugin proof (M) · after 0.5 — checked on the Honor phone: rewarded test ad (reward callback) and
  `send_test_push lineup` (foreground on the dev screen + background in the system tray)
  - Firebase project `lineup-53c97` (Analytics off); `google-services.json` + `backend/secrets/firebase-lineup.json` git-ignored
    (secrets also docker-ignored; the container reads them through the `./backend:/app` mount).
  - Backend: shared `notifications` app (`fcm.send(app, ...)`, a firebase_admin app per client slug), `send_test_push`.
  - Mobile: google-services Gradle plugin 4.6.0, firebase_core / firebase_messaging (token via `register()` +
    `onRegistered`; `getToken` is deprecated), google_mobile_ads with Google's TEST app id + rewarded test unit;
    debug-only "Geliştirici araçları" screen (`/home/dev`), subscribes to topic `lineup-dev`.
  - AdMob **test** rewarded ad shows and the reward callback fires.
  - Firebase project + `firebase_messaging` token; a management command (firebase-admin) sends a test push that arrives.
  - Done when: both work on a real device in a debug build.
- [x] **0.7** Close the phase: `docs/FLOW_lineup.md` updated, pushed. Server deploy moved to the end (Phase 9, by request).
- Phase 0 done 2026-11-21. FCM note: `register()`/`onRegistered` needs manifest meta-data
  `firebase_messaging_installation_id_enabled=true`; the dev backend image must be rebuilt after requirement changes.

## Phase 1: Card pool + engine + Timeline (first playable)
- [x] **1.1** `lineup_cards` models + admin (M) — migration 0001 applied on dev; one-off checks 26/26 (model rules,
  approval, values, admin pages) + 4/4 (admin save path), all rolled back
  - `Attribute`, `CardType` (+ attribute schema), `Card` (`is_demo`, `external_key`, `extra`), `CardValue` (number | date + precision), `Tag`.
  - Admin: value inlines, filters (type/status/tag/popularity), bulk approve/reject; schema validation before approve.
  - Done when: a new type (e.g. "Futbolcu" with "transfer ücreti") is defined in admin only, no code change.
  - Built: `values.py` (pure: partial dates as year/month/day ints, negative year = MÖ, precision, Turkish number/date
    display), `CardTypeAttribute` (required/order) + `CardTypeField` (display fields → `Card.extra`), `Tag` tree.
    `services.py`: `approval_problems` (blocking, incl. Turkish title required) / `review_warnings` (popularity < 20,
    no source, demo),
    `set_status`. Admin: type's extra fields as inputs, value choices limited to the type, card type read-only after
    creation, approve/reject/staging actions, approval re-checked after inline save, review column ⛔/⚠.
- [x] **1.2** Demo seed `seed_lineup_demo` (S): 60 approved demo cards (İl: nüfus/yüzölçümü + Bölge; Olay: tarih;
  Film: tarih + Yönetmen) with FICTIONAL names and random values (seeded, idempotent), ties for 1999, `--purge`.
- [x] **1.3** Admin import (M/L) — check 19/19 (rolled back). Large files are synchronous for now (max 5000 rows);
  move to Celery when a real source needs it (Phase 7).
  - Per-type xlsx template generated from the schema → upload → dry-run preview with per-row errors → confirm →
    upsert by `(card_type, external_key)` into staging. `CardImport` record keeps the report; large files run in Celery.
- [x] **1.4** Engine core + tests (M) — `lineup_games/engine/` (values.py, decks.py, timeline.py), 33 tests OK
  (`python manage.py test lineup_games`). Wrong card = life lost + card discarded; deck = target + lives (13).
  - DTOs, comparison with precision + ties, seeded RNG, base generator (popularity threshold, min gap, category mix),
    `TimelineGenerator`, slot validation, lives (3), win (line reaches 10 cards).
  - Done when: tests pass; same seed + pool → same deck.
- [x] **1.5** `lineup_games` runs + API (M) — `/api/v1/lineup/games/runs/` (GET playing + recent, POST start),
  `runs/<id>/`, `runs/<id>/moves/` {slot}; end-to-end check 19/19 (rolled back).
  - `Run` (mode, seed, params, frozen deck ids, lives, score, `dealt_at`, status), `Move` log; start / state / move.
    Row lock against double submit. Done when: API E2E; no unrevealed value ever appears in a response.
- [x] **1.6a** Mobile Timeline: tap-a-gap placement, correct/wrong feedback (color + haptics), end screen (M) —
  checked on the Honor
- [x] **1.6b** Mobile Timeline: drag & drop with auto-scroll (M) — checked on the Honor
- [x] **1.9** Move timer removed (S, 2026-11-22, by request): engine/API/mobile countdown, `Move.timed_out` dropped
  (migration 0002), `LINEUP_MOVE_*` settings gone; engine tests 31 OK, API check 5/5 (rolled back).
  `elapsed_ms` capped at the column limit (a run can be resumed weeks later).
- [x] **1.7** "Hata bildir" on a card (S) — result banner button + long press on a line card; checked on the Honor
- [x] **1.8** `docs/FLOW_lineup.md` updated (card pool/import + timeline run diagrams).

## Phase 2: Streak mode + energy
- [x] **2.1** Engine streak + tests (S/M) — `engine/streak.py`: higher/lower, ties (also precision ties) accept both,
  1 life, `can_continue` / `resume` (max 1 per run; the API for it comes with the reward in 5.1). Revealed card always
  becomes the open card. `decks.streak_deck`: up to 60 cards, famous cards first, gap to the previous card shrinks
  (positions 1-5 easy gap, 6-15 normal, then none; farthest card when none fits). Statuses moved to `engine/status.py`
  (+ `abandoned`).
- [x] **2.2** Energy (S) — `engine/energy.py` (settle / spend / grant / next_at / full_at / in_grace), `Energy` model
  (stored + since, created full), settings `LINEUP_ENERGY_MAX` 5, `_REFILL_MINUTES` 25, `_GRACE_DAYS` 3 (date_joined).
  1 point per Timeline/Streak start, spent in the start transaction under a row lock. Engine tests 52 OK.
- [x] **2.3** API (S) — `GET home/` (energy with seconds to next/full, playing run per mode, best streak, timeline
  wins); `POST runs/ {mode: streak}`; `moves/ {guess}`; `runs/?mode=`; starting a mode abandons its playing run;
  409 `no_energy` / `invalid_guess`. `Run.score` stored (migration 0003 fills old timeline runs), `continues_used`,
  `Move.guess`; Energy admin. Check 26/26 (rolled back).
- [x] **2.4** Mobile (M) — `features/streak/` (open card with value, swipe up/down or buttons, history, end panel with
  record + disabled "Reklam izle, devam et"), `home/energy_widgets.dart` (live countdown, "Enerjin bitti" dialog with
  disabled ad/Pro buttons), home tiles with resume/record, ⚡1 on start buttons. Checked on the Honor.
- Phase 2 done 2026-11-22.
- [x] **2.5** FLOW updated (energy + streak run diagram).

## Phase 3: Daily puzzle + share
- [x] **3.1** Engine (S) — `engine/daily.py`: 6 cards, 3 attempts; per position 🟩 right (inside the card's rank
  range, so ties accept either place) / 🟨 one place off / 🟥 further; solved = all right; `solution`.
  `decks.daily_deck`: normal difficulty (popularity ≥ 40, 4 years / 12% gap), else the whole pool; never dealt
  already sorted. Engine tests 61 OK.
- [x] **3.2** API (S/M) — `DailyPuzzle` (unique date + number, Europe/Istanbul, random playable attribute, frozen
  deck, created by the first request of the day), `DailyPlay` (user + puzzle unique, attempts with marks, status).
  `GET daily/` (cards in the current order, values + solution + share text only when finished, seconds to the next
  puzzle), `POST daily/attempts/ {number, order}` (409 `daily_expired` / `daily_over` / `invalid_order`; free).
  Home gets `daily`. Admin: puzzles with plays. Migration 0004; check 24/24 (rolled back).
- [x] **3.3** Mobile (M) — `features/daily/`: reorderable list (handle = instant drag, card = long press), marks of
  the last attempt stay on unmoved cards, attempt rows, result with values + "Sonucu paylaş" (`share_plus`),
  countdown to the next puzzle (reloads when it starts), home tile status. Checked on the Honor (play + share).
- [x] **3.4** FLOW updated (daily puzzle + share diagram).
- [x] **3.5** Feedback (S, 2026-11-22): new puzzle every morning at 07:30 Istanbul (`LINEUP_DAILY_RESET`, before it
  the previous day's puzzle stays; boundary check 6/6, API check 24/24 rolled back). Card report on the puzzle via a
  🚩 button, only on the result list (long press is the drag while playing; by request no report while playing).
- Phase 3 done 2026-11-22.

## Phase 4: Account linking + profile
- [x] **4.1a** Shared `accounts` (S, [shared]): `POST auth/guest/claim/ {email, password, username?}` turns the
  signed-in guest into a regular account (same row = same progress; email unique per app, Django password
  validators, username not `guest-...`), old sessions revoked, new token pair. Non-guest → 409 `not_guest`, so
  Saving is unaffected. Login on a new device = existing `auth/login/`.
- [ ] **4.1b** Google sign-in (server verifies the ID token; Google id per app), link to guest — **deferred by request
  (2026-11-22)**; email + password comes first. 2026-12-02: done as 10.7 (Google sign-in).
- [x] **4.2** Profile/stats (S) — `GET profile/`: Timeline played/wins/best, Streak played/best, daily played/solved/
  current + best solve streak/attempt distribution. `engine.daily.streaks` (consecutive puzzle numbers; today's open
  puzzle does not break it) + test (62 OK); home `daily.streak`. Check 22/22 with 4.1a (rolled back).
- [x] **4.3** Mobile (M) — session states `SessionNeedsLogin` (registered account without a session: logged out,
  frozen, expired → `/login`, never a silent new guest) and `SessionInactive` (`/inactive`: reopen or log out);
  `TokenStore.account` (login name; guest credentials dropped once registered). Screens: login (from the consent
  screen on a new device, from the profile for a guest with a warning, "Misafir olarak yeni başla"), profile
  (stats, legal texts, logout / freeze / delete with password; a guest confirms with its stored password), "Hesabını
  kaydet". Home: profile icon, 🔥 daily streak. Home/profile data follow the signed-in user. Checked on the Honor.
- Phase 4 done 2026-11-22 (Google sign-in deferred).
- [x] **4.4** FLOW updated (session: claim, login, inactive).

## Phase 5: Monetization
Built and checked with simulations (by request 2026-11-22); the store / ad accounts and the real end-to-end checks
are at the end (Phase 9: 9.1-9.3), because SSV callbacks and RevenueCat webhooks need the public server.
- [x] **5.0** Package name final: `tr.com.appmanager.lineup` (2026-11-22). Play Console app, AdMob app + rewarded unit
  (SSV callback URL), RevenueCat project → moved to 9.1 (by request).
- [x] **5.1** Shared `billing` (M, [shared]): `RewardIntent` (ask → ad custom_data → SSV grants once, unique
  transaction id, 30 min TTL, re-checked at grant), `admob.verify` (ECDSA P-256 over the query before `&signature=`,
  Google keys cached 24 h, refetched on an unknown key id), registry `register_reward(kind, check, grant)` +
  `set_daily_cap(app, n)` (like `support.registry`; Saving registers nothing). Endpoints `billing/rewards/`,
  `rewards/<id>/`, `admob/ssv/` (public, 200 on any valid signature, 403 otherwise), DEBUG-only `dev/rewards/<id>/
  grant/`. Lineup (`lineup_games/rewards.py`): `lineup.energy` (+1, refused when full / unlimited),
  `lineup.continue` (one continue per run, both modes), cap `LINEUP_DAILY_AD_CAP` 10/day.
  Engine: Timeline continue (`can_continue` / `resume`, 1 life, deck 13 → 14 so the continue never runs dry) + tests
  (65 OK). Account deletion also removes the user's store events.
- [x] **5.2** Mobile rewarded flows (M): `features/billing/reward_ads.dart` (intent → UMP consent → test ad with
  SSV options → dev grant in debug / poll the intent in release), "Enerjin bitti" ad button with ads left today,
  `ContinueOffer` on the Timeline + Streak end panels.
- [x] **5.3** Pro (M): `Entitlement` (key `pro`, expiry, source revenuecat/admin/dev; admin can give Pro to
  testers), RevenueCat webhook `billing/revenuecat/<app>/` (Authorization = `BILLING_REVENUECAT_WEBHOOK_SECRETS`,
  idempotent by event id, late events ignored, CANCELLATION keeps it until expiry, EXPIRATION ends it, TRANSFER
  ends the old user's). Lineup: Pro = unlimited energy, `POST runs/<id>/continue/` without an ad, daily archive
  (`daily/archive/`, `daily/?number=`, archive plays are `late` → no streak). DEBUG-only `dev/entitlements/`.
  Backend check 41/41 (signed SSV with a test key, RevenueCat events; rolled back, cache restored).
- [x] **5.4** Mobile Pro (M): Pro screen (status, benefits, debug-only Pro toggle), home Pro tile, archive screen,
  energy "sınırsız · Pro", Pro continue. Store purchase (`purchases_flutter`, restore) → 9.2 (needs the RevenueCat
  project + Play products). Checked on the Honor (after the fix: `set_entitlement` in its own transaction).
- Phase 5 done 2026-11-22 (store / ad accounts and real end-to-end checks in 9.1-9.3).
- [x] **5.5** UMP consent before the first ad + "Reklam gizlilik ayarları" in the profile where required; privacy +
  KVKK drafts updated for AdMob, Google Play, RevenueCat (abroad transfer). **Publishing them is a new version
  everyone re-accepts: run at release (9.3), or on dev to try the re-consent flow.** Have the texts reviewed by a
  lawyer before release (KVKK art. 9 abroad transfer).
- [x] **5.6** FLOW updated (rewarded ad + Pro diagram).

## Phase 6: Invite challenges + push
Decisions (2026-11-22): a challenge is made from a finished run (same deck, its score is the target); shared by
link / code and optionally sent to a username (push). Both modes; same rules for both sides (continue included).
- [x] **6.1** `lineup_social` (M): `Challenge` (6-char code without 0/O/1/I, one per source run, 7 days
  `LINEUP_CHALLENGE_DAYS`), `ChallengeInvite` (to a username → push + incoming list), `ChallengeEntry` (free challenge
  run on the same frozen deck, one per user, accept again = same run). `Run.is_challenge`: not resumed from home,
  not abandoned by normal starts, no records / stats. `lineup_games.signals.run_finished` → push the creator once.
  API `lineup/social/challenges/` (lists, create), `<code>/`, `accept/`, `send/`.
- [x] **6.2** Links (M): public page `/lineup/c/<code>` (who challenged, code, how to join; 404 page for unknown) and
  `/.well-known/assetlinks.json` served by Django for every client with `android_package` + `ANDROID_SHA256_<APP>`
  fingerprints (instead of an nginx file: config, not a file per server). Release fingerprint → 9.4.
- [x] **6.3** Shared `notifications` (M, [shared]): `DeviceToken` (token follows the last user who registered it),
  `POST/DELETE notifications/devices/`, `notify(user, title, body, data)` → Celery `send_push` after commit (only
  active accounts; dead tokens deleted). Check 28/28 (rolled back; pushes captured).
- [x] **6.4** Mobile (L): game screens open a given run (`?run=&challenge=`, providers per run id), end panel
  "Arkadaşına meydan oku" / "Sonucu gör", challenges list (incoming / played / sent, join by code), challenge screen
  (share, send to username, accept, results), home tile with new count; App Link intent filter + router keeps a link
  until sign-in; push: token registered for the signed-in user (moved on account change, removed on logout / freeze /
  delete), tap opens the challenge, SnackBar while open; local reminders (`flutter_local_notifications`, inexact):
  energy full, daily puzzle 07:30, switches in the profile. compileSdk 37 (plugin requirement), desugaring on.
  Challenges + pushes checked on two devices; local reminders and the invite link are tested 2026-11-23 (see top).
- [x] **6.5** FLOW updated (challenge + push diagram).
- Phase 6 done 2026-11-22 (reminder / link device check pending, by the user).

## Phase 7: Real data pipeline (deliberately last)
Decision 2026-11-22 (by request): **no live source connection.** The Wikidata adapter (sources, presets, page views,
monthly refresh) was built and then removed (migration 0004, its tables were empty); card data comes later as JSON
files through the same import pipeline. Kept: the automatic checks and the report.
- [x] **7.1** JSON import (S): `.json` upload (a list of cards or `{"cards": [...]}`; keys = template columns; numbers
  as JSON numbers or text, dates "1453" / "1453-05-29" / "-490", tags a list or comma text) next to Excel / CSV;
  per type JSON template (`{"card_type", "columns": {key: explanation}, "cards": [example]}`), "Şablon: Excel · JSON".
- [x] **7.2** Checks (M) in `importer.validate` (every format, warnings only): outliers (robust z > 5, log scale for
  positive numbers), duplicate titles (in the file or another external key), low popularity, future dates, no Turkish
  title, missing values. Popularity is given in the file (0-100).
- [-] **7.3** Monthly refresh: dropped with the live source.
- [x] **7.4** Report (S): `CardType.target_count`, "hedef" column, admin "Dağılım raporu" (approved vs target,
  staging / rejected / demo / non-Turkish counts, popularity buckets, value range per attribute).
  Check 15/15 (JSON parse / template / admin upload / apply / checks / report; rolled back).
- [~] **7.5** Purge demo cards: done by `load_lineup_sets --reset` (7.6), waiting for the user to run it on the dev DB.
  The production DB was never seeded (report: demo 0).
- [~] **7.6** First real card sets (2026-11-24, by request), `backend/lineup_cards/datasets/`:
  `build_sets.py` (dev tool, run by hand; the app never connects to the sources) writes one JSON per set in the
  import format + the card type definition; `manage.py load_lineup_sets [sets] [--reset] [--dry-run]` ensures the
  types / attributes / fields, runs the import pipeline (validate, apply, CardImport record), sets per-value sources
  and approves. `--reset` deletes every card, card import, daily puzzle (+ plays) and challenge, and abandons runs
  being played (frozen decks would answer `card_missing`).
  - İl (81): population 31.12.2025 from TÜİK ADNKS (nip.tuik.gov.tr; the 81 add up to TÜİK's 86 092 168), area
    from Harita Genel Müdürlüğü's 2026 province areas (TÜİK publishes density only). Popularity from population.
  - Futbolcu (35): Süper Lig players with 100+ league goals (English Wikipedia list, table updated 9 May 2026, cites
    Mackolik; revision pinned), clubs with goals as a display field, club tags (a Galatasaray-only set is a tag
    filter). Active players' goals change: rebuild.
  - Film (25): IMDb rating (official dataset title.ratings) + year (Wikidata earliest publication date) on the shared
    `date` attribute, director, Turkish title from Turkish Wikipedia. **IMDb data is licensed for personal /
    non-commercial use only: license it or drop the rating before release (9.x).**
  Check (rolled back): reset + load 141 cards all approved, no warnings; timeline easy/normal/hard and streak start on
  all 5 attributes, daily puzzle builds: 21/21.

## Phase 8: Visual design (dedicated phase)
Design canvas (claude.ai artifact, private): 3 directions per game. Choices (2026-11-23): daily puzzle = "Gece" layout
(attempt grid + value axis) on the light theme; Zaman Çizgisi, Seri and home = "Gündüz". Game by game, user tests each.
- [x] **8.0** Shared light theme `core/theme.dart` (palette `LU`, Space Grotesk headings/numbers + Inter via
  `google_fonts`, buttons / cards / app bar, `CircleIconButton`). Fonts are fetched at runtime and cached; bundle
  them as assets before release (9.x).
- [x] **8.1** Daily puzzle screen: header (#n · attribute, daily streak, archive), attempt grid (marks with icons, current
  row outlined), vertical value axis, cards lifted while dragging, "Kontrol et"; result card (grid, share, countdown)
  + solution list with values and report flag. Approved by the user (2026-11-23).
  Attempts raised 3 -> 5 by request (`engine.daily.ATTEMPTS`; home payload sends `max_attempts`, profile distribution
  follows the server keys). Old plays keep their stored status.
- [x] Fix (shared `core`): `/api/v1/health/` answered 500 since 9490a6e (its DRF decorators had moved onto the new
  `assetlinks` view), so the dev home screen showed "Sunucu: hata". Decorators restored; health 200, assetlinks 200.
- [x] **8.2** Zaman Çizgisi (user's spec, 2026-11-23/24): the line fills the screen, **highest value on top** (display
  only: the client sends `slot = len(line) - screen gap`); the new card waits at the bottom as a dark row with "?".
  Drag without a magnet (2026-11-24, by request): the card stays under the finger while the cards part smoothly
  where it would go (gap judged against the resting line, so it never flickers); letting go glides it into the gap
  (or back home) and places it (n cards = n + 1 gaps); the next card slides in at the bottom. The line rests centred
  in room for one more row, so a right card turns over exactly where it was dropped. The start card is dragged onto
  the empty line first (display only, the server already placed it). The whole line fits without scrolling (rows,
  then spacing, shrink). Placed card green until the next move; a wrong card simply disappears (no ghost, no banner),
  the lost heart pops. Committed 06484ba + f9898e7 (smooth drag). Tested by the user (2026-12-02).
- [x] **8.3** Seri: Gündüz layout kept (open card, up / down buttons around the swipe card); the previous-cards list is
  replaced by a value axis on the left: every revealed card spread evenly (highest on top), the open card's dot blue;
  no scrolling / re-centring (by request); value only when crowded. Revealed card green / red instead of a banner.
  Right column top-aligned, open and hidden cards with a fixed minimum height (nothing jumps between cards).
  Backend: `engine.values.sort_key` + `sort` in revealed card payloads (display order only), engine test added (66 OK).
  Committed 06484ba.
- [x] **8.4** Home (Gündüz, first screen): LineUp logo + profile button, energy box (a bolt per point), today's puzzle
  as the big blue card (number, streak, "Bugünün 6 kartını sırala" / continue / solved / lost, card shapes),
  Zaman Çizgisi and Seri side by side (record or the run being played, cost), challenges row with a red "n yeni"
  badge, outlined Pro row; guest note under the energy box. Server line kept as a small footer until release (9.0
  deploy check), dev tools link debug only. Backend: `cards` in the home daily payload. Tested by the user (2026-12-02).
- [x] Fix (2026-12-02, by request): daily puzzle highest value on top (axis, cards, attempt grid, solution; display
  only: the client reverses the server's lowest-first order both ways), share text squares in the same order.
- [x] **8.5** → moved to 10.8, done as 10.8e (2026-12-02): the remaining screens (profile, challenges, login, archive) in the same
  theme, done with the jeton / store screens (the Pro screen becomes the store).

## Phase 10: Jeton economy + Play Games sign-in (before Phase 9)
Decided 2026-12-02 (see Notes): no subscription; one currency "jeton" (code: `coins`) earned (ads, play) and bought
(packs); one-time "Plus"; Google sign-in (automatic prompt at launch), guest as fallback. Replaces the Pro subscription
of 5.3/5.4.
- [x] **10.1** Shared `billing` coin wallet (M, [shared]): `CoinWallet` (cached balance, the row is the lock),
  `CoinEntry` ledger (±amount, balance_after, reason, ref, unique `idem_key`), `CoinRate` (admin price override; rows
  made from the registered defaults on migrate). Registry `register_spend(key, price, label, check, apply)` /
  `register_earning(key, amount, label)`; `RewardRefused` → `Refused` (alias kept). Services `credit` (idempotent,
  negative allowed for refunds), `earn`, `spend` (lock → check → price → apply, all or nothing; 409
  `not_enough_coins` / `unknown_coin_use`). API `billing/coins/` (balance, prices, earnings), `coins/spend/` {key,
  ref} → {balance, spent, result}, `coins/history/`, dev `dev/coins/` {amount}. Admin: prices (editable), wallets,
  ledger (add = give / take via the service). Saving registers nothing (unchanged). Check 23/23 in a throwaway
  test database (production untouched).
- [x] **10.2** Earning (S): rewarded ad `lineup.coin` → earning `lineup.ad` (+1, shares the daily ad cap); today's
  puzzle solved `lineup.daily_solved` +1 (not archive plays), every 7th day of the daily streak `lineup.daily_streak`
  +3, `lineup.welcome` +5 on the first home load; all idempotent per user / puzzle. Home payload `coins`, daily attempt
  `result.coins_earned`. **2026-12-02 (user): solving the daily puzzle gives +3 jeton, nothing else; the puzzle has
  no ads and no paid help** (no extra attempts, no revealing): the 7th-day streak bonus is gone, `lineup.daily_solved`
  = 3 (its live CoinRate row set to 3, the `lineup.daily_streak` row deleted). Changed from the plan: the direct ad rewards `lineup.energy` / `lineup.continue` stay (one
  step for the player, no jeton detour); jeton is for joker / filters / archive. Check 11/11 in a throwaway test DB,
  engine tests 66 OK.
- [x] **10.3** Spending (M): registered spends (prices in admin) `lineup.joker` 1, `lineup.continue` 1,
  `lineup.archive` 1 (ref = puzzle number; permanent: the DailyPlay row is the unlock), `lineup.energy_refill` 3
  (to full); all through `POST billing/coins/spend/`, result = the updated run / number / energy. Joker:
  `timeline.hint` (valid gaps, ties → several) / `streak.hint` (`relation()` shared with guess) + 5 engine tests (71
  OK); `Run.jokers_used` + `joker_at` (one joker per card, `hint` in the run payload until the card is played),
  `Move.used_joker` (migration 0007). Records count joker and continue runs (by request 2026-12-02: a record set
  with jokers takes more jokers to beat); challenge payloads show `jokers_used` / `creator_jokers`. No joker in the daily puzzle (not a run). Archive list is
  open to everyone with `unlocked`; a locked number → 409 `archive_locked`. Check 29/29 in a throwaway test DB
  (demo pool).
- [x] **10.4** Filters (M): `GET runs/filters/?mode=&difficulty=` → topics (attribute, + card type when the
  attribute spans several types; free) with their tags (only tags that narrow the topic and keep ≥ 14 cards =
  `FILTER_MIN_CARDS` = a full Timeline deck; Timeline counts after the difficulty's popularity floor), each tag
  `unlocked` (Pro or `FilterUnlock`) + own `best`, `tag_price`. A tag includes its sub-tags. `POST runs/` takes
  `type` / `tag` (need `attribute`; 409 `filter_locked` / `not_enough_cards` / `filter_needs_attribute` /
  `unknown_tag`); `Run.filter_type` / `filter_tag` (migration 0008), `filter` in the run payload, challenge runs copy
  it (accepter plays without unlocking). Spend `lineup.filter` 5 jeton (ref = tag slug, permanent). Main records
  ignore tag runs (they have their own). Check 28/28 in a throwaway test DB. Live pool today: only Fenerbahçe (16) and
  Galatasaray (15) qualify (Süper Lig golü, not on Timeline easy) → more tags with cards = 10x.
- [x] **10.5** Plus (S): `services.plus_until` (key `plus`, no end for a store purchase; the old `pro` key still
  counts for admin / dev rows and the old mobile toggle until 10.8): unlimited energy, every tag filter, free
  continue (`runs/<id>/continue/`, 409 `plus_required`), daily archive; jeton spends refuse what Plus already
  opens. Payloads: `plus` (+ the old `pro` key until 10.8). Shared `billing` ([shared], Saving unchanged): no
  implicit entitlement key, a RevenueCat CANCELLATION with `cancel_reason` CUSTOMER_SUPPORT (refund) ends it now
  (lifetime too), `BILLING_REVENUECAT_ENTITLEMENTS` default `plus`, admin label "satın alma hakkı" (migrations
  billing 0003 / lineup_games 0009: labels only, no SQL). Check 13/13 in a throwaway test DB.
- [x] **10.6** RevenueCat consumables (S, [shared]): `CoinProduct` (app, product id, coins, on sale; admin-editable
  instead of a settings map; migration billing 0004). A NON_RENEWING_PURCHASE of a pack credits its coins once per
  store transaction (`rc:<app>:<tx>`), a refund (CANCELLATION + CUSTOMER_SUPPORT) takes them back once (balance may
  go negative → spending blocked); other products keep the entitlement path. `billing/coins/` lists the app's packs
  on sale. Saving unchanged (no packs). Check 15/15 in a throwaway test DB. **Packs to create in admin when the Play
  products exist (9.1).**
- [x] **10.7** Google sign-in (M, [shared] `accounts`; replaces Play Games / Recall, decided 2026-12-02, and 4.1b):
  `ExternalIdentity` (user, app, provider, subject = Google `sub`, email; unique per app + provider + subject and
  per user + provider; migration accounts 0006), `accounts/google.py` (ID token verified with Google's public keys,
  audience = the app's Web client id in `.env` `GOOGLE_OAUTH_CLIENT_IDS=lineup=<id>`, verified email required).
  `POST auth/google/ {app, id_token, accepted_documents?}` → user + tokens + `outcome`: `login` (known Google
  account), `claimed` (signed-in guest becomes this account: same row and data, username from the email, guest
  password unusable, other sessions revoked), `linked` (added to the signed-in account, or to the account with the
  same verified email), `created` (needs the legal documents, else 409 `consent_required`); 409
  `google_not_configured` (apps without a client id: Saving unchanged), `google_other_linked`; 401 `google_invalid`
  / `google_email_unverified`. Freeze / delete of an account without a password confirm with a fresh `id_token`.
  Admin: linked accounts inline on the user. Check 25/25 in a throwaway test DB (Google verification mocked).
- [ ] **10.8** Mobile (L), split below. Device testing waits until after 10.8e (by request 2026-12-02: code first,
  mobile debugging after the 8.5 screens).
  - [x] **10.8a** Google sign-in (`google_sign_in` 7, Credential Manager; `session/google_auth.dart`; build with
    `--dart-define=GOOGLE_SERVER_CLIENT_ID=<web client id>`, without it no Google buttons). Launch on a fresh device:
    Google first (a returning user signs in by itself, a new one sees "continue as ..."); a new Google account goes
    to the consent screen and is created on accept (expired token → guest); dismissed → consent → guest. Consent
    screen: "Google ile devam et" / "Misafir olarak devam et"; login screen: Google button (from a guest profile it
    claims the guest); profile: guest "Google ile kaydet", registered "Google hesabını bağla" / linked email;
    freeze / delete of a Google-only account confirmed by picking Google again; logout signs Google out (no auto
    sign-in next launch). `session/link_gate.dart`: `ensureAccount` (before buying: Google / email, else no buy).
    Backend [shared]: `UserSerializer` + `has_password`, `google_email` (additive, Saving unchanged).
  - [x] **10.8b** Store instead of the Pro screen (`billing/store_screen.dart`, route `/home/store`): balance +
    history (bottom sheet), rewarded ad for jeton (`lineup.coin`), packs from the server's `packs` with store prices,
    Plus = the RevenueCat current offering's **Lifetime** package (set it up so in RevenueCat, 9.1), every purchase
    behind `ensureAccount`; the server credits from the webhook, the screen polls the balance / Plus (~16 s, then
    "birkaç dakika içinde"). `billing/store_service.dart` (`purchases_flutter` 9; app user id = server user id;
    `--dart-define=REVENUECAT_API_KEY=goog_...`, without it buying is off). `billing/coins_data.dart`: coins /
    history providers, `CoinService.spend(key, target)` for 10.8c / d. Home: jeton chip in the header, Plus /
    store tile. Mobile reads `plus` (home, energy) instead of `pro`. Debug: +10 jeton, Plus on / off.
  - [x] **10.8c** Joker (`billing/coin_ui.dart` `JokerButton`, price from the server; `CoinService.spend`
    `lineup.joker` → the run with its `hint`): Timeline names the gap(s) in words ("“A” ile “B” arasına", ties: "ya
    da"), Streak names the answer and rings its button (equal: both). Continue: ad, or "N jetonla devam" (Plus stays
    free). No-energy dialog: "Enerjiyi doldur · N jeton". Not enough jeton → SnackBar with "Mağaza". Daily puzzle
    shows "+N jeton kazandın!" (`coins_earned`) and refreshes the balance.
  - [x] **10.8d** Filters (`filters/run_filters.dart`): "Konu seçerek oyna" under the difficulty cards (Timeline) /
    the start button (Streak) opens a sheet from `runs/filters/` (Timeline: difficulty segments): a topic plays at
    once (free), an open tag too (its own record shown), a locked tag asks to spend `lineup.filter` (for good) and
    then plays; not enough jeton → store. The run's filter shows next to the attribute; Streak "Yeni tur" keeps it.
    Archive: every past puzzle listed, locked ones show the price and open after a `lineup.archive` spend (or the
    store for Plus); `pro_required` handling removed.
  - [x] **10.8e** 8.5 done: theme tokens for the menu screens (Space Grotesk section titles, white rounded inputs,
    cards, dialogs, sheets) + `LuPage` / `SectionTitle` / `PanelGroup` (core/game_ui.dart; `GameHeader` got `back`).
    Profile (avatar panel, guest save box, grouped settings, stat panels), store (blue balance panel, grouped packs /
    uses), challenges (target panel, outcome box, jokers next to scores: `jokers_used`, `creator_jokers`), archive,
    login, account save, consent, frozen account. Backend: `pro` keys dropped from the home / energy payloads;
    [shared] billing: no `pro` default (Entitlement.key required, migration billing 0005 = no SQL; dev entitlement
    endpoint needs `key`).
  - [x] **10.8f** (approved 2026-12-02) data migration lineup_games 0010: Line Up `pro` entitlements → `plus` (the
    one live admin row; end date / source kept), then `LEGACY_PRO` dropped from `plus_until`. Live: 0 `pro`, 1 `plus`
    (no end, active), `plus_until` reads it; engine tests 71 OK.
  - [x] **10.8g** Device test of 10.8a-e, then fixes. Done so far (2026-12-02): Flutter 3.50.1 (Dart 3.14.0)
    installed at `C:\Users\anilc\flutter\3.50.1` (3.47.9 has Dart 3.13, too old); `flutter pub get` (google_sign_in
    7.2.0, purchases_flutter 12.1.0 → `Purchases.purchase(PurchaseParams...)`); `flutter analyze`: no issues;
    `flutter build apk --debug` compiles (with `ANDROID_HOME=C:\Users\anilc\Android\sdk`, the Flet SDK; Gradle
    added build-tools 36, platform 37, CMake 3.22.1 there). The real `android/app/google-services.json` (Firebase
    `lineup-53c97`, git-ignored) is not on this PC: the compile check used a throwaway placeholder, deleted
    afterwards. Device test needs that file (Firebase console → Project settings → Android app).
    Device tests use the live server on port 80 (`tool/adb_reverse.ps1`: device 8000 → PC 80; user's decision
    2026-12-02: no other port / localhost service; test data is reset before release, 9.5). Live DEBUG is off, so
    the debug-only dev buttons (+10 jeton, Plus, ad grant) answer 404 there.
    Impact check of the SDK change: Saving's Flet pins Flutter 3.47.9 (`~/flutter/3.47.9`, PATH has no flutter) →
    untouched; global `.flutter_settings` unchanged; Line Up's lock only gained the new packages (the project was
    created with 3.50.1, `.metadata`); AGP 9.3.1 / Kotlin 2.4.20 / Gradle 9.5 build without warnings; merged
    manifest: minSdk 24, target 36, new `com.android.vending.BILLING` (RevenueCat) and `USE_BIOMETRIC` /
    `USE_FINGERPRINT` (Credential Manager; normal permissions, no Play declaration). `dart format` of SDK 3.50 uses
    the new tall style and would rewrite ~40 untouched files: format only edited files.
    **Device run (2026-12-02, Redmi 10C, Android 13, live server):** MIUI blocks `adb install`, injected taps and
    `pm clear` (they need "USB debugging (security settings)", which needs a SIM): the app is installed with
    `pm install` from /data/local/tmp, and an integration test drives it (`integration_test/app_flow_test.dart`,
    `tool/device_flow.sh`: builds, installs, runs, screenshots at every `LUTEST SHOT`). Final run 8/8 steps, 0 issues:
    consent → guest, store + history, Timeline joker hint + jeton continue, Streak joker (answer ringed), filters
    (locked tag refused without jeton, unlocked for 5 and played), daily attempts, archive unlock, profile,
    challenges. Fixed on the way: portrait lock (manifest), SnackBars with an action stayed forever (Flutter 3.50
    `persist`), ListTiles in `PanelGroup` without a Material, long continue labels, duplicated consent subtitle,
    Streak header without the tag name. The test guest `guest-96c392ebaaf2` got +20 jeton from the shell (reset in 9.5).
    **Streak without the value axis (user 2026-12-02):** full-width open card, the hidden card fills the rest and is
    thrown up / down (buttons stay); when a run ends a "Serinin kartları" page shows every revealed card on a
    timeline (highest on top, #order, the missed card red; also from the end panel). Backend: a finished Streak run
    sends its whole history (8 while playing). Device run 8/8, 0 issues.
    Test APK for the user: debug build against production (`mobile_lineup/build/test-apk/`). Release builds and
    `flutter test` can't run on this PC: Windows Application Control blocks gen_snapshot / flutter_tester. The test
    guest got +20 jeton a second time (reset in 9.5).
  - [x] **10.8h** No lives (user 2026-12-03): a mistake stops the run (Timeline and Streak), continue up to 3 times per
    run for 1 jeton (also ad / Plus; one shared count). Engine `LIVES` gone, `MAX_CONTINUES` 3, Timeline deck 14 → 13;
    `Run.lives` dropped (migration 0011); payload `max_continues`, finished Streak runs send `missed` ids. Mobile: coins
    instead of hearts in the header, compact offer ("N jetonla devam et", "Reklamla", "Turu bitir"), the discarded
    Timeline card with its value; the Streak timeline page opens only when the run is really over, every missed card
    red. Engine tests 70 OK, throwaway check 22/22 (test DB), analyze clean, debug APK builds. Not seen on a phone yet
    (none connected).
    Compat key `lives` in the run payload (older test builds): drop before release. Known limit: a challenge's
    result push goes out at the first mistake, before a continue.
- [x] **10.9** FLOW updated (jeton, Plus, Google sign-in): with 11.8.
- 10x → became Phase 11 (2026-12-03). Real card sets come later (during the 14-day closed test), by
  `docs/CARDS_lineup.md`.

## Phase 11: 12-card decks, two jokers, monthly Plus, own decks (approved 2026-12-03)
Rules: CLAUDE.md rule 8, `docs/CARDS_lineup.md`. Done in one go by request; pushes nothing; live-server care.
- [x] **11.0** `docs/CARDS_lineup.md`; CLAUDE.md rules.
- [x] **11.1** Engine + tests (81): `allocate.py`; Timeline 9-card line / 12-card deck, swap, continue places the missed
  card (scores), sections; Streak swap (`open_index`), plain shuffle; difficulty gone.
- [x] **11.2** Catalog: `Category`, `Deck`, `Card.deck`, `Card.subject_key`, admin, import columns, demo decks (1-12)
  (`seed_lineup_demo` run on the live server 2026-12-03: 6 decks / 72 cards). Migration `lineup_cards.0005`.
- [x] **11.3** Game + sale API: scopes (`lineup_games/catalog.py`), `DeckUnlock`, `lineup.deck` / `lineup.swap`, joker
  limits, `games/catalog/`, `runs/<id>/give-up/` (a stopped run counts as finished for challenges only after it, or with
  no continue left); [shared] billing: `register_spend(price_for=)`. Migration `lineup_games.0012`. Category bundle: later.
- [x] **11.4** Mobile: `features/catalog/` (start buttons, category › deck › attribute, buy), two jokers (`JokerBar`), no
  difficulty; `features/filters/` deleted; challenge screens show jokers + continues.
- [x] **11.5** Plus as a monthly subscription: daily gift +5 (`games/gift/`), daily puzzle x2, ads hidden with Plus, store
  texts, restore; the offering's Monthly package.
- [x] **11.6** Own decks backend (`custom_decks.py`): typed cards, one attribute, 4-200 cards, sections of at most 9,
  in-app deck invites (preview / accept / decline / revoke), report (`lineup.custom_deck`) + block, admin "gizli".
- [x] **11.7** Own decks mobile (`features/own_decks/`): list, editor, detail / preview, invites; shared summary page.
- [x] **11.8** FLOW, APK `mobile_lineup/build/test-apk/LineUp-test-2026-12-03d.apk` (debug, production API).
  Offline packs: Phase 13.
- Checked 2026-12-03: engine tests 81 OK; throwaway test-DB check 116 OK (allocation, locked / bought decks, joker limits,
  4th continue refused, last-card continue wins, challenge same deck, gift once, expired Plus, invites, blocks, admin
  pages); `makemigrations --check`, `flutter analyze` clean.
- **Device run (2026-12-03, Redmi 10C, live server), 3 flows, all steps pass in the last run:** `tool/device_flow.sh`
  (general), `tool/device_flow2.py OUT BUDDY_JSON` (`phase11_flow_test.dart`: Plus, own decks + sections, invites and
  blocks with a second player, deck run by dragging, challenges both ways, joker / continue limits, deck purchase, no
  jeton, offline, background, deep link, Plus expired) and `--target integration_test/account_flow_test.dart` (guest,
  claim, logout / login, freeze, deletion + cancel, no server, font 1.3; puts the phone's own guest back). Normal build:
  cold start keeps the session and both open runs, a cold invite link opens its challenge.
  Fixed: "Sonucu gör" left a stale challenge page with a dead button; "rekor" shown without one (own decks,
  challenges; payload `new_record`); buy dialog without the balance; editor error hidden under the keyboard; unfriendly
  date / number errors; edit / invite offered without Plus; truncated helper texts; section message too long on screen;
  large fonts (text scale capped at 1.3, fixed-height cards at 1.1).
  Not tested: push (no Firebase key on this PC: `backend/secrets/` is empty), rewarded ad (native screen, taps blocked by
  MIUI), purchases, Google sign-in (no client id in the build). Known: legal texts show raw markdown (5.5 / 9.3).
  Left on the server for 9.5: guests `guest-96c392ebaaf2` (97 jeton) and `guest-f1cfe07b36ad` (second player),
  `test_1796319639` (deletion pending until 2027-01-02); Plus of both players is off again.
- [x] **11.9a** Play categories (2026-12-10 by request): runs only on a 3rd level category (owned decks) or
  "Rastgele" (top of every category list, random play category below the branch, paid decks too); decks bought on
  the play category page, never played alone; no free decks (the 12 price-0 decks reset); `Category.is_active` /
  `Deck.is_active` switches in admin; `Run.scope_random` / `play_category`. Rolled-back live check: all 68 play
  categories, random per branch, locks, inactive hiding. APK: `mobile_lineup/build/test-apk/LineUp-test-2026-12-10-kategoriler.apk`.
  Same day: "Rastgele" asks "Destelerim" / "Tüm desteler" (`owned_only`, `Run.random_owned`), sits as the first row
  of a play category's deck list; restart icon on a running Timeline / Streak run. APK:
  `LineUp-test-2026-12-10b-rastgele.apk`. Then the "Oyna" button removed (Rastgele is the only start), records per played play category: `LineUp-test-2026-12-10c.apk`.
  Open: device test of the new catalog; a topic under several play categories; deck series display.
- [x] **11.9b** Store redesign (2026-12-10 by request, design canvas 7RpUXBZZkpf1ADaVSPjbTD, option "C"): dark Plus
  card first, "Yeni desteler" (4 decks, not owned first, newest), "Jeton al" (packs, ad, daily puzzle), footer price
  line; "Tüm desteler" (`/home/store/decks`): search, main category chips, owned first, then for sale; a deck opens a
  preview sheet (path, attributes, 12 card titles alphabetically, no values; buy) from `GET games/catalog/decks/<slug>/`;
  catalog decks carry `added`. Home: Plus shown only as a "PLUS" badge on the energy bar. Jeton packs are not
  defined in admin yet (`CoinProduct`). 2026-12-11 device test (`integration_test/store_flow_test.dart`: store,
  preview, Tüm desteler search / chips, Rastgele dialog, restart icon, play category page): all pass after fixes
  (Plus perks on large fonts, price chip width, Turkish order of preview cards). APK on the phone:
  `LineUp-test-2026-12-11-magaza.apk`. `app_flow_test` still looks for the old "Line Up Plus" title (obsolete).
- [x] **11.9c** Card export / import round trip (2026-12-11 by request: change decks on live through Excel):
  `export_lineup_cards` (xlsx: Desteler + one sheet per card type + "açıklama"; `kaynak:<attribute>` value sources;
  json: datasets format) and `import_lineup_cards <file> [--apply] [--warnings]` (preview by default, one transaction:
  decks by slug + missing categories, cards through the import pipeline, deck / status / sources authoritative, rows
  never delete cards, touched decks re-checked and (un)published). Full export: 3321 cards, 68 types, 277 decks;
  re-import of the unchanged file = no changes. Files in `backend/exports/` (git / docker ignored).
- [ ] **11.9** Play categories + topics (decided 2026-12-04, CLAUDE.md): backend (start run / catalog: an upper
  category picks a random play category, records per play category / topic / deck), admin publish check, mobile
  labels, engine tests. Model notes: play category = depth 3 (no flag; admin refuses decks above depth 3 and
  topics below depth 4) + `common_attributes` (M2M `Attribute`, on depth-3 categories); topics under several parents need a second link, e.g. `Category.also_under` (M2M to play categories)
  next to the tree `parent` (catalog lists the topic under each; scope queries collect decks through both links and
  de-duplicate); publish check: a deck has the common attributes of every play category its topic is under; `Run`
  records keep `scope_category` (play category or topic). Deck series: `Deck.series` (e.g. a `DeckSeries` FK with the
  shown name, price and order; all decks of a series bought together, catalog shows one entry with the total card
  count, a run on it splits over its decks; publish check allows fewer than 12 only on the series' last deck).
  Clock values (Gün doğumu) are stored as numbers (minutes); no new value type. Math expression cards (Bilim >
  İşlem sıralama): generated by a script in `datasets/` with exact arithmetic (`Fraction`), result stored as a plain
  number; the expression is the card title (Unicode ², √, ×, ÷), the power form (`2¹³`) goes to `extra` for the reveal;
  check that large results (2⁴⁰) fit the number field and display well. Age display (Spor, 2026-12-07): birth date
  stays the stored value; an attribute flag (e.g. `display_as_age`) makes the server show the age on the day the run
  starts (frozen on the run, Europe/Istanbul) and judge on that age, so equal ages accept either order. Card images
  (2026-12-07, CARDS §6): `Card.image` (upload or stored file), `image_credit` (shown only when the license asks for
  attribution, e.g. in the long-press menu), `image_kind` own / representative; emoji stays the fallback; the line
  card shows the image on the left and the value on the right (design canvas 6mR91PT1pZZ5icE5snvsoL). **After** the card hierarchy and card collection are finished (`docs/HIERARCHY_lineup.md`); then the real
  decks are loaded.
- [x] **11.10** Card collection, full plan (started 2026-12-08 by request: Opus agents, no approval per deck, written
  straight to the DB in tree order, before 11.9). Tracking, set list and the shared attribute registry:
  `docs/COLLECTION_lineup.md`. One JSON set per play category in `lineup_cards/datasets/`, loaded with
  `load_lineup_sets <set>`; full 12-card decks publish on load. Until 11.9: shared topics sit under one parent only,
  series show as separate decks (İller's 9-card last deck stays unpublished), no age display, no images.
  2026-12-09: all sets loaded; device check (catalog_flow_test + a rolled-back server run of every deck / category /
  mixed scope: all fine). 2026-12-10 by request: demo catalog purged on the live DB; one deck per main category made
  free (price 0, the most popular deck). Open: finish the device walk of the remaining main categories.
- 9.5 additions: drop the unused `Run.difficulty` / `filter_*` columns, `FilterUnlock`, the `lives` compat key.

## Phase 13: Offline play (started 2026-12-11, before the first AAB)
Rules (approved 2026-12-11, revised the same day): only owned decks (bought or free) and, for Plus, own decks are
downloaded (encrypted store); runs play on the phone and cost no energy; jokers / swaps / continue spend jeton (the
balance the phone knows of; nothing earned offline, no ads); runs are uploaded when over and online, replayed by the
server and then count like online runs (record, challenge). Daily puzzle and store stay online. The pack is the one
exception to "values never before the move" (owned cards only).
- [x] **13.1** Backend `GET games/offline/` (`lineup_games/offline.py`): owned decks with values, play categories,
  attributes, Plus own decks; `?version=` answers `unchanged`. Checked: 3 decks = 12 KB, 0.5 s.
- [x] **13.2** Mobile `features/offline/`: pack sync on home (stored per user in SharedPreferences, refreshed after a
  deck purchase), `OfflineGames` = the engine on the phone (same run JSON, ids `off-…`, so Timeline / Streak screens
  are reused; 9-card sections for long own decks), "Çevrimdışı oyna" screen (Rastgele, play categories, own decks,
  attribute + mode). Entry: home / start screen when the server can't be reached. Unit tests
  `test/offline_games_test.dart` (7, pass); `flutter analyze` clean.
- [x] **13.3** Revised rules: `POST games/offline/runs/` (`offline.upload`: ownership check, engine replay of the
  events, jeton taken once per event, idempotent; always charged, the balance may go below zero (2026-12-11: closes free
  jokers from a stale offline balance; the phone also takes every balance read online); `Run.offline_id`,
  migration 0016 applied); the pack answer carries jeton balance, offline prices and records. Mobile: `OfflinePlay`
  (`offline_sync.dart`) keeps pack + runs in flutter_secure_storage, uploads a run when it ends (then shows the
  server's run: record, challenge) or at the next home sync; jeton screens fall back to the offline balance. Checked:
  11 Dart tests; 300 random Dart runs (jokers, swaps, continues, own deck sections) replayed on the server in a
  rolled-back transaction: 0 differences in status / score / jeton; foreign cards and illegal events refused.
- [x] **13.4** Device test 2026-12-11 (Redmi, live server; `integration_test/release_flow_test.dart` with
  `tool/device_flow2.py OUT --target ...`, no buddy needed; host commands `prepare_release`, `offline_runs`,
  `launcher`): Kum theme screens, Timeline rules (goal 8 / line 9, show-place joker places the card by itself, swap,
  continue places the missed card, won 8/8), Streak rules, own deck rules dialog, username change (after saving the
  guest account), offline run with joker / swap / continue then upload (server: won 8, 1/1/1, jeton 200 -> 197),
  launcher icon. All steps pass. Fixed on the way: username dialog disposed its controller while closing;
  coins / home providers used `ref` after an await.
- [x] **13.5** 2026-12-11 by request: tap a card to see it whole (title, subtitle, details; tap anywhere closes).
  Joker stock: `JokerStock` (migration 0017, applied), packs `lineup.joker_x1/x5/x10`, `lineup.swap_x1/x5/x10`
  (default 1 / 4 / 7 jeton, admin), a held joker is used before jeton (price 0, online and on offline upload); run /
  home / offline payloads carry `jokers`. Mobile: jokers are plain emoji with a held-count badge (a jeton when none),
  store section "Jokerler"; Timeline direction labels and Streak guess buttons in the card's orange. Device flow
  passes (card preview, packs, held joker used offline, server stock 4/0 after upload).
- [x] **13.6** 2026-12-11 by request: first-launch intro (`features/home/intro_screen.dart`, 5 pages, once per device,
  profile "Nasıl oynanır"). Closed test mode: `.env` `LINEUP_CLOSED_TEST=true` (**on in the live `.env` now**):
  everyone has Plus, jeton is topped up to `LINEUP_TEST_COINS` (500) when below half ("Test jetonu"); store says so.
  **Set it to false before production** (no app build needed).
- Release build: `mobile_lineup\packaging\build.ps1 aab <n>` (Docker, like Saving: Smart App Control blocks
  `gen_snapshot.exe` here). Upload key `~\keys\lineup\` (+ `android/key.properties`, git-ignored). First AAB has no
  Google sign-in / ads / purchases (9.1 ids missing): `~\keys\lineup\defines.json` adds them later.

## Phase 9: Release
- 2026-12-11 theme "Kum" chosen from 5 samples (design canvas "Line Up tema renkleri"): warm paper ground #F6F1E8,
  deep blue primary #1F4FD1, the logo's orange #E8701F for the card in hand (`LU.hand` / `LU.onHand`, ink text),
  warm greys (`LU.faint`). Not seen on a device yet.
- 2026-12-11 release prep (by request; AAB and app icon later, IMDb rating stays): fonts bundled
  (`assets/google_fonts/`, no runtime fetch, OFL on the new "Açık kaynak lisansları" profile row); legal texts
  updated for Google sign-in, jeton / purchases, monthly Plus, push, challenges, own decks (committed, **not
  published**: 9.3); `docs/PLAY_STORE_lineup.md` (Play forms) and `docs/store/lineup/listing.md` (listing draft).
  Waiting: user's bank account + Play payments profile (GVK 20/B), package name, store title. Open before release:
  UGC terms acceptance before creating an own deck; Google sign-in usernames come from the email's local part and
  are public in challenges (random name or editable username). 9.5 inventory (2026-12-11, live): 8 Line Up users
  (5 guests, 3 registered, all test), 89 runs, 7 deck unlocks, 2 own decks, 6 challenges, 116 jeton entries,
  4 entitlements, 11 daily puzzles; no demo cards. **Done 2026-12-11 by request:** all 8 Line Up users deleted with
  their data (774 rows; card pool, daily puzzles and Saving untouched), unused `Run.difficulty` / `filter_*` columns
  and `FilterUnlock` dropped (migration 0015). Also done: Google sign-in names are random (`oyuncu123456`), registered
  users change their username in the profile (`POST auth/me/username/`, shared), own-deck content rules accepted
  before the first deck (stored on the device). Logo directions: design canvas 35isimyQQ6ghN5CXcfs2HB (A Basamak,
  B Zaman çizgisi, C Yelpaze, D L harfi); **C chosen**: `mobile_lineup/tool/make_icons.py` makes the adaptive icon
  (vector foreground on #E8701F), legacy mipmaps, splash (pre-12 layer list, Android 12+ `values-v31`), Play icon
  and feature graphic (`docs/store/lineup/`). Payments profile created 2026-12-11; IBAN on Monday.
- [ ] **9.0** Server deploy (deferred from 0.7 by request; run when the user decides):

```powershell
# Production server (home server), after the push:
#  1) copy the Firebase key by hand (never via git), e.g. USB stick / scp:
#     dev PC  backend/secrets/firebase-lineup.json  ->  server  <repo>/backend/secrets/firebase-lineup.json
#  2) on the server, in the repo folder:
git pull
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py bootstrap          # registers lineup + publishes its legal texts
docker compose exec web python manage.py send_test_push lineup --title "Sunucudan"   # FCM key check (any device)
#  3) dev PC: VS Code F5 "Line Up (production, release)" (or: cd mobile_lineup; flutter run --release)
#     Expect: consent -> guest -> home, server line https://appmanager.com.tr/api/v1 "Sunucu: ok".
#     (Release builds hide the dev tools; the guest is a NEW account on the production DB.)
```

- [ ] **9.1** (user) Play Console app `tr.com.appmanager.lineup`, AdMob app (replace Google's TEST app id in
  AndroidManifest) + rewarded unit with SSV callback `https://appmanager.com.tr/api/v1/billing/admob/ssv/`
  (AdMob "Verify URL" → 200), RevenueCat project + Play service credentials, entitlement `plus`, products: 3 jeton
  packs (consumable) + Plus (monthly subscription, 11.5; the offering's Monthly package), Google OAuth clients (Web: its id → server
  `.env` `GOOGLE_OAUTH_CLIENT_IDS=lineup=<id>`; Android: package + upload and app signing SHA-1) + consent screen,
  webhook `https://appmanager.com.tr/api/v1/billing/revenuecat/lineup/` with an Authorization value =
  server `.env` `BILLING_REVENUECAT_WEBHOOK_SECRETS=lineup=<value>`.
- [ ] **9.2** Mobile purchases: `purchases_flutter` (appUserID = our user id), offerings on the store screen, restore
  (Plus only; jeton lives in our ledger);
  release build with `--dart-define=ADMOB_REWARDED_UNIT=...` (+ the RevenueCat public key). Real SSV + webhook test
  on an internal-test build.
- [x] **9.3** (done 2026-12-11 by request: privacy + kvkk v2 live) `publish_legal_documents lineup` on the server (ads / in-app purchase / Google sign-in texts, 5.5).
  Terms of use (`terms`, new kind in shared `accounts`, migration 0007; Saving has no file, unaffected) written
  2026-12-11 in `legal_texts/lineup/terms.md`, not published yet (publishing asks every user to accept it).
- [ ] **9.4** App Links: Play Console > App signing SHA-256 → server `.env` `ANDROID_SHA256_LINEUP=...`; check
  `https://appmanager.com.tr/.well-known/assetlinks.json` and that an invite link opens the release app directly.
  Play Store link on the invite page.
- [ ] **9.5** Reset Line Up test data on the live server before release (device tests run against production on
  port 80 by request, 2026-12-02): test users (guests, Google test accounts) and their runs, moves, daily plays,
  challenges, jeton ledger / wallets, filter + deck unlocks, own decks + invites + blocks, entitlements, devices; demo cards (`seed_lineup_demo --purge`).
  Ask the user before running; list what will be deleted first (dry run), keep the admin / review accounts.
- Icon/splash, signed AAB, Play forms (audience 13+, data safety: ads + advertising id + purchases), internal →
  closed test (personal account: 12+ testers for 14 days per app; start it as soon as the game is playable), metrics (D1/D7/D30, puzzle share rate, challenge accept rate).

## Phase 12: Usage statistics (toward the end of testing, before release)
Requested 2026-12-04. Plan in detail when its turn comes.
- [ ] **12.1** What to measure: plays per card (shown / placed right / missed), per deck and leaf category, per mode
  (runs, finished, average length), joker / continue / ad use, daily puzzle results. Much of it can be read from the
  existing `Run` / `Move` rows; add only what is missing.
- [ ] **12.2** Anonymous aggregates only (no per-user report); admin report pages; check the privacy text (5.5 / 9.3).

## Later
- Live race (Django Channels): `web` moves to ASGI, which also affects Saving, so plan it separately.
- iOS.
- **Classification mode** (idea 2026-12-04, no date): the player sorts cards into two classes instead of ordering
  values, e.g. "before Islam or after?", "lake or river?". Classes come from (a) a tag dimension (`Tag` parent =
  dimension, child = value; cards already carry `Boyut: Değer` tags, CARDS §3) or (b) two existing decks (class =
  deck). Keep ready now: cards collected with class tags; the importer keeps tags; the engine stays one rules module
  per mode (later `engine/classify.py`, server-authoritative, the answer revealed by the move response); mobile card
  widgets must not assume every reveal is a number or date.

---

## Notes / Decisions
- 2026-11-21: Name **Line Up**, slug `lineup`. Same repo, DB, Docker stack and home server as Saving; isolated by `ClientApp`.
- Mobile = Flutter (Flet lacks official rewarded ads, IAP and FCM support). Purchases: RevenueCat.
- 2026-12-02: Monetization changed (Phase 10): no subscription. Currency **jeton**: earned by ads (daily cap) and play,
  bought in packs (no single micro purchase). Spent on joker, continue, archive, energy refill and **permanent** filter
  unlocks (general play stays free). **Plus** = one-time purchase of all of it. Prices tunable in admin. Sign-in:
  Google (automatic prompt at launch; chosen over Play Games / Recall for email recovery, no Play Games profile
  needed, one shared implementation with Saving); guest fallback; a guest links an account before buying
  (consumables can't be restored by the store). Records count joker / continue runs
  (beating a helped record takes more help).
- 2026-12-03: monetization again: Plus = monthly subscription, decks bought with jeton for good (Phase 11; replaces filter
  unlocks and the one-time Plus). Marketed as a knowledge / puzzle game.
- Audience 13+. Package name decided at 5.0. Play developer account: handled by the user.
- Ties: equal at the coarser date precision (or equal numbers) → either order is correct.
- ~~Timer: 10 s (+2 s grace) on Streak and Timeline~~ → 2026-11-22: no move timer in any mode (by request).
- Streak has no difficulty picker: difficulty rises with the streak (2.1). New-player grace = 3 days (tunable).
- Defaults to tune later: Timeline win = line reaches 9 cards (start card + 8), no lives; a mistake stops
  the run, up to 3 continues per run (both modes, 2026-12-03); energy max 5, +1 every 25 min, no limit for new players' first days.
- Fake test data is fine until Phase 7, flagged `is_demo`.
- Daily puzzle: a new one at 07:30 Istanbul (by request); only the current puzzle is playable (archive = Pro, 5.3). Share text has no card names (no spoilers);
  the invite link joins it in Phase 6. Daily streak (consecutive days) comes with the profile stats (4.2).
- Accounts (Phase 4): no "forgot password" yet (needs outgoing email; plan with Google sign-in or before release).
  Logging in from a guest leaves that guest on the server (unused; could be cleaned up later).
- Monetization (Phase 5): rewards are granted only by the server (SSV, or the DEBUG-only dev grant on a dev PC);
  `BILLING_DEV_TOOLS` is forced off when DEBUG is off. Daily ad cap 10 (tunable). Archive plays never count for the
  daily streak.
- Challenges (Phase 6): the public invite page shows the creator's username and score (meant for sharing). Logging in
  from a guest on a phone moves that phone's push token to the new account.
