# Project Overview: app_manager (Multi-App Django Backend + Mobile Clients)

`app_manager` is one Django backend serving **multiple client applications** from a single server (goal: avoid renting a server per app).
One repo, one DB, one Docker Compose stack; clients are isolated by `ClientApp` (see Core Design Rules). More clients may follow.

| Client (slug) | What | Mobile | Progress | Flow |
|---|---|---|---|---|
| **Saving** (`saving`, store name "Bütçe Defteri") | Budget/tracking, bank statement parsing, investments, reporting | Flet, `mobile/` | `PROGRESS_saving.md` | `docs/FLOW_saving.md` |
| **Line Up** (`lineup`) | Data-driven card ordering game (timeline, streak, daily puzzle, invite challenges) | Flutter, `mobile_lineup/` | `PROGRESS_lineup.md` | `docs/FLOW_lineup.md` |

`docs/CARDS_lineup.md` holds the card and deck rules (follow it whenever cards are created).
`docs/BRIEF_lineup.md` is the original Line Up brief (input only). **CLAUDE.md wins over any brief.**

## Tech Stack
- **Backend:** Python 3.14, Django 6.x, Django REST Framework, djangorestframework-simplejwt, PostgreSQL, Redis, Celery (+ celery-beat), Gunicorn.
- **Parsing:** pdfplumber (PDF statements), openpyxl (Excel statements, Line Up card import templates).
- **Mobile:** target **Android only**. Saving: Flet (Python/Flutter). Line Up: Flutter (Dart) with flutter_riverpod, go_router, dio
  (chosen because rewarded ads, subscriptions and FCM have no official Flet support).
