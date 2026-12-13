# PROGRESS

Phase and task tracking. Update this file whenever a task is completed or the plan changes.
Legend: `[x]` done · `[~]` in progress / waiting on user · `[ ]` todo

---

## 📍 Current status (2026-12-13)
- Google Play: build 1 (0.1.0) in the closed test track "Alpha" since 2026-12-02 (12+ testers × 14 days) ->
  then apply for production access (help with Google's questions about the test). Review account `inceleme` exists
  on production. Details: `docs/PLAY_STORE.md`, listing `docs/store/saving/listing.md`.
- No open issue reports (DB check 2026-12-13: 7 reports, 6 resolved, 1 closed; none since the closed test began).
- Google sign-in built (2026-12-13); works on the test APK (2026-12-13); privacy / KVKK v2 published. Plus rules + purchase built (2026-12-13); next: AAB build 2, Play products, RevenueCat setup.

## [~] Statement second read by Claude (statement worker, 2026-12-13)
A statement the engine can't verify (failed / mismatch) is masked and queued (`StatementAIRead`); the worker on this
PC (`worker/`, Claude Agent SDK on the PC's Claude Code login, no tools) reads it; our own code checks the result
(`statements/claude.py`: grounding + card/account checks) and adopts it only if the checks pass, otherwise the engine
read stays. No worker seen within 90 s / no answer within `STATEMENT_AI_WAIT_SECONDS` → the engine result as before.
Learning data: each read also gets an analysis job (causes, fixes, unknown labels) kept 180 days, not linked to the
account; `ai_read_report [--export]` writes the report / fixtures for `check_statements --dir`. No mobile UI (decided).
- [x] Server: model + migration 0012 (applied), queue / lease / retry / expire, worker API, admin, beat purge.
- [x] Worker (`worker/`), report command, privacy + KVKK texts (v3, not published), FLOW, DEPLOY §5b.
- [x] Tests in a throwaway DB: E2E 20/20, real worker 3/3 adopted, analysis OK, `check_statements` 10/10.
- [ ] **User:** key in server `.env` + `worker\.env` (`STATEMENT_WORKER_KEY`), `docker compose up -d web celery_worker celery_beat`,
  start `worker\start.cmd` (Task Scheduler at logon), `publish_legal_documents saving` (users re-accept).
- [ ] Risks to decide: personal Claude subscription used for users' statements (consumer terms → API key before
  production use); KVKK md. 9 transfer abroad may need explicit consent (no consent UI by decision); turn off
  "help improve Claude" in the Claude account.
- [ ] Later: engine diagnostics in the analysis prompt.

## [~] Statement preview: chart view (2026-12-13)
Design "B" (canvas: https://claude.ai/artifact/EJB6fw4QFgJjDmcz7pDHsu; the other chart trials stay there for later).
- [x] Preview opens on a "Grafik | Satırlar" toggle: ring by category (top 6 + Diğer; a category tap opens its lines
  filtered), spending per week (per ~month for long account statements), the largest five. Client-side from the
  selected expense lines, no backend change. Opens on "Satırlar" when there is no expense line.
- [ ] Try on the phone; next build (also carries the header bug-icon removal) on request.
- [x] Reports: "Portföy değer geçmişi" removed (mobile only; the wealth endpoint still feeds "Net varlık").

## [~] Manual investments, funds, summary assistant, summary PDF (requested 2026-12-13)
Decisions: manual investments TRY only, never converted (the value is the user's estimate, shown as such); a fund
keeps its own records (its gold is not taken from the portfolio) and counts as a separate "Fonlar" line in net worth;
assistant = free text + suggestion chips (no button-only flow), Claude Sonnet 5.5, monthly limit, old chats visible.
1. [x] **Manual investments** (`saving_invest`: `ManualInvestment` + `ManualEntry`, migration 0002): own types such as
   "Borsa"; deposit / withdraw (optionally from / to an account, mirrored in the budget) and value updates on any
   date. Value = last value update ± later movements; gain = value − net invested. In portfolio totals ("Diğer"),
   net worth and the add menu. Mobile: Yatırım > "Diğer yatırımlarım", detail, forms.
2. [x] Reports: portfolio value history removed.
3. [x] **Funds** (`Fund` + `FundEntry`, migrations 0003-0004; "Acil durum fonu" for every user, new users by signal):
   target amount / date, TRY and assets (gold grams etc., valued at the latest buy price as an estimate), progress,
   remaining, monthly need; removal checked against what the fund holds; a TRY add / remove with an account is
   mirrored (category "Fon"). Mobile: Yatırım > "Fonlarım" (3 cards + "Tümü"), fund page, forms.
4. [x] **Summary assistant** (`saving_reports/assistant.py`, `AssistantMessage`, migration 0001): Özet > "Bu ayı
   asistana yorumlat" opens a chat per month; Celery task calls the Claude API (`claude-sonnet-5-5`, effort low,
   server-side refusal fallback, prompt caching) with the month's figures (digits in descriptions masked, transfer
   descriptions left out, no account names / identity). Suggestions after each answer; `SUMMARY_AI_MONTHLY_LIMIT`
   (30) answers per calendar month, failures not charged; history dialog for older months.
5. [x] **Monthly summary PDF** (`saving_reports/pdf.py`, reportlab + DejaVu font in the image): one A4 page after the
   canvas design (KPI, category ring, 6 months, this vs. last month per category, funds, assets / net worth, the
   month's last assistant answer). Özet > "PDF rapor" asks `summary-pdf/link/` for a signed 10-minute link and opens
   it in the browser (no auth header needed there).
- [x] Tests: API in a throwaway DB (manual, funds, assistant with Claude mocked, PDF link / token / expiry), PDF
  rendered for the demo user (full / empty month / with an answer), mobile smoke tests.
- [x] Legal texts: assistant + PDF + funds in privacy / KVKK (not published).
- [~] Phone test: test APK 3 (manual, funds, assistant, chart view) installed 2026-12-13; final APK with the PDF next.
- [ ] **User:** `ANTHROPIC_API_KEY=` in the server `.env` (Console key; without it the assistant shows "kapalı"),
  then `docker compose up -d web celery_worker`; `publish_legal_documents saving` (users re-accept).
- [ ] Later: statement second read via the Claude API instead of the PC worker (requested).

## [~] Claude API: statement second read + quick entry by photo / voice (2026-12-13)
Decisions: the API is the main road for the statement second read, the PC worker stays switchable
(`STATEMENT_AI_BACKEND=worker`); photo / voice entry is built for everyone now (`capture.allowed()` is the hook),
what goes into Plus is decided later; voice = the phone's own speech recognition behind our own mic button (no
audio leaves the phone through us, no extra provider).
- [x] `saving_budget/ai.py`: one Claude client (structured outputs, server-side refusal fallback, prompt caching,
  cost estimate); the summary assistant uses it too.
- [x] Statement second read via the API (`read_statement_api` Celery task on the same `StatementAIRead` queue; same
  checks, analysis job afterwards, 3 attempts then the engine's read). Tested in a throwaway DB with a masked sample.
- [x] Quick entry (`CaptureRequest`, migration 0013; `capture.py`, `capture/` + `capture/<id>/`): photo (JPEG / PNG /
  WEBP ≤ 8 MB, deleted after reading) or text → Claude proposes rows (amount, date, description, own category,
  card / cash, installments) → validated server-side. Monthly limit `CAPTURE_AI_MONTHLY_LIMIT` (60), failures not
  charged, one read at a time. Admin shows status / cost only (no user content).
- [x] Mobile: own Flet extension `mobile/extensions/flet-saving-inputs` (Dart: speech_to_text 7.5.0, image_picker
  1.2.4) = `SpeechInput` + `ImageCapture` services; microphone permission + RecognitionService query in
  pyproject. "+" menu: "Fotoğrafla ekle" (camera / gallery) and "Sesle ekle" (mic button, editable text) → review
  screen (tick, kind, amount, description, category, account / card, date; installments) → normal transactions.
- [x] Privacy / KVKK: photo / voice entry (not published).
- [x] Live test with the real API key (2026-12-13, test account "ance"): voice text -> 3 rows (date "dün",
  card, categories) saved as transactions; receipt photo -> 1 row (TOPLAM, card); assistant answer + suggestions;
  PDF with the answer (emoji now stripped in the PDF). Cost per read ≈ 0.003 $.
- [ ] Phone test with test APK 5: mic permission + speech recognition, camera / gallery (device-only parts).
- [x] `ANTHROPIC_API_KEY` in the server `.env`, containers recreated (2026-12-13).
- [ ] **User:** `publish_legal_documents saving`. Play Console: Data safety (photos, audio permission: audio not collected by us),
  microphone permission declaration if asked.
- [x] Plus rules (decided 2026-12-13): the summary assistant and the summary PDF are Plus only; photo / voice entry
      free 2 a month, Plus 60 (`CAPTURE_AI_FREE_MONTHLY_LIMIT` / `CAPTURE_AI_MONTHLY_LIMIT`);
      Claude reads unverified statements on both plans (learning data for the engine): free 1 / Plus 30 a month
      (`STATEMENT_AI_FREE/PLUS_MONTHLY_LIMIT`), counted in `StatementAIUsage` (a deleted statement does not give the
      read back; quota used -> the engine's read stays). `saving_budget/plan.py` (`plus` entitlement of shared
      billing), `GET budget/plan/`; codes `capture_not_allowed`, `plus_required`. Mobile: Diğer > Plus page,
      "Plus'a özel" dialog on photo / voice, assistant and PDF. The Özet screen itself stays free.
      Test: `POST billing/dev/entitlements/ {key: plus, days}` (dev only).
- [~] Plus purchase (built 2026-12-13): Play subscription `plus` (base plans `monthly` 59,99 TL / `yearly` 599 TL, KDV dahil)
      through RevenueCat (offering `default`: Monthly + Annual packages, entitlement `plus`); setup steps in
      `docs/PLAY_STORE.md` §10. Server: `plan` payload `store_key` = `SAVING_REVENUECAT_API_KEY` (public SDK key,
      empty = buying off), webhook `billing/revenuecat/saving/` (shared, secret `saving=` in
      `BILLING_REVENUECAT_WEBHOOK_SECRETS`). Mobile: extension `Store` service (`purchases_flutter` 12.1.0;
      app user id = server user id), Plus page: yearly / monthly choice with store prices, buy -> waits for the
      webhook (plan polled ~40 s), restore, "Aboneliği Google Play'de yönet" for members.
      Privacy / KVKK: Plus + RevenueCat added (v3, not published yet). Play: DSA trader status -> Evet.
      [x] AAB build 2 in the closed test (2026-12-14) · [x] Play subscription `plus` (monthly / yearly active)
      · [x] RevenueCat project, key + webhook secret in `.env`, test event 200 (2026-12-14; credentials check
      "validate subscription purchases" still red: Play permissions / propagation) · [ ] Android OAuth client
      for the store package · [ ] Play: DSA trader = Evet, data safety · [ ] test purchase (license tester,
      store build from Play) · [ ] publish legal texts v3
      `/api/v1/billing/revenuecat/saving/`; mobile: own extension around `purchases_flutter`; price decided then.

## 🔧 Recurring commands
```powershell
# After every change in saving_budget/statements (samples in backend/statement_samples/, git-ignored):
docker compose exec web python manage.py check_statements            # --accept after checking the differences
# New sample from a real statement (copy it into backend/statement_samples/raw/ first, delete it afterwards):
docker compose exec web python manage.py make_statement_sample statement_samples/raw/<file> --review
# Celery code changed:
docker compose restart celery_worker celery_beat
# Signed AAB for Play (n = next build number; upload key in ~\keys\butce-defteri\, never in the repo):
cd mobile; .\packaging\build.ps1 aab <n>
# Test APK beside the Play app ("Bütçe Defteri Test", tr.com.appmanager.saving.test, production server):
cd mobile; .\packaging\build.ps1 apk <n> -Test
# Demo user with ~6 months of data (re-run = rebuild that user only); login: demo / Demo-12345
docker compose exec web python manage.py seed_demo_data
```

---

## Phase 0: Infrastructure & skeleton ✅
- [x] git init, `.gitignore`, `.gitattributes`
- [x] First commit
- [x] `.env` / `.env.example`
- [x] `backend/requirements.txt` (pinned, Python 3.14 compatible)
- [x] `backend/Dockerfile` (python:3.14-slim, non-root user, Gunicorn)
- [x] `nginx/default.conf` (static/media, dynamic DNS for `web`)
- [x] `docker-compose.yml`: nginx, web, db (postgres 18), redis 8, celery_worker, celery_beat
- [x] `core` package: settings, urls, celery, wsgi/asgi, `base_models.py` (UUIDv7 + timestamps)
- [x] DRF + simplejwt base config, `/api/v1/health/`
- [x] Empty apps registered: accounts, saving_budget, saving_invest, saving_reports
- [x] Gunicorn `--reload` (code changes picked up live via polling)

## Phase 1: accounts ✅
- [x] `ClientApp` model + `create_client_app` management command
- [x] Custom `User` (UUIDv7, unique username/email per app, app=NULL means platform admin)
- [x] `AppScopedBackend` (username/email + password + app; admin login uses platform accounts only)
- [x] JWT `app` claim (`issue_tokens`), `AppJWTAuthentication` (claim + active app check)
- [x] `app_permission("<slug>")` permission factory for client apps
- [x] Endpoints: `auth/register`, `auth/login`, `auth/refresh`, `auth/logout` (blacklist), `auth/me` (GET/PATCH)
- [x] Throttling for register/login (`auth`: 10/min)
- [x] Migrations + seed `saving` app + superuser (run by user)
- [x] API smoke test: register (dup/weak password/unknown app errors), login by email (case-insensitive),
      wrong password/app → 401, me GET/PATCH (email read-only), refresh rotation + blacklist, logout
- [ ] (Later) Change password, password reset by email
- [x] Turkish API error messages (custom + simplejwt token errors via `core.exceptions.api_exception_handler`)
- [x] Long-lived sliding session: access 30 min, refresh 90 days rotated on every refresh;
      refresh checks user/app still active (`AppTokenRefreshSerializer`); daily `flushexpiredtokens` beat task (04:00)
- [ ] (Later) Test a second ClientApp to verify the cross-app token rejection in practice
- [~] Google sign-up / sign-in (built 2026-12-13; Google Cloud clients + `GOOGLE_OAUTH_CLIENT_IDS` set 2026-12-13):
  - [x] mobile: native account picker through our own Flet extension (`flet-saving-inputs` `GoogleAuth`, Flutter
    `google_sign_in` 7.2.0; Flet's `page.login()` is a browser flow with a poor Android redirect).
    `screens/google_auth.py`: Google buttons only when the server has a client id
    (shared `GET auth/google/config/?app=`, added 2026-12-13, public, additive); new account -> consent screen ->
    same token again; logout / account closed -> Google sign-out; Profil shows the Google email or
    "Google hesabını bağla" (POST with bearer -> linked)
  - [x] freeze / delete for Google-only accounts (`has_password` false): confirmed by choosing the Google account
    again (`id_token`); the web page `/account/delete/<app>/` tells them to use the app (shared template note)
  - [x] Entry screens (2026-12-13, by request): login = "Google ile devam et" / "E-posta ile devam et" (e-mail
    form on its own screen) + "Kayıt ol" -> "Google ile kayıt ol" / "E-posta ile kayıt ol" (`screens/auth.py`)
  - [x] Phone test (APK 8, 2026-12-13): sign in, link, new account with consent all work. Needs BOTH clients
    in the same Google Cloud project: Web (its id = `GOOGLE_OAUTH_CLIENT_IDS`, server audience and the app's
    `serverClientId`) and Android per package + SHA-1 (no id to copy anywhere). A missing Android client shows
    as a silent close (`UNREGISTERED_ON_API_CONSOLE` in logcat). [ ] Android client for the store package
    `tr.com.appmanager.saving` with the Play app signing SHA-1
  - SHA-1s (2026-12-13): test build `tr.com.appmanager.saving.test` = debug key in the `flet-build-home` volume
    `51:EE:2F:41:8A:36:52:5D:1E:D3:D8:71:AE:DC:1F:54:A0:C0:5E:F6`; upload key
    `0B:94:76:79:4E:63:C8:97:73:5F:06:47:96:12:98:6E:84:BD:B7:42`; Play app signing key: Play Console > App integrity
  - backend: verify the Google ID token (Web client ID as audience), match/create the app-scoped user by email;
    **done in shared `accounts` (Line Up 10.7, 2026-12-02): `POST auth/google/`; Saving only needs
    `GOOGLE_OAUTH_CLIENT_IDS=saving=<web client id>` in `.env`** (until then it answers 409 google_not_configured)
  - Google Cloud OAuth clients (user): Web + Android (package `tr.com.appmanager.saving`, SHA-1 of the upload key
    for sideloaded builds and of the Play app signing key from Play Console > App integrity)
  - account delete / freeze for Google-only users without a password (app + web page `/account/delete/saving/`)
  - [x] privacy / KVKK text: Google sign-in added; published v2 (2026-12-13)

## Phase 2: saving_budget ✅
### 2a: Core budget — single Transaction model (redesign 2026-11-09)
- [x] **Transaction is the only money-movement model**: date + status (pending/paid) + auto_pay. Only paid affects balance.
- [x] `Series` = internal repeat rule grouping occurrences (never a separate screen):
      installment → all N pending rows created upfront (total split, remainder on last);
      recurring → rows generated 12 months ahead; daily task tops up when < 60 days remain
- [x] One-time entry: date ≤ today → paid, future → pending
- [x] Edit/delete series occurrences with `?scope=this|following` (following: shared fields to later pending rows +
      series template; delete following stops the series, paid history kept)
- [x] `transactions/upcoming/?days=30` (pending incl. overdue), `transactions/{id}/pay/` (amount may change), `/unpay/`
- [x] `summary/?month=`: month income/expense split paid/pending (each month on its own), current balance,
      overdue totals, projected month-end balance (all pending up to month end incl. overdue)
- [x] Daily beat 00:30 `daily_budget_maintenance`: auto-pay settle + series extension
- [x] Account: bank/cash + opening_balance; Removed: goals, PaymentPlan, account bank/last4
- [x] Shared helpers: `core.viewsets.OwnedModelViewSet`, `core.serializers.OwnedPrimaryKeyRelatedField`, ProtectedError → 409,
      `?page_size=` (max 100); default categories on saving registration
- [x] Migration reset (user) + API smoke test (monthly totals non-cumulative, installments, scope edit/delete, pay/unpay, daily task simulated in rollback)

### 2a-mobile (logic only, minimal UI)
- [x] Flet 1.1.2 project (`mobile/pyproject.toml`, `.venv`), async httpx `ApiClient`
- [x] Auth: login, register, auto-login with stored tokens, logout, session-expired → login
- [x] Auto refresh on 401 (single-flight lock, retries request once)
- [x] 3 tabs: Summary (month nav, income/expense with paid/pending, account balances, overdue, month-end projection),
      Activity "Hareketler" (Pending 30 days incl. overdue with quick pay + paid History; one "+" = entry form:
      one-time / recurring / installment + auto-pay; edit/delete asks scope for series; mark paid / undo),
      More (accounts, categories, profile, logout)
- [x] Turkish money input: "300.000" = 300000, "1.234,50" = 1234.50
- [x] Headless smoke test after migration (entry types, quick pay with changed amount, scope edit, summary per month)
- [x] Manual check on the device (release builds used by testers since 2026-11-17)
- [ ] (Later) Payment reminder (push notification), "skip this period" action, transfer between accounts (bank ↔ cash)

### 2b: Statement parsing ✅
- [x] `StatementImport` + `StatementLine` (preview) models; files in private storage (`/vol/private`, not served by nginx),
      deleted right after parsing; samples folder `docs/extre_example/` git-ignored (personal data)
- [x] `saving_budget/statements/`: `ParsedLine/ParsedStatement`, registry + auto-detect, utils (TR/US amounts, dates)
- [x] Parsers: VakıfBank account (PDF + XLSX), VakıfBank card (PDF), QNB card (PDF, broken-font cid fix),
      Garanti BBVA card (PDF — sample had only payments, purchase rows unverified)
- [x] Card rules: payment/summary rows dropped, refunds → income, earlier-period installments booked on cut-off date
- [x] Classification: skip card payment / own-account transfer / investment & deposit; keyword category suggestion
- [x] Dedupe key (bank ref or hash) on `Transaction.external_key`; pending-match suggestion (±7 days, installments: statement period)
- [x] API: `statements/` (multipart upload, poll, `lines/`, `confirm/`), `statement-lines/{id}/` (action/category/match)
- [x] Celery `parse_statement_task`; verified parsers on samples (card totals match statement: 15,166.39 / 5,328.93)
- [x] Mobile: More > Ekstreler (list, upload with account choice), preview (checkbox, edit action/category, confirm)
- [x] Migrations + rebuild (user); E2E: xlsx import (12 new / 1 rent match / 7 skipped), re-upload as pdf → duplicates,
      card import (23), garanti → failed message, txt → 400, files deleted after parse; mobile review/confirm headless test
- [x] `seed_default_categories` command (idempotent) — run for 10 existing saving users without categories
- [x] `docs/FLOW_saving.md` updated (statement import diagram)
- [x] **Generic reader** (`parsers/generic.py`, registered last): date-first + amount-last rows (TR/US amounts,
      n/m installments, trailing extras), account "amount balance description" layout, card/account by header hints,
      bank name detection, `is_generic` flag → mobile warning. Matches dedicated parsers on all 4 sample formats;
      Enpara card works through it (25 lines, total 13,647.32 = statement)
- [x] **cid font decoder** (`statements/cid.py`): learns cid→letter per PDF from common statement words
- [x] Migration for `is_generic` (user)
- [x] **Enpara card parser** (`parsers/enpara.py`); E2E upload → enpara/card, not generic, 25 lines imported
- [x] Garanti card parser verified with a purchase sample (11 lines, 39,286.19 = statement): "bosluk" filler,
      bonus column, "x12=... 11.Taksit" installments, original-currency column
- [x] Generic reader: card "bonus amount" → last amount, filler words, installment plans; equals dedicated parsers on all PDFs
- [x] **Category never empty**: new defaults (Online Alışveriş, Ev & Elektronik, Kişisel Bakım, Para Transferi,
      Nakit Çekim, Banka Masrafı, Gelen Transfer, İade); rules: merchant → purpose → channel (ATM/FAST/fees)
      → online signals → card refund → fallback Diğer Gider/Gelir; seeded for 14 existing saving users
- [x] **Category learning**: `MerchantCategoryRule` (user, kind, merchant_key → category, hits); `merchant_key()` strips
      gateways/branch codes ("IYZICO/HEPSIBURADA.C" → hepsiburada, "BİM P226" → bim, "Uber Eats" → uber eats).
      Learned on category change (preview line or transaction edit); applied before built-in rules; same-merchant
      preview lines updated instantly; API `category-rules/` (list/delete); mobile More > Öğrenilen kategoriler
- [x] **Refunds**: Transaction status `cancelled` (history only; excluded from balance/summary). Card refund with same
      amount + same merchant → action `refund` cancels the purchase (same statement or paid within 90 days);
      otherwise imported as income "İade". Manual `transactions/{id}/cancel|restore/` (also "skip this occurrence")
- [x] Migration (user); E2E: QNB Steam refund cancels purchase in same statement, learned rule updates 7 same-merchant
      lines and applies to next statement, tx edit learns, cancel/restore balance. (Refund of an earlier-imported purchase: not covered by samples)
- [x] **Card statement cycles** (decision: no estimates, no interim uploads — statements only):
      `Account.statement_day` (1-31, auto-filled from first card statement), `Transaction.is_card` (card statement
      lines, matched pendings, manual "Kredi kartıyla"). Lists show real dates; monthly summary counts card
      transactions by their account's cycle (day 15 → Jan 16–Feb 15 = February), non-card by calendar month,
      each account evaluated separately (`services.month_scope`, `card_cycle`); summary returns `card_cycles`
- [x] Migration 0005 (user). Note: card transactions imported before this change are not flagged `is_card`
- [x] **History-only upload**: checkbox "Bu ekstre bakiyeden düşülmesin" (default off) → `exclude_from_balance`,
      transactions `in_balance=False`: counted in summaries/reports, excluded from balances, overdue, projection;
      no pending-match suggestions
- [x] **Account-based activity**: `activity/?month=` (non-card movements one by one + one row per card statement cycle
      per account, same scope as summary), `activity/upcoming/` (card pendings grouped per cycle),
      `transactions/bulk-status/` (mark a cycle paid/unpaid); mobile Hareketler: month-navigated history,
      card cycle rows → detail view with "Tümünü ödendi / ödenmedi"
- [x] Hareketler = month view only (pending section removed; this month's pendings inline with quick pay;
      navigation up to +1 month). More > **Otomatik ödemelerim** (`series/` API): recurring/installment plans with next
      occurrence; edit via next occurrence (scope dialog), + adds a recurring payment
- [x] **Card names**: `Account.card_name` auto-filled from the bank name only ("Enpara Kredi Kartı", editable);
      shown on card cycle rows and card transactions. **Decision: no card numbers are read from statements.**
      `backfill_card_flags` command (flags older card imports) kept for reference
- [x] **Statement data privacy**: file deleted right after parsing (+ nightly cleanup of never-parsed files > 1h);
      raw statement text cleared on confirm; preview checkbox "Aktardıktan sonra ekstre bilgilerini sil" (default on)
      deletes statement record + lines after import (transactions stay); delete button on statement list.
      Re-upload dedupe works without statement records (transaction keys; refunds detected via cancelled purchase)
- [x] `reset_budget_data --yes`: wipes all budget data (keeps users), re-seeds default categories
- [x] Migration + data reset (user) → full E2E: 18/19 OK. Found: purchases on the cut-off day billed by the bank
      in the NEXT statement (Enpara 15.01 rows in 15.02 statement) fell into the previous cycle
- [x] Fix: `Transaction.cycle_end` = statement cut-off for imported card rows; cycle grouping/summary/bulk use it
      (`card_cycle_q`), manual card rows still use the statement-day rule; cycle totals now equal bank statements
- [x] Migration for `cycle_end` + data reset (user) → final E2E 19/19 OK (Enpara cycle = statement: 25 / 13.647,32) → Phase 2 closed
- **Adding a bank:** user drops samples into `docs/extre_example/` → add `parsers/<bank>.py` (`@register`, import it in
  `parsers/__init__.py` BEFORE `generic`), add label to `BANK_LABELS`, compare totals with the statement summary

## Phase 3: saving_invest ✅
Decisions (2026-11-09): USD/EUR from TCMB `today.xml` (ForexBuying/ForexSelling); gold/silver from Altınkaynak
`static.altinkaynak.com/public/Gold` (GA, C, Y, T, AG_T; TR number format). Assets: USD, EUR, gram/çeyrek/yarım/tam
gold, gram silver.
Revised: no selling / realized P/L. Only purchases + "reduce quantity" (optionally add the TRY received to an account
as income). Purchases and deposit openings can optionally be deducted from a budget account (expense, category
"Yatırım"). Time deposits: user enters rate, maturity date and maturity amount (default = simple interest net of 17.5% withholding, `DEPOSIT_WITHHOLDING_RATE`);
at maturity the user renews (new deposit, principal = maturity amount) or closes (amount optionally to an account).
### 3a: Backend
- [x] Models: `Asset` (shared catalog synced from `catalog.py`), `AssetPrice` (one row per asset/day, buy/sell),
      `Trade` (buy/reduce, quantity, unit price, proceeds, account, budget_entry), `Deposit` (rate, maturity,
      status active/renewed/closed, previous, open/close budget entries)
- [x] Provider adapters (`providers/`: `tcmb`, `altinkaynak`, registry `PROVIDERS`); URLs overridable via env
- [x] `fetch_prices()` + celery-beat `fetch_daily_prices` 17:00 (retry 3× every 30 min) + `fetch_prices` command
- [x] Portfolio: average cost, value at latest buy price, gain %, day change %; active deposits valued with linearly
      accrued interest; totals
- [x] Holding never below zero on create/edit/delete (timeline replay; same-day buys first), per-user write lock
- [x] Budget mirror: `saving_budget.services.sync_linked_entry` (source `investment`, category "Yatırım" auto-created)
- [x] API `/api/v1/saving/invest/`: `assets/` (+`{code}/history/?days=`), `trades/` (?asset=&side=), `deposits/`
      (?status=; `{id}/close/`, `{id}/reopen/`, `{id}/renew/`), `portfolio/`
- [x] Migration + first fetch (user) → API E2E 21/21 OK (first user run: TCMB fetch failed once; retry/rerun fine)
### 3b: Mobile
- [x] Yatırımlar tab (4th bottom tab): total value, holdings (value, gain %), active deposits, current prices
- [x] Asset view: holding, average cost, last-30-day range, purchases/reductions list; trade form (asset picker,
      price prefilled with current sell price, optional account; reduction: optional TRY + account)
- [x] Deposit form / detail (edit, renew, close, reopen, delete) / history; `services/invest_service.py`
- [x] Screen check against live API with a stub page (forms → API → balances) OK; FLOW_saving.md section 9

## Phase 4: saving_reports ✅
Decisions (2026-11-10): all four reports; period = end month + 1/3/6/12 months, same month scope as the summary
(card rows by statement cycle, cancelled excluded). Read-only app, no models.
- [x] `reports/categories/` (kind, month, months): amount, share, count, change vs. previous equal period;
      `reports/categories/transactions/` drill-down (category id or `none`)
- [x] `reports/trend/` (months 1-24, default 12): income, expense, net, investment in/out, saving, saving rate;
      averages over months that have data
- [x] `reports/wealth/`: month-end (today for current month) cash (paid in-balance movements up to that day),
      holdings at that day's latest buy price (cost when no price yet -> `priced: false`), deposits with accrued
      interest, net worth, investment gain
- [x] API E2E 17/17 (hand-computed expectations); mobile "Diğer > Raporlar" (4 screens + drill-down), checked
      against live API with stub page
- Known: net worth uses account opening balance at every month (no opening date), so long-range % change can be large

## Phase 5: Mobile finalization ✅
Design decisions (2026-11-10): direction A "calm & airy" (canvas: https://claude.ai/artifact/CjZ1b3xTJdqjCq6tpgVuA1),
light/dark following the phone, Inter, teal accent; one central + button with all add actions; home shows balance +
projection, spending ring, 6-month income/expense bars, net worth line, upcoming payments. Charts drawn with
`flet.canvas`/containers (no extra package).
- [x] Step 1: `screens/theme.py` (light/dark color schemes, card/section/stat, donut, grouped bars, line chart),
      shell with bottom bar + central + (add menu: entry, statement upload, gold/currency buy, deposit, account),
      new Özet screen; checked against live API with stub page
- [x] Step 2: Hareketler (badged rows in cards, month chip), Yatırımlar (value card, allocation ring, holdings/
      deposits/prices with badges), Diğer (profile card, grouped menu), sub-screens and reports (ring, bars, line
      charts) restyled; per-tab FABs removed; 15 screens opened against live API with stub page, no errors
- [x] Fix: + sheet tiles had vertical stretch inside a content-sized bottom sheet (unbounded height) -> fixed
      tile height, scrollable sheet
- [x] App settings (Diğer > Uygulama ayarları, stored on the device: `services/settings_store.py`): theme
      system/light/dark, default account for new entries, upcoming payments window, start tab, hide amounts on
      Özet (also eye toggle on the balance card); version + server shown
- [x] Demo data: `saving_invest` command `seed_demo_data` (user `demo` / `Demo-12345`, ~6 months: 3 accounts,
      recurring + installment + card spending, overdue bill, trades incl. reduction, closed/matured/active deposits);
      re-run rebuilds only that user
- [x] Data-entry forms redesign, chosen style "Form 2 · big amount + chips" (canvas, 2nd row):
  - [x] `screens/form_kit.py`: big amount, Chips, Segmented, CategoryGrid (recently used first, stored on the
        device; then common defaults; 7 + "Tümü"), DateChips (Bugün/Dün/Tarih seç), Collapsible, QuickForm
        (close · center · delete, sticky action button with the amount); category icons/colors by name in theme.py
  - [x] Gelir/gider entry form (new + edit; card spending is an account chip "Enpara kartı"; repeat/installment/
        note in "Tekrar, taksit, not"); checked against live API with stub page
  - [x] Investment forms: trade (asset chips, big quantity, live total, account chips with "no account"),
        deposit open/renew (term chips 32/46/92/181 days + date; maturity amount + note collapsed), close
  - [x] Account (card section toggled by "Kredi kartı var"), category (icon + color picker, stored in the existing
        `icon`/`color` fields; list shows the badges), profile, pay dialog; old `form_view`/`DateInput`/
        `money_field`/`int_field` removed from ui.py; all forms saved against live API with stub page
- [x] Entry form: description shown as a prominent "İsim" field under the amount (API messages say "isim")
- [x] App tour (`screens/onboarding.py`): 8 swipeable pages with mini illustrations (welcome, accounts, + menu,
      quick entry, statement upload + privacy, summary/activity, investments, settings); shown once per user on
      this device (`onboarded` setting), Atla/Geri/İleri; with no accounts the last page offers "İlk hesabımı ekle";
      replay from Diğer > Uygulama turu; checked with stub page
- [x] (2026-12-13) First run = setup wizard (`screens/setup.py`) instead of the tour: welcome → accounts (real
      accounts, "bir hesap daha ekle") → salary (monthly recurring income, auto-pay, "Maaş" category, next payday)
      → first entry (AI card: photo / voice, statement, manual) → one-time hint bubble over + (`home.show_add_hint`).
      Every step skippable; also Diğer > Hızlı kurulum. Tour updated to 10 pages (photo / voice, assistant + PDF,
      funds / other investments, Plus). AI look: `theme.ai_gradient / ai_badge / ai_card`, gradient "Yapay zekâ
      ile ekle" block in the + menu, friendlier photo dialog. Free plan: 2 photo / voice entries a month.
      Checked on desktop against the live API with the `ance` test account (screenshots via `ft.Screenshot`;
      test accounts "Deneme/Örnek Banka/Cüzdan" and a 45.000 salary series left there); test APK 7 for the phone
- [x] Step 3: secure token storage: `flet-secure-storage` (Android Keystore) in `services/token_store.py`;
      tokens from older SharedPreferences moved once and removed; falls back to SharedPreferences when the
      extension is missing/not answering (3 s probe, e.g. desktop `flet run`; logged as a warning). Hakkında
      shows only the version (server URL and token status removed on request). Real check on the Android build
      (step 4)
- [x] Cloudflare Tunnel: `cloudflared` service (token from `.env`) -> nginx:80;
      nginx keeps CF's `X-Forwarded-Proto` (Django sees https) and passes `CF-Connecting-IP` as `X-Real-IP`
- [x] Dev/prod split (2026-11-16, simplified on request): two self-contained files. `docker-compose.yml` =
      development (unchanged services, no tunnel); `docker-compose.prod.yml` = same services + `cloudflared`
      (always on, token required), chosen on the server by `COMPOSE_FILE=docker-compose.prod.yml` in its `.env`.
      `COMPOSE_PROFILES` no longer used. Keep shared services identical in both files
  - [x] Applied on the server (`COMPOSE_FILE=docker-compose.prod.yml`)
- [x] Step 4: production + Android build
  - [x] Decisions (2026-11-15): server = home PC (Windows 11) behind Cloudflare Tunnel, API on
        https://appmanager.com.tr/api/v1; code via GitHub private repo; development stays local
  - [x] Mobile server choice (`mobile/config.py`): built app (`FLET_PLATFORM` set) -> production HTTPS; `flet run`
        (also `--android`, Python runs on the PC) -> http://localhost or git-ignored `local_config.py`, which is
        excluded from builds (`[tool.flet.app] exclude`); cleartext HTTP permission removed
  - [x] Django: `DJANGO_SECURE_COOKIES`, `DJANGO_HSTS_SECONDS` env flags for the server; port 80 for nginx
  - [x] Inter loaded from `assets/fonts/Inter.ttf` when present (`ft.run(..., assets_dir="assets")`), else URL
  - [x] `docs/DEPLOY.md`: repo, server prep (auto start, no sleep), `.env` values, first run, Cloudflare, update,
        backup/restore (pg_dump via `docker compose cp`; PowerShell `>` corrupts binary)
  - [x] GitHub repo (`origin` = github.com/anilcelik0/saving), server installed by the user, site up
  - [x] Build APK (2026-11-28): Windows Smart App Control blocks Flutter's unsigned `gen_snapshot.exe`, so builds run
        in Docker (Linux): `mobile/packaging/` (Dockerfile, build.sh, build.ps1; Flutter 3.47.9, JDK 17, Android SDK
        36 cached in the `flet-build-home` volume) → `mobile/dist/` (git-ignored). Checked on the phone by the user:
        icon, name, splash, login, forms, everything OK
  - [x] Icon A "Defter" (`mobile/assets/icon_android.png`, adaptive background #0F766E), splash
        (`splash_android.png`, the icon's visible circle; without it Flet showed its own logo), splash colors from the
        theme; store art in `docs/store/saving/` (icon.svg source, play_icon_512.png, feature_graphic_1024x500.png)
  - [x] Upload key: `~\keys\butce-defteri\upload-keystore.jks` + `signing.env` (outside the repo; alias `upload`,
        SHA-256 89:27:3A:62:...:55:37); user backs it up. `.\packaging\build.ps1 aab <n>` signs; n grows per upload
  - [x] Store listing texts: `docs/store/saving/listing.md`
  - [x] Play Console (2026-12-02): app created, declarations (`docs/PLAY_STORE.md`), store listing, review account
        `inceleme` on the server, AAB build 1 (0.1.0) in the closed test "Alpha" (Türkiye, list `saving_test_group`)
  - [ ] 12+ testers opted in for 14 days, then apply for production access

## Phase 6: Google Play readiness 🔄 (waiting on the closed test)
Decisions (2026-11-16): package `tr.com.appmanager.saving`; personal developer account (closed test: 12 testers ×
14 days); data controller = the user's name + personal e-mail (from `.env`, approved for publishing); deletion =
request -> 30 days locked (login offers cancel) -> Celery deletes everything; deactivation = user freezes, login
reopens.
- [x] Package name: `[tool.flet] bundle_id = "tr.com.appmanager.saving"`, org `tr.com.appmanager`
- [x] App name (2026-11-28): **Bütçe Defteri** (store title "Bütçe Defteri: Harcama Takibi"; "Hesap Kitap" dropped,
      several apps use it; no Play app or trademark found under "Bütçe Defteri", descriptive so weak as a trademark).
      Shown in `product`, page title, login, onboarding; `CLIENT_APPS["saving"]["name"]` (shared settings, Line Up
      unchanged) → `ClientApp.name` → legal texts' `{{app}}` (filled when read, no new version). Slug, package and
      internal names stay `saving`. DB name updated (`bootstrap`)
- [x] Play Console declarations: `docs/PLAY_STORE.md` (privacy URL, app access, ads, IARC, audience 18+, financial
      features, data safety table, closed test steps, legal notes: KVKK md. 9 Cloudflare, VERBİS)
- [x] Legal texts + consents (shared `accounts` app); live check 30/30 (API: lists, Markdown body, web pages,
      register without/partial/full consent, consents GET/POST, login payload; stub UI: register checkboxes, reader,
      gate disabled until all checked, enter_app -> gate, settings screen). Fix: consent dates sent in local time
  - [x] `LegalDocument` (per app/kind, auto version, immutable once published, Markdown + placeholders
        `{{controller}}`/`{{email}}` from `LEGAL_CONTROLLER_NAME`/`LEGAL_CONTACT_EMAIL`), `LegalAcceptance`
        (user, document, time, IP via X-Real-IP, user agent)
  - [x] API: `GET legal/<app>/`, `GET legal/<app>/<kind>/` (public), `GET/POST auth/consents/`; register requires
        `accepted_documents` (all current required docs); `pending_legal` in user payload (login/register/me)
  - [x] Public pages `/legal/<app>/<kind>/` (Google Play privacy URL); admin: drafts editable, publish / new
        version actions, read-only acceptance log; `publish_legal_documents <app>` from `legal_texts/<app>/*.md`
  - [x] Texts: `legal_texts/saving/privacy.md`, `kvkk.md` (actual processing: no card numbers, statement files
        deleted after parsing, device-only settings, Cloudflare transit, 30-day deletion, KVKK md. 11 rights)
  - [x] Mobile: register checkboxes ("Okudum, kabul ediyorum" / KVKK "Okudum, bilgilendirildim") with reader;
        gate before the app when `pending_legal` (new version); Diğer > Gizlilik ve KVKK (accepted version/date);
        legal links on login; built app never downloads the font (system font if not bundled)
- [x] "Sorun bildir" (live: 7 real reports from release builds handled in admin; file attachments not yet used by a real report)
  - [x] Shared app `support`: `IssueReport` (category bug/statement/suggestion/other, message, context JSON,
        related_type/id + snapshot, status new/in_progress/resolved/closed, response shown to the user),
        `IssueAttachment` (private storage, source upload/statement, deleted_at; file removed on row delete)
  - [x] `support.registry`: client apps register snapshots; `saving_budget` registers "saving.statement" (bank,
        parser, status, error, period, line counts by action; no file content or line texts)
  - [x] API `support/issues/` GET own / POST multipart (`attachments` ≤3, `statement_file`, 10 MB each,
        pdf/xlsx/xls/csv/images/txt, consent required with files, throttle 30/hour); admin: status/response,
        snapshot + context view, staff-only attachment download; nightly `purge_issue_attachments` (resolved/
        closed or older than 30 days)
  - [x] Mobile: bug icon in the home header (all tabs), "Bildir" on every error toast (form opens with the error),
        Diğer > Destek (Sorun bildir, Bildirimlerim with status/response), statement preview: icon + "Okumada bir
        sorun mu var? Bildir" (failed: "Bu ekstreyi bize bildirin"); statements uploaded in this session stay in
        device memory (last 3, cleared on logout) and are attached with consent, otherwise the user can pick the
        file again; technical info shown before sending
  - [x] Texts v2: privacy/kvkk sections for bug reports (data, purpose, 30-day attachment retention);
        PLAY_STORE.md data safety rows (user-generated content, app performance data, files)
- [x] Account freeze + deletion
  - [x] `User.account_status` active/deactivated/deletion_pending + `status_changed_at`, `delete_after`; login
        still works (client shows reopen / cancel); `AppPermission` refuses client APIs for non-active accounts
        (403 `account_inactive`); auth/support endpoints keep working
  - [x] `accounts.lifecycle`: deactivate, request_deletion (+30 days, `ACCOUNT_DELETION_GRACE_DAYS`), reactivate,
        delete_account (registered cleanups first: saving_budget removes Transaction/Series because of PROTECT to
        Account, leftover statement files; then the user row cascades); every change revokes all refresh tokens
  - [x] API `auth/account/deactivate|delete/` (password, throttled), `auth/account/reactivate/`; user payload has
        `account_status`, `delete_after`; nightly `delete_scheduled_accounts` (02:15)
  - [x] Web page `/account/delete/<app>/` (Google Play URL; credentials + confirmation, 10 failed tries / 15 min
        per IP); shared public template; admin: status columns/filter, actions "Silme talebi oluştur" and
        "HEMEN kalıcı sil" (the standard delete page is blocked by PROTECT); `delete_account <app> <user> [--now]`
  - [x] Mobile: Diğer > Hesap (Hesabı dondur / Hesabı sil: points, password, confirmation, red button) -> signed out
        with a message; status screen after login (reopen / cancel deletion) before the consent gate
  - [x] `core.exceptions`: custom error codes reach the client (`{"detail", "code": "account_inactive"}`)
  - [x] Live check 27/27 (API, web page, mobile stub) + permanent deletion of a user with transactions, recurring
        series, trade and report attachment via `delete_account --now`: 3/3 (login gone, username free, no data)
- [x] App icon + splash, version/build number, signed AAB, store listing, closed test (see Phase 5 step 4)

- [x] `manage.py bootstrap` (accounts, idempotent, run after every deploy): client apps from `settings.CLIENT_APPS`
      + `publish_legal_documents` per app. DEPLOY.md uses it

- [x] Account form (2026-11-17): "Kart yok / Kredi kartı var" toggle and card name field removed; a card always belongs
      to a bank account, so bank accounts just have an optional "Kredi kartı ekstre kesim günü" (hidden for cash).
      Existing card names are kept (PATCH), lists fall back to "<hesap> kartı". Checked 5/5 against live API

- [x] Toasts are floating SnackBars (above the bottom bar and the + button instead of pushing it up)
- [x] Every toast closes itself after 5 s, error toasts with "Bildir" too (`persist=False`; Flutter keeps snack bars
      with an action open by default) (2026-11-19)
- [x] Screens stay in sync (2026-11-19): `ApiClient.on_change` fires after every successful write (not GET, not
      auth/); `AppState.data_changed` waits 0.4 s (one refresh per burst of requests), reloads accounts/categories
      if they changed, then refreshes every open screen in the stack (screens link themselves: `view.data = self`)
      and the current home tab. Forms have no refresh, so typed input is never lost; one failing screen doesn't
      stop the others
- [x] Fix: picked dates were one day early (2026-11-19). Flet carries datetimes as UTC, so the chosen day's local
      midnight (UTC+3) arrived as the previous day 21:00 and `.date()` took that day -> a payment due tomorrow
      became today and auto-pay marked it paid at once. `form_kit.picked_day` (all DateChips) fixes it.
      Backend: editing date / auto-pay re-applies the auto-pay rule (`sync_auto_pay_status`: due -> paid on its
      date, moved to the future -> pending)
- [x] Pending auto-pay rows also show the quick "Öde" / "Alındı" button (pay before the due day)
- [x] Archive only offered when deleting: "Arşivlendi" switches removed from account/category forms; the delete icon
      opens Sil / Arşivle (Arşivden çıkar) / Vazgeç with a short explanation; deleting an account with records shows
      the 409 message. Backend: archive filter only on list actions (archived rows reachable by id). Checked 8/8
- [x] Fix (regression from 53837d0): `core.exceptions` crashed on Django Http404 (no `.detail`) -> every 404 was a
      500; now 404 again
- [x] Notch / camera cutout (2026-11-19): views without an AppBar (every QuickForm incl. payment detail, login) slid
      under the status bar, top buttons unreachable. `router.safe_area` wraps every pushed/reset view in a SafeArea
      (keeps the view's alignment/spacing; views already starting with a SafeArea untouched) -> covers future views
- [x] Delete a card statement cycle (2026-11-19): Hareketler -> Ekstre row -> trash icon -> confirm -> all card
      transactions of that account cycle deleted (`POST transactions/delete-cycle/`, same cycle rule as bulk-status,
      investment mirrors kept). Re-importing the statement afterwards works (dedupe keys are gone with the rows)
- [x] Issue reports pass (2026-11-28), statuses set in the dev DB:
  - "Vade otomatik seçilince ilk vadesi gelmese de ödeniyor": already fixed on 2026-11-19 (picked_day); re-checked
    9/9 in a rolled-back shell run (recurring / installment / single entry due tomorrow stay pending, due today ->
    paid, daily task on the due day, moved to the future -> pending) -> resolved
  - Hint text disappears on focus, comes back on blur (`form_kit.hide_hint_on_focus`: big_amount, inline_text,
    plain_input, entry description, report message) -> resolved
  - Ready names for recurring / installment entries (Kira, Aidat, Elektrik, Su, Doğalgaz, İnternet, Telefon,
    Netflix, Spotify, Kredi taksiti; income: Maaş, Kira geliri): a tap fills the name and selects the matching
    default category -> resolved
  - Back button could not close "Ekstre yükle" opened from the + menu: the dialog opened while the sheet was still
    closing; the chosen tile's action now runs on the sheet's `on_dismiss` -> resolved (check on the device)
  - "Kategori dağılımında gelir listelenmiyor": closed (not planned for now)
  - [x] Statuses set on the production DB (checked 2026-12-13); fixes shipped in build 1, no new reports since

## Statement reader v2: one general engine ✅
Why (2026-11-16): VakıfBank switched its card statement from US to Turkish number format (+ points column,
"Son Taksit") and the regex parser read 0 rows; per-bank regexes break on small layout changes.
- [x] `statements/` rewritten, per-bank parsers removed: `layout.py` (words + positions -> lines; date rows; amount
      columns from right/left/center alignment clusters; roles from header phrases), `tokens.py` (TR/US amounts with
      +/- markers, dates incl. "05 Ekim 2026", installment notes 2/6, 3. Taksit, AxN=T, 2x1.136,50, Son Taksit),
      `profiles.py` (bank from the non-row text, Enpara before QNB; card vs account by hints), `engine.py` (card:
      purchase sign from payment rows or the total; payments kept as `card_payment` lines; summary rows -> previous
      balance; installment dates; account: amount/debit/credit, sign from running balance if unsigned, wrapped
      description lines, FAST/EFT cleanup, ref no; Excel by header keywords; holder name)
- [x] Self-check on every statement: card previous + rows = debt, account running balance; `check_status`/`message`
      stored on StatementImport, shown on the preview (✓ / ⚠ with the difference + "bize bildirin"), flagged in the
      list, included in issue-report snapshots
- [x] Duplicate guard also by date + amount + kind of earlier imports (descriptions may change with the reader)
- [x] Checked on all 9 samples (docs/extre_example, never committed): all read and verified against the statement
      totals (before: 3 failed); vs. old output: account PDF/Excel, Enpara, QNB identical; differences are fixes
      (VakıfBank "kalan 2" was points, "2. taksit" -> 2/3, Garanti period from previous cut-off). Also verified with
      header recognition disabled (unknown-bank simulation): all 8 PDFs read and verified
- [x] Live check 8/8: November card statement uploaded -> ready, check ok (29.338,38), 32 lines, payment
      skipped as card_payment, installments 1/3 + 3/3, confirm, re-upload -> 31 duplicate + 1 card_payment;
      test data removed, sample copies deleted from the container

## Statement reader accuracy ✅ (2026-11-28)
Why: the Yapı Kredi statement read every row but failed the self-check (previous balance label unknown, the
"Kalan Tutar/Taksit" column unread, restructured-loan rows dated 2025). Goal: measure first, then improve.
- [x] Sample set + regression check: `statements/samples.py`, commands `make_statement_sample` (engine input with
      names / addresses (block under the addressee, address words, 81 provinces) / card, IBAN, customer, TC, phone
      numbers / e-mails masked; positions, amounts, dates, installment notes, labels and bank names kept; verifies the
      fixture reads exactly like the original) and `check_statements` (every fixture vs `<name>.expected.json`,
      `--accept`). 10 samples (VakıfBank account PDF + XLSX, VakıfBank card ×2, Enpara, Garanti ×3, QNB, Yapı Kredi),
      all 10 read like the originals; masked text reviewed by eye. Baseline stored before any engine change
- [x] Engine input split from files (`layout.extract_pages` / `engine.read_table` -> `parse_pdf_pages` /
      `parse_table`, `registry.read_input` / `parse_input`), so fixtures and files take the same path
- [x] `vocabulary.py`: every label word in one place (table header roles, summary roles + ignore list, row words,
      date / holder / balance patterns). Header words drop a glued "(TL)"; "Kalan Tutar/Taksit" = installment column
- [x] `summary.py`: card summary read without bank code: "label : amount" (amount may be right-aligned far away),
      grids / equations (labels on 1-4 lines above the amounts, matched per heading by position; running text and
      date lines stop the label search), table summary rows. `readings()` keeps combinations that agree with
      themselves (previous + charges + cash + fees - credits = debt); all 8 card samples give a full reading
- [x] `card.py`: undated lines under a row -> detail text ("N / M taksidi" read), breakdown (first lines summing to
      the row amount: Anapara + Faiz + BSMV + KKDF) or orphans (rows whose date line is missing). Every
      interpretation (purchase sign × orphans none / all / single × summary readings) is evaluated; the one with
      the most passed checks wins, the most likely on a tie. Checks: balance, charges, credits (refunds may be netted)
- [x] Line flags (`ParsedLine.flags` -> `StatementLine.flags`): installment_date (info), old_date (non-installment row
      > 45 days before the period -> cut-off date), date_outside, from_detail, suspect (difference = line amount),
      suspect_sign (difference = 2 × line amount), balance_break (account row where the running balance breaks).
      Account check also compares the printed closing balance. Messages name the difference and the flagged lines
- [x] Yapı Kredi: ok (76,35 debt, 10.225,71 charges, 20.298,72 credits), installments 20/40 and "kalan 20", old
      dates on the cut-off; other 9 samples: same dates/amounts, now with charges/credits checks
- [x] Fault injection (in memory): a row losing its date is recovered (from_detail, check ok); dropped row -> mismatch
      with the difference; flipped sign -> that row flagged suspect_sign; account amount misread / row missing -> the
      row flagged balance_break
- [x] Reading quality: `StatementReadLog` (anonymous: bank, type, file type, engine version, checks, line / flagged
      counts; on confirm: lines included/excluded differently than suggested + categories changed; outlives the
      statement record and account deletion, holds no personal data). `StatementLine.suggested_action/category`,
      `StatementImport.check_details`, migration 0011. Admin: check_status column/filter, line flags, "Okuma
      kalitesi" page (per bank / type / file type, period and engine version filters, problems first)
- [x] Mobile preview: per-check list when something is off, line notes (⚠ warn / info), "Yalnızca kontrol gereken
      satırlar" switch, Excel hint for PDFs that did not verify
- [x] Live check 14/14 (rolled back): upload -> ready/ok, 3 checks, flags, suggestions, API fields, review counted on
      confirm, log kept after statement delete, failed read logged, admin pages; no files left
- [ ] Privacy text (decision): mention anonymous reading statistics; using statements sent with "Sorun bildir" as
      masked samples needs its own sentence (the report consent says "inceleme için")
- [ ] OCR for scanned PDFs (later, if such statements appear: PaddleOCR words + positions into the same engine)

---

## Notes / Decisions
- Monetization (2026-11-28): v1 ships **free, no ads** (no Play payments profile needed). Pro subscription in v1.x via
  our own Flet extension wrapping RevenueCat `purchases_flutter`, reusing shared `billing` (`Entitlement` "pro",
  RevenueCat webhook per app). Pro features to be decided (idea: unlimited statement reads, detailed reports, full
  portfolio, export). Ads only if income falls short (free users, sensitive categories blocked). Adding Pro needs: a
  Play payments profile + payouts bank account, privacy/KVKK new version (Google Play, RevenueCat abroad transfer),
  data safety update.
- No django-celery-beat: schedules live in code (`CELERY_BEAT_SCHEDULE`).
- No CORS package: Android native client does not need it.
- Both environments run with `DEBUG=False`; errors are visible in `docker compose logs web`.
- Production server is updated only from GitHub (`git pull` + `docker compose up -d --build`); never edit code there.
- Celery worker does not auto-reload: `docker compose restart celery_worker` after task code changes.
- Login payload: `{"app": "saving", "identifier": "<username or email>", "password": "..."}`.
- Account types are only bank/cash. No credit card accounts: card spending (manual or from card statement import)
  is an expense on the related bank account; balance = money available to spend. Card installments = installment plan.
- Accounts/categories referenced by transactions: account delete is PROTECTed (409, archive instead); category delete sets NULL.