- **Infra:** Docker Compose (Gunicorn + Nginx), two self-contained files:
  - **Development** (this PC): `docker-compose.yml`.
  - **Production** (home server, Windows 11, https://appmanager.com.tr): `docker-compose.prod.yml` = the same services + Cloudflare Tunnel; the server's `.env` sets `COMPOSE_FILE=docker-compose.prod.yml`. Keep shared services identical in both files. Deploy = push to GitHub (`origin`), then `git pull` + `docker compose up -d --build` on the server. See `docs/DEPLOY.md`.
- **Config:** `.env` via django-environ. `.env` is never committed; `.env.example` is.

## Directory Structure
```text
app_manager/                          # repo root
├── CLAUDE.md
├── PROGRESS_<slug>.md           # per-client phase/task tracking (PROGRESS_saving.md, PROGRESS_lineup.md)
├── docker-compose.yml           # development: nginx, web, db, redis, celery_worker, celery_beat
├── docker-compose.prod.yml      # production: same services + cloudflared tunnel
├── docs/                        # FLOW_<slug>.md (flow diagrams), DEPLOY.md (server setup / update), BRIEF_lineup.md
├── .env / .env.example
├── nginx/
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt         # single file, pinned versions
│   ├── manage.py
│   ├── core/                    # Django project package: settings.py, urls.py, celery.py, wsgi/asgi, base_models.py
│   ├── accounts/                # shared: ClientApp registry + app-scoped users (guests, guest claim, Google sign-in) + JWT auth + legal docs/consents
│   ├── legal_texts/<app>/       # privacy.md, kvkk.md -> `publish_legal_documents <app>` (versioned in DB)
│   ├── support/                 # shared: issue reports ("Sorun bildir") + attachments; client apps register
│   │                            #   related-object snapshots in support.registry (e.g. "saving.statement")
│   ├── notifications/           # shared: FCM, one Firebase project per client (fcm.py, `send_test_push <app>`),
│   │                            #   device tokens + notify(user, ...) → Celery send
│   ├── billing/                 # shared: rewarded-ad intents + AdMob SSV, entitlements + RevenueCat webhook, coins (jeton ledger);
│   │                            #   client apps register rewards / coin spends / earnings in billing.registry
│   ├── secrets/                 # git/docker-ignored keys: firebase-<app>.json (copied to the server by hand)
│   ├── saving_budget/           # accounts + computed balances, categories, transactions, payment plans (recurring/installment, auto-pay), monthly summary, statement parsing
│   ├── statement_samples/       # git/docker-ignored: masked statement fixtures + expected results (check_statements)
│   ├── saving_invest/           # asset prices (gold, silver, USD, EUR), daily fetch, user portfolio
│   ├── saving_reports/          # aggregated reporting endpoints
│   ├── lineup_cards/            # card pool: flexible schema, category tree + 12-card decks, importer.py (Excel / CSV / JSON template -> preview
│   │                            #   with checks -> staging), distribution report, `seed_lineup_demo [--purge]`;
│   │                            #   datasets/: real sets as JSON (+ their type definition) built by build_sets.py
│   │                            #   from the sources, loaded by `load_lineup_sets [--reset] [--dry-run]`
│   ├── lineup_social/           # invite challenges from a finished run (link / code / username), public /lineup/c/<code>
│   └── lineup_games/            # runs + moves, catalog (deck access), home/energy, daily puzzle, own decks + invites
│                                #   (custom_decks.py) API (/api/v1/lineup/games/); engine/ = pure-Python engine,
│                                #   tests: `python manage.py test lineup_games`
├── mobile/                      # Saving: Flet 1.x Android client (pyproject.toml, own .venv)
│   ├── main.py                  # entry: builds AppState, ft.run(main)
│   ├── config.py                # API base URL per platform (SAVING_API_URL overrides)
│   ├── state.py / router.py     # session lifecycle, cached refs; view-stack navigation
│   ├── screens/                 # one module per feature; ui.py = shared helpers, choices.py = backend choice mirrors
│   └── services/                # api_client (async httpx, JWT auto-refresh), token_store, per-backend-app services
└── mobile_lineup/               # Line Up: Flutter Android client (applicationId tr.com.appmanager.lineup, provisional)
    └── lib/
        ├── main.dart / router.dart  # ProviderScope + MaterialApp.router; go_router redirects follow the session
        ├── config.dart          # API URL: debug -> http://10.0.2.2 (emulator), release -> production, --dart-define=API_URL
        ├── core/                # api_client (dio, JWT renewal: refresh -> guest re-login), token_store, models, providers
        └── features/<feature>/  # screens + Riverpod controllers + services (session/, home/ + energy, catalog/, timeline/, streak/, daily/, own_decks/, profile/, billing/, social/, notifications/)
```
Planned later (decided in their phase): live race (Django Channels; see PROGRESS "Later").

### Working Across Clients (IMPORTANT)
- Before any change, identify the target client from the request (Saving: budget, statements, investments, reports, Flet;
  Line Up: cards, game modes, energy, Flutter). If unclear, ask.
- Touch only that client's apps (`<slug>_*`), its mobile folder and its `PROGRESS_<slug>.md`. Saving's mobile is Python/Flet
  (`mobile/`); Line Up's is Dart/Flutter (`mobile_lineup/`). Never port patterns between them blindly.
- A shared app (`accounts`, `support`, `core`, infra) changes only when needed, and must keep the other clients' behavior
  unchanged; say so explicitly when a change touches shared code.

### App Naming Convention
- Client-specific apps: `<clientapp>_<feature>` (e.g. `saving_budget`, a future `otherapp_orders`).
- Shared apps used by all clients have no prefix (e.g. `accounts`).
- Client apps may depend on shared apps. Shared apps never depend on client apps. Apps of different clients never depend on each other.

## Core Design Rules
1. **Multi-App Identity:** A `ClientApp` model (slug, e.g. `saving`) registers each client application. No hard-coded choices, so new apps need no migration.
   - A user account is scoped to one app: `UniqueConstraint(email, app)` and `UniqueConstraint(username, app)`.
   - The same email can register in different apps with **separate passwords** (separate account rows).
   - Login = (email or username) + password + app identifier. Uses a custom auth backend.
   - JWT tokens carry an `app` claim. Every request is validated against that app, so a token from app A cannot access app B.
2. **API-First:** All business logic (parsing, calculations, price fetching, reports) lives in Django. Flet is a thin client consuming versioned JSON APIs (`/api/v1/...`) with JWT.
3. **Data Isolation:** All user-owned data is scoped to the user (and so to the app). Querysets are always filtered by `request.user`.
4. **Money:** Currency is TRY. Use `DecimalField` (never float) for amounts, asset quantities and prices.
5. **Statement Parsing:** Lives in `saving_budget/statements`. One layout-driven engine for every bank (no per-bank parser classes, by request 2026-11-16): PDF words with positions → date rows → amount columns found from alignment and named by the header (or by the data, e.g. running balance); Turkish/US number formats per token; Excel via the same header keywords. Bank/type are recognized from the text (`profiles.py`); every label word lives in `vocabulary.py`. Every result carries self-checks against the statement's own totals (card: previous + rows = debt, plus charges and credits when the summary prints them, read by `summary.py`; account: running balance row by row + closing balance) and per-line flags, shown on the preview. Where the layout is ambiguous the card reader tries every interpretation and keeps the one the statement confirms (`card.py`). Every read is logged anonymously (`StatementReadLog`, admin "Okuma kalitesi"). **After any change in `statements/`, run `check_statements`** (masked sample fixtures in the git-ignored `backend/statement_samples/`, made with `make_statement_sample`) and accept differences only after checking them. Returns normalized DTOs; parsing runs as a Celery task, not inside the request. Never read card numbers or personal fields.
6. **Market Data:** Lives in `saving_invest`. Prices come from a free external API, fetched **once per day** by a celery-beat task and stored as historical rows. The provider sits behind an adapter so it can be swapped.
7. **Settings:** Single `settings.py`. All secrets, hosts and flags come from env variables.
8. **Line Up game rules:**
   - **Server-authoritative:** Django makes every game decision. A card's values are never sent before the move; the move
     response reveals them. Mobile only displays.
     Exception (2026-12-11): offline play. `GET games/offline/` sends the values of the user's owned decks (and Plus own
     decks), stored encrypted on the phone, which plays those runs itself (`features/offline/`): no energy; jokers /
     continue spend the jeton the phone knows of (none earned offline). Each run (dealt cards + events) is uploaded
     when over and online (`POST games/offline/runs/`); the server checks ownership, replays it with the engine and
     stores a normal run (record, challenge), taking the jeton once.
   - **Seeded, frozen decks:** a seed always yields the same deck for the same pool; the resolved card ids are stored on
     the run / daily puzzle / challenge at creation, so later pool changes never alter them.
   - **Engine:** `lineup_games/engine/` is pure Python (no ORM/request), takes plain DTOs: one rules module per mode
     (`timeline.py`, `streak.py`, `daily.py`), deck generators with their difficulty params (min value gap, popularity threshold,
     category mix) in `decks.py`, lazy energy in `energy.py`.
   - **Flexible card model:** new categories need no migration. `Attribute` (comparable value: number or date + unit +
     compare labels) · `CardType` (schema: required/optional attributes, display fields) · `Card` (title, popularity
     0-100, status staging/approved/rejected, `external_key` for idempotent import, `extra` JSON for display-only
     fields such as team or region) · `CardValue` (typed: Decimal number or date + precision, own source) · hierarchical `Tag`.
   - **Ties:** dates keep their precision (year/month/day); two values equal at the coarser precision, or equal numbers,
     accept either order.
   - **Decks (2026-12-03):** `Category` (nested) > `Deck` (exactly 12 cards, on a leaf category) > `Card` (in at most one deck).
     12 = 1 start + 8 to place + 3 spare for the swap joker. A run on a scope (mixed / category / deck) splits its 12
     cards evenly level by level over the tree (`engine/allocate.py`); the compared attribute is common to every
     usable deck of the scope. Streak shuffles all cards of the scope. No difficulty. Cards: `docs/CARDS_lineup.md`.
   - **Play categories (built 2026-12-10, `lineup_games/catalog.py`):** the **3rd level** of the tree is the *play
     category* (main > group > play category > optional topic). Runs start only on a play category (the user's owned
     decks in it, mixed, on a common attribute; header "Tarih › Osmanlı") or with **"Rastgele"**, which sits on top
     of every category list (on a play category page: the first row of its deck list, the only way to play it) and picks a random play
     category below that branch (root = anywhere); the player then chooses "Destelerim" (own decks only, the ones
     later playable offline) or "Tüm desteler" (paid ones too). Decks are bought one by one on the play category page (owned first, locked ones passive with
     their price) but are **never played alone** (`deck_play_removed`). Records per played play category (random runs
     included) plus one overall record. A run being played has a restart icon (same scope, new run). Every deck below a play category has its common attribute(s). Not built yet: a topic under
     several play categories. `Category.is_active` / `Deck.is_active` (admin list switches) hide a branch / deck.
   - **Deck series (decided 2026-12-04, not built yet):** a large set is stored as several 12-card decks under one name
     (e.g. İller = 6 × 12 + a last deck of 9); the player sees and buys one deck ("İller · 81 kart"); a run takes its
     cards evenly from all decks of the series. Only the last deck of a series may have fewer than 12 cards. Cards are
     spread over the decks at random (no neighbouring / similar cards in one deck).
   - **Access:** decks are bought with jeton for good. No free decks (2026-12-10: a player without decks plays
     "Rastgele"). Choosing a play category / attribute works on owned decks only; random play includes paid decks.
     Plus opens no decks.
   - **No lives:** a mistake stops the run; continue up to 3 times (`MAX_CONTINUES`; 1 jeton or a rewarded ad). Timeline puts
     the missed card in its place and it scores. **Jokers** (3 each per run, both modes): show the place, swap the
     card. Held jokers (`JokerStock`, bought with jeton in packs of 1 / 5 / 10, never turned back into jeton) are
     used first; none held = the use costs jeton (decided 2026-12-11).
   - **No move timer** (removed 2026-11-22 by request): moves are never judged by time. `Move.elapsed_ms` is only recorded.
   - **Energy:** lazy, no cron: `energy = min(max, stored + (now - last) / refill)`. Daily puzzle and accepting a challenge never cost energy.
   - **Card values come from sources, never invented** (`source_url` is optional, not a review warning). Exception: demo
     cards from the seed command, flagged `is_demo`, purged before release. A card value whose attribute is missing from
     its type adds that attribute to the type as optional (admin save). One import pipeline: Excel / CSV / JSON upload; no live connection to outside sources (Wikidata adapter removed
     2026-11-22 by request: card data comes later as JSON files).
   - **Sign-in / guests:** sign in with Google (shared `accounts`, `POST auth/google/`: the server verifies the ID
     token against the app's Web client id in `GOOGLE_OAUTH_CLIENT_IDS`; identities in `ExternalIdentity`, per app).
     First launch: Credential Manager signs a returning user in by itself and offers "continue as ..." to a new one;
     dismissed → a guest user (empty email allowed; email unique per app only when set). A guest links Google or
     email + password before any purchase (bought jeton can't be restored by the store). Play Games is not used for
     sign-in (decided 2026-12-02: Google sign-in gives email recovery, needs no Play Games profile, serves Saving too).
   - **Monetization (2026-12-03):** one currency, **jeton** (code: `coins`), in a server-side ledger (idempotent entries,
     atomic spend): earned by rewarded ads (daily cap), a welcome gift and a solved daily puzzle (+3; the puzzle itself
     has no ads and no paid help), bought in packs. Spent on jokers, continue, archive puzzle, energy refill and
     **permanent** deck unlocks. **Plus** = monthly subscription: no ads, unlimited energy, archive, daily jeton gift,
     double daily puzzle jeton, own decks (shared only by in-app invites between Plus users). Prices / amounts are tunable in admin, never hard-coded in the client.
   - **Classification mode (later, no date, 2026-12-04):** sort cards into two classes (a tag dimension such as
     `Dönem: İslamiyet öncesi`, or two decks). Not built; cards are collected with class tags now (CARDS §3) and
     backend / mobile changes must not assume every mode orders numeric or date values.
   - Card error reports use the shared `support` app (registry key `lineup.card`).

## AI Operational Constraints (IMPORTANT)
- **NO Automatic Tests:** Do NOT generate tests unless explicitly requested. Exception: the Line Up game engine
  (`lineup_games/engine/`: deck generation, move validation, ties, energy) is always covered by unit tests.
- **DB Actions (dev PC only):** Claude may run `makemigrations` and `migrate` on the development stack
  (`docker compose exec web python manage.py ...`), and small one-off data checks through `manage.py shell` that run
  inside one transaction and roll back (no leftovers). Never on the production server, and nothing destructive
  (flush, dropping/deleting data, `delete_account`, data-changing management commands) without asking first.
- **Shell Commands:** Run only what the user explicitly asked for (e.g. git init, docker build). Otherwise provide the commands.
- **Token Efficiency:** Keep responses concise. Edit only what is needed; don't rewrite whole files for small changes.
- **Small Steps:** Work in small task chunks and confirm before moving to the next phase.
- **Phase Workflow:** Every backend phase ends with its mobile counterpart (Flet for Saving, Flutter for Line Up) before the next phase starts. Mobile UI stays minimal and functional (logic first); visual design is a dedicated final phase.
- **Flow Diagram:** `docs/FLOW_<slug>.md` (Mermaid, Turkish labels) documents each client's end-to-end flow. Update it at the end of every phase (move items from planned/dashed to real, update the "Son güncelleme" line).
- **Progress Tracking:** `PROGRESS_<slug>.md` is the single source of truth for that client's phases/tasks. Read the relevant one at the start of a session; update it (checkboxes, notes, pending user commands) whenever a task is completed or the plan changes. Changes to shared apps/infra are noted in the progress file of the client that triggered them.
- **Commits:** the subject starts with the scope: `[saving] `, `[lineup] ` or `[shared] ` (shared apps, `core`, infra, docs for all clients). One scope per commit when practical, e.g. `[lineup] Card pool models and admin import`.
- **Answer style:** short, clear summaries. The user is a mid-level backend developer: skip basics, explain only
  what is non-obvious, give a recommendation instead of a survey of options.
- **Language:** Respond in Turkish. Code, comments and identifiers are in English. User-facing API messages (validation/error `detail`) are in Turkish; keep machine-readable `code` values in English.
