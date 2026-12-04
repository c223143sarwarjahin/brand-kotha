# BrandKotha — Master Production Implementation Plan (v3.0)

**Product:** BrandKotha (`brandkotha.com`) — Bangladesh's Brand & Creator Collaboration Marketplace
**Prepared for:** Team A (Kalpona Koly, Mahir Tajuar Akash, Rawfun Shovon, **Sarwar Jahin**)
**Supersedes:** v2.0 (12 serial phases) — see [IMPLEMENTATION_PLAN_REVIEW.md](IMPLEMENTATION_PLAN_REVIEW.md) for the 6 blockers / 12 high / 18 medium findings that forced this rewrite.
**Baselines:** [BrandKotha_PRD_and_TRD_v2.md](BrandKotha_PRD_and_TRD_v2.md) · [ARCHITECTURE.md](ARCHITECTURE.md) (ADR 001–009) · [UI/UX v2.0 prototype](brandkotha_bangladesh_s_1_brand_creator_collaboration_marketplace_ui_ux_prototype.html) + 60 screenshots
**Policy:** Zero spend through the closed trial · zero compromise on security, data integrity or mobile UX · every phase has an executable exit gate

---

## 1. Locked decisions (do not relitigate without a new ADR)

| # | Decision | Recorded as |
| :--- | :--- | :--- |
| 1 | **Reviews are gated on an `APPROVED` deliverable**, not on pitch acceptance. Fallback unlock at `ACCEPTED` + 7 days so a silent counterparty can't block a legitimate review. | ADR 005 · amends PRD §8.3 |
| 2 | **One canonical conversation per user pair** + a campaign/deal switcher in the chat header. No `application_id` on conversations. | ADR 006 |
| 3 | **Brands get their own `brand_profiles` table.** `profiles` stays creator-shaped with its NOT NULL guarantees intact. | ADR 007 |
| 4 | **Argon2id runs at OWASP-minimum parameters (19 MiB / t=2 / p=1) in trial**, raised to 64 MiB / t=3 / p=4 only on hardware that can carry it. Params are config, and the cost factor is stored alongside the hash so existing passwords rehash transparently on next login. | ADR 008 · amends TRD §4 |
| 5 | **Celery, Celery Beat and Web Push are deferred out of R1.0.** Email via `BackgroundTasks`, EXIF stripping synchronous, scheduled jobs via an external free cron hitting an authenticated admin endpoint. Celery returns with monetization. | ADR 009 |
| 6 | **Deployment: Render (API) + Cloudflare (web, CDN, DNS, WAF, R2) + Neon (Postgres).** Vercel is excluded — its Hobby plan is non-commercial-only as of Sept 2026 and BrandKotha monetizes. | ADR 009 · §3 |
| 7 | **`platform_settings` in Postgres is the only source of truth for `charge_enabled`.** `Settings.CHARGE_ENABLED` is deleted from `config.py` and `.env.example`. | ADR 004 clarified |
| 8 | **Unverified users may browse, but may not pitch or publish campaigns.** | §4 · A2 |

---

## 2. Free stack (verified December 2026)

Everything below is OSS or a free tier with no card-required surprise, except where the caveat column says otherwise.

### Backend (`apps/api`)

| Concern | Choice | Note |
| :--- | :--- | :--- |
| Toolchain | **`uv`** + Python **3.12** pinned + committed `uv.lock` | Replaces `requirements.txt`'s `>=` floors. Satisfies TRD §3's "deterministic lockfiles", which the repo does not currently have. The dev machine only has Python 3.14, on which `passlib` and several wheels break — `uv python install 3.12` fixes this without touching the system Python. |
| Web / validation | `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings` | — |
| DB | `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `uuid6` | `uuid6.uuid7()` replaces `uuid.uuid4` for real time-ordered PKs |
| Auth | **`pwdlib[argon2]`**, **`pyjwt[crypto]`** | Drops `passlib` (unmaintained, broken by the 3.13 `crypt` removal) and `python-jose` (unmaintained, known advisories) |
| Sanitization | **`nh3`** | Rust/ammonia; `bleach` is archived. Amends TRD §11 |
| Rate limiting | **Custom Redis sliding-window** dependency | Not `slowapi`: it can't limit WebSockets, forces `request` into every signature, and can't express "30 pitches/day **per creator**" |
| Cache / tokens / Pub-Sub | `redis` | Refresh tokens, revocation, rate limits, WS tickets, settings cache, chat fan-out |
| Media | `boto3` (S3-compatible), `pillow` (EXIF strip), `python-magic` (magic bytes) | `python-magic` needs system **`libmagic1`** in the image — currently missing |
| Email | `httpx` against **Resend** (dev) / **Brevo** (trial) behind one `EmailProvider` interface | Resend 3,000/mo · Brevo 300/day |
| Observability | `structlog`, `prometheus-fastapi-instrumentator`, `sentry-sdk[fastapi]` (no-op when `SENTRY_DSN` unset) | — |
| QA | `pytest`, `pytest-asyncio`, `pytest-cov`, `fakeredis`, `ruff`, `mypy`, `bandit`, `pip-audit`, `gitleaks` | — |

### Frontend (`apps/web`, `packages/api-client`)

`next` 15 · `react` 19 · `tailwindcss` 3 · `@tanstack/react-query` 5 · `zustand` 5 · `react-hook-form` + `zod` + `@hookform/resolvers` · `sonner` · `chart.js` + `react-chartjs-2` · `lucide-react` · `clsx` + `tailwind-merge` · `openapi-typescript` + `openapi-fetch` · `@playwright/test` + `@axe-core/playwright` · `msw` (mock the API before a module lands)

> PRD/TRD still say **Next.js 14**; the repo is Next 15 + React 19. Corrected in Phase A0's docs task.

### Local services (Docker)

PostgreSQL 16 · Redis 7 · **LocalStack S3** (S3-compatible, dev only — swapped in for MinIO; see A0 note below) · **Mailpit** (SMTP catcher). No Celery services — see ADR 009.

---

## 3. Deployment topology

```
                     Cloudflare (free: DNS, TLS 1.3, WAF, CDN)
                      │                              │
        ┌─────────────▼──────────────┐   ┌───────────▼─────────────┐
        │ Cloudflare Workers / Pages │   │  Render Web Service     │
        │ Next.js 15 (OpenNext)      │──▶│  FastAPI + Uvicorn      │
        │ free · commercial OK       │   │  free 512MB / 0.1 CPU   │
        └────────────────────────────┘   └───────────┬─────────────┘
                                                     │
              ┌──────────────────────┬───────────────┼────────────────┐
              ▼                      ▼               ▼                ▼
       Neon Postgres 16      Render Key Value   Cloudflare R2    Resend / Brevo
       free · 0.5 GB         free · 25 MB       free · 10 GB     free email
                             (NOT persisted)    zero egress
                                                     ▲
                                        cron-job.org (free) ──┘
                                        warm-ping + nightly jobs
```

**Accepted constraints, to be written into `DEPLOY_RUNBOOK.md` verbatim:**

1. **Spin-down.** Render free sleeps after 15 min idle (~60 s wake) and allows 750 instance-hours/month **per workspace** — exactly one always-warm service. A free external cron pings `/api/v1/health/live` every 10 minutes. A second always-on free service is not possible; this is why Celery is deferred.
2. **Render Key Value is 25 MB and not persisted to disk — data is lost on restart.** Refresh tokens, revocation keys, rate-limit counters and WS tickets all vanish, logging everyone out. Therefore: `get_current_user` treats **`users.status` in Postgres as authoritative** for suspension, with the Redis key as a fast path only; the frontend must handle a 401 on refresh as "log in again", not as an error state.
3. **0.1 CPU / 512 MB.** Hence ADR 008's Argon2id parameters, one Uvicorn worker, and a hard ceiling on concurrent WS connections. Redis Pub/Sub fan-out is still built (TRD §2.1) but is not load-bearing at one instance — it is what makes horizontal scaling possible later, and it must be tested with two local workers.
4. **Neon free autosuspends.** First query after idle pays a cold start. The warm-ping endpoint touches the DB so this lands on the pinger, not on a user.
5. **Not free:** the `brandkotha.com` domain (~৳1,200/yr), required only at PRD Stage 5. Everything through the closed trial runs on a free subdomain at ৳0.
6. **Upgrade path, when monetization turns on:** Render Starter web + worker + Key Value ≈ $21/mo (~৳2,500), or a Hetzner CX22 VPS ≈ ৳500/mo running the whole compose stack. Decide at Stage 4, not now.

---

## 4. Phase breakdown

Two tracks run in parallel after A1. The **backend is the critical path**; the frontend builds against the generated typed client with MSW mocks and swaps to the live API as each module lands.

### Every phase's exit gate also requires

- CI green on the PR (lint · format · `mypy` · `bandit` · `pip-audit` · `gitleaks` · `pytest --cov` · `alembic check` · `pnpm typecheck` · `pnpm build`)
- `make codegen` run, `@brandkotha/api-client` regenerated, `tsc --noEmit` clean
- **Docs updated in the same PR:** `docs/sarwar_logs.md` entry · new/changed ADR in `ARCHITECTURE.md` · PRD/TRD deltas · `README.md` if commands changed

---

## Track A — Backend

### A0 · Foundation: toolchain, test harness, CI, hardening — **M**

**Goal:** make every later exit gate executable. Nothing in v2.0 built this, which is why its Phase 0 gate was unreachable.

1. **Toolchain:** adopt `uv`; pin `requires-python = ">=3.12,<3.13"`; generate and commit `uv.lock`; rewrite `scripts/setup.sh` to assert the interpreter version and fail loudly otherwise; rewrite `Dockerfile.api` to `uv sync --frozen`.
2. **Test harness** (the single most load-bearing deliverable in this plan): `tests/conftest.py` with a session-scoped test database running `alembic upgrade head`, per-test transaction rollback, `app.dependency_overrides[get_db]`, an `httpx.AsyncClient` + `ASGITransport` fixture per role (`creator`, `brand`, `admin`, `second_brand` for cross-tenant tests), `fakeredis` wiring, and data factories for user+profile / brand+profile / campaign / application.
3. **Fix the test runner:** `make test` → `pytest --cov` (it currently runs `python -m unittest discover`, which is red and silently skips every async test). Convert `tests/test_matching.py` off `unittest.TestCase`.
4. **CI from day one** (`.github/workflows/ci.yml`): `ruff check` · `ruff format --check` · `mypy app` · `bandit` · `pip-audit` · `gitleaks` · `pytest --cov` against Postgres 16 + Redis 7 service containers · `alembic check` (autogenerate must produce an **empty** diff) · `pnpm typecheck` · `pnpm lint` · `pnpm build` · multi-stage Docker build.
5. **Clear existing lint/type debt:** remove the unused `Union` / `AnyHttpUrl` / `field_validator` imports in `config.py` and the unused `Index` / mixin imports in `review.py` and `settings.py`; annotate `main.py:root()`, the middleware and both health handlers; add `[tool.mypy]` with `plugins = ["pydantic.mypy"]` and documented per-module overrides. Land a green baseline before adding `--strict`.
6. **Complete the RFC 7807 contract:** handlers for `RequestValidationError` (422), bare `HTTPException`, and unhandled 500 — today only `ProblemDetailException` is mapped, so TRD §6's "all errors are RFC 7807" is false and Phase B0's `ErrorBanner` would have no `correlation_id` to show. One test per handler.
7. **Production config guard:** a `model_validator` that refuses to boot when `ENVIRONMENT=production` with a default `JWT_SECRET_KEY` or `DEBUG=True` (which currently feeds `echo=DEBUG`, logging every SQL statement and its parameters); a comma-separated `BACKEND_CORS_ORIGINS` parser (the field is typed `List[str]`, so a plain env value crashes at boot today). Tests for both.
8. **Delete `Settings.CHARGE_ENABLED`** from `config.py` and `.env.example` (ADR 004 / locked decision 7).
9. **`structlog`** JSON logging with `X-Request-ID` correlation and redaction of `authorization`, `cookie`, `password`, `gateway_secret`.
10. **Real `/health/ready`:** async `SELECT 1` + Redis `PING`, HTTP 503 with RFC 7807 when degraded.
11. **Container hardening:** add `libmagic1` to the runtime stage (`python-magic` fails without it), a non-root `USER`, and a `HEALTHCHECK`.
12. **Compose:** add LocalStack S3 (auto-create `brandkotha-media` via its init-hook) and Mailpit. No Celery services. **Amendment (A0, executed):** MinIO was the originally planned S3-compatible dev store, but its container images are no longer on Docker Hub, `quay.io/minio/minio` now requires an authenticated pull, and the `dl.min.io` binary endpoints return `410 Gone` — its free distribution has been withdrawn. LocalStack's S3 service is the replacement: free, anonymously pullable, genuinely SigV4-compatible, and a drop-in for the boto3-based `MediaStorage` adapter, which only needs an S3-compatible `endpoint_url`. Pinned to `localstack/localstack:4.0` specifically — its own `latest`/`stable` tags resolve to a build that refuses to start without a paid `LOCALSTACK_AUTH_TOKEN`; `4.0` is confirmed `"edition": "community"`.
13. **Fix `scripts/generate-client.sh`** — it runs `python3 -c "from app.main import app"` from the repo root where `app` isn't importable, then hides the failure with `|| true`. Correct the cwd, remove `|| true`, emit `schema.d.ts` + a typed `openapi-fetch` client.
14. **Docs:** correct Next.js 14 → 15 across PRD/TRD; record `nh3`-over-`bleach` and the JWT-refresh-token deviation from TRD §4 as amendments rather than silent divergence.

**Exit gate:** CI green on a PR. `make test` runs pytest and passes. One authenticated integration test and one cross-tenant 403 test pass against a real Postgres. `/health/ready` returns 503 with Redis stopped. A `uv sync --frozen` on a clean clone reproduces the environment exactly.

---

### A1 · Schema `002_prototype_alignment` + seed — **M**

1. `UUIDv7PKMixin` → `uuid6.uuid7()`.
2. **`brand_profiles`** (ADR 007): `id` FK→`users.id`, `brand_name`, `industry`, `website_url`, `budget_min_bdt`, `budget_max_bdt`, `bio`, `past_campaigns`, `logo_url`, `is_verified`, membership/featured/aggregate columns, timestamps.
3. `profiles` (creators): add `city`, `engagement_rate NUMERIC(5,2)`, `avatar_url`, **and `created_at`/`updated_at`** — the table has no timestamps today, so PRD §3's "profile completion within 24 h of registration" KPI is unmeasurable.
4. `campaigns`: add `deadline DATE`, `content_format`, `objective`, `dos`, `donts`, **`reference_links` JSONB** (not `references` — a reserved SQL word), `screening_question`.
5. `applications`: add `screening_answer`, `proof_url`, `deliverable_status` ENUM(`IN_PROGRESS`,`SUBMITTED`,`REVISION_REQUESTED`,`APPROVED`), `revision_notes` JSONB.
6. `platform_settings`: add `profile_boost_bdt` 199, `campaign_boost_bdt` 499, `sponsored_banner_bdt` 1499, `verified_badge_bdt` 499.
7. New tables: `disputes`, `user_blocks` (unique pair), `shortlists`, `analytics_events`. **No `notifications`, no `failed_jobs`** — deferred with push and Celery (ADR 009).
8. **`op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")` inside the migration.** It currently exists only via `docker/postgres/init-extensions.sql`, which does not run in CI service containers or on Neon — so the GIN indexes would fail everywhere but one laptop.
9. **Repair the drift from `001`:** every enum column was written as a bare `sa.String(50)` with no CHECK, while the models declare `Enum(native_enum=False)` (VARCHAR + CHECK). Add the constraints, add the `featured_until DESC NULLS LAST` term that `idx_campaigns_search` is missing (TRD §5, and exactly the term the featured-pinning query needs), and fix the `created_at` sort direction on `idx_apps_creator` and `idx_payments_user_status`.
10. Drop `updated_at` from `AuditLog` so "append-only immutable" is true.
11. **Match-score SQL expression** (see A4) plus its supporting index, with parity fixtures proving it equals `engine.py` for every boundary case.
12. GIN trigram indexes on `profiles(display_name, handle)`, `brand_profiles(brand_name)`, `campaigns(title)`.
13. **Expand/contract policy written down:** add nullable → backfill → enforce `NOT NULL` in a later migration. Never rename in place. TRD §15 claims zero-downtime migrations; this is how that claim is kept.
14. Idempotent `app/db/seed.py` (`make seed`): singleton settings (`charge_enabled=False`), Dhaka/Chattogram Beauty · Fashion · Food · Tech demo brands, creators, campaigns, pitches, conversations, reviews, payments. Plus **`make create-admin`**, a one-shot CLI writing an `audit_logs` entry — `/auth/register` correctly refuses `ADMIN`, so without this no admin can exist in production.

**Exit gate:** `alembic upgrade head` then `alembic downgrade -1` round-trips cleanly on Postgres 16 **and on Neon**. `alembic check` reports no diff. `make seed` is idempotent across three consecutive runs. Match-score parity fixtures pass.

---

### A2 · Auth, RBAC, paywall, security middleware — **L**

1. `core/security.py` → `pwdlib[argon2]` at ADR 008 parameters (cost factor stored with the hash; transparent rehash on next login) and `pyjwt` with `jti` on both tokens.
2. `app/modules/auth/`: `register` (CREATOR/BRAND only, never ADMIN; password ≥ 8 with complexity; async verification email), `login`, `refresh` (Redis rotation + reuse detection that revokes the whole token family), `logout`, `verify-email`, `forgot-password`, `reset-password`, `me`.
3. `app/api/deps.py`: `get_current_user` — **`users.status` in Postgres is authoritative** for suspension, Redis `revoked_user:{id}` is a fast path only (Render's Key Value is not persisted, see §3.2); `require_role(*roles)` → 403 RFC 7807; `require_verified_email` on pitch-submit and campaign-publish only (locked decision 8); `require_active_membership` → 402 `MEMBERSHIP_REQUIRED` when `charge_enabled` and membership expired, exempting `/billing/*` and `/auth/*`.
4. **Settings cache:** read `platform_settings` through Redis with explicit invalidation on `PATCH /admin/settings` and a short TTL backstop. Without this the paywall guard is a DB round-trip on every authenticated request.
5. **Custom Redis sliding-window limiter:** 5/min register · 10/min login · 60/min search · **30 pitches/day per creator**. In-memory fallback for `make dev-no-redis`, which is fenced as local-only in the Makefile help and the runbook — it disables the Redis kill-switch path and must never describe a deployed environment.
6. **`Idempotency-Key`:** cache scoped by `user + method + path + body-hash`, 24 h; never cache 5xx; `409` when a key is reused with a different body.

**Exit gate:** integration tests pass for registration, login, refresh rotation, replay-detection family revocation, suspension kill-switch (both the Redis path and the Postgres-authoritative path with Redis flushed), paywall on/off, email-verification gating, every rate limit, and idempotent replay.

---

### A3 · Profiles, discovery, shortlists, media — **M**

1. `GET/PUT /profiles/me` (role-dispatched across `profiles` / `brand_profiles`, returns completeness %), `GET /creators` (filters `niche`, `platform`, `city`, `min_followers`, `max_followers`, `max_rate`, `verified_only`, `q` trigram; sorts featured-first then rating/followers/rate; cursor pagination), `GET /creators/{handle_or_id}`, `GET/POST/DELETE /shortlists`.
2. `POST /media/presign` (jpeg/png/webp/pdf; 5 MB avatars, 15 MB portfolio/proof; LocalStack locally, R2 in deploy) and `POST /media/confirm` → **synchronous** magic-byte check + EXIF GPS strip (ADR 009; files are small enough that a worker buys nothing).
3. `analytics_events` for `user.registered`, `profile.completed`, `search.executed` — written **fire-and-forget off the request path**, since `search.executed` would otherwise put a synchronous insert on the hottest read endpoint against a p95 < 150 ms budget.

**Exit gate:** tests cover `extra="forbid"` rejection, every filter and sort combination, featured pinning, shortlist cross-tenant isolation, and a real EXIF-GPS-bearing JPEG round-tripped through LocalStack S3 with its GPS tags gone.

---

### A4 · Campaigns, matching, single-pitch state machine — **L**

1. `POST /campaigns` (BRAND, full rich brief), `GET /campaigns` (filters + `q` trigram; attaches `match_score` + `match_breakdown` for creators; featured pinned), `GET /campaigns/{id}`, `PATCH /campaigns/{id}` (owner only), `GET /campaigns/mine` with pitch counts, `POST/DELETE /campaigns/{id}/save`.
2. **Match-score ranking, resolved.** v2.0 promised `sort_by=match_score` with cursor pagination over a score computed in Python — which cannot order or paginate in SQL, so page 2 would not be the second-best matches. TRD §10 already specified the fix ("mirrored in SQL") and v2.0 dropped it. The formula is three `CASE` expressions over indexed columns:

   ```sql
   (CASE WHEN lower(p.niche) = lower(:category) THEN 50 ELSE 0 END)
   + (CASE WHEN p.platform = :platform THEN 25 ELSE 0 END)
   + (CASE WHEN p.rate_or_budget_bdt <= :budget THEN 25
           WHEN p.rate_or_budget_bdt <= (:budget * 1.2)::int THEN 12 ELSE 0 END) AS match_score
   ```

   `engine.py` stays the canonical definition and the explainability source; the SQL expression is used for ordering only, and A1's parity fixtures assert they never disagree. This ranking *is* the product's differentiator per PRD §2.2 — silently mis-paginated "best matches" is not an acceptable shortcut.
3. `POST /campaigns/{id}/pitches` (CREATOR, verified email required, 30/day, campaign must be `OPEN`, `UNIQUE(campaign_id, creator_id)` → 409, snapshots `match_score` + `match_breakdown` + `screening_answer` so the score can't drift when the creator later edits their rate), `GET /pitches/mine`, `GET /campaigns/{id}/pitches` (owner only, `match_score DESC`).
4. `PATCH /pitches/{id}/status`: owner moves `PENDING → ACCEPTED|DECLINED` inside `SELECT … FOR UPDATE`; on `ACCEPTED`, upsert the canonical conversation (`ON CONFLICT DO NOTHING` on the ordered pair, ADR 006); creator may move `PENDING → WITHDRAWN`.

**Exit gate:** `asyncio.gather` concurrency tests prove zero double-acceptance; non-owner brands get 403; duplicate pitches get 409; unverified creators get 403; `sort_by=match_score` returns a globally correct ordering verified across three pages.

---

### A5 · Collaborations, reviews, moderation — **M**

1. `POST /pitches/{id}/deliverable` (creator submits on an `ACCEPTED` pitch → `SUBMITTED`); `PATCH` (brand → `APPROVED`, or requests revision → `revision_count++` capped at 2, third attempt → 422 pointing at dispute escalation).
2. `POST /pitches/{id}/reviews` — **gated on `deliverable_status == 'APPROVED'`**, or `ACCEPTED` + 7 days (ADR 005). Caller must be a participant. `UNIQUE(application_id, from_user_id)`.
3. **Aggregate recomputation, one statement, no read-modify-write**, shared by review-submit *and* admin hide-review:

   ```sql
   UPDATE profiles p SET
     avg_rating   = COALESCE((SELECT ROUND(AVG(r.stars),2) FROM reviews r
                              WHERE r.to_user_id = p.id AND NOT r.is_hidden), 0),
     review_count = (SELECT count(*) FROM reviews r
                     WHERE r.to_user_id = p.id AND NOT r.is_hidden)
   WHERE p.id = :recipient_id;
   ```

   v2.0 said "atomically recomputes" with no mechanism (losing one of two concurrent reviews) and never recomputed on admin hide — so moderating a 1★ review left the public average wrong.
4. `GET /profiles/{id}/reviews` (excludes hidden). `POST/DELETE /users/{id}/block`, `GET /users/blocked`. `POST /disputes`.

**Exit gate:** reviews on a `PENDING`, `DECLINED` or merely-`ACCEPTED`-and-undelivered pitch all 403; the 7-day fallback unlocks; duplicates 409; two concurrent reviews both land and the average is exact; **hiding a review moves the average**; the third revision 422s; blocked pairs cannot message.

---

### A6 · Real-time chat + email notifications — **M** *(was L; Celery removed)*

1. `GET /conversations` (counterparty profile, last message, `unread_count` via the partial index), `GET /conversations/{id}/messages` (cursor, strict pair guard), `POST /conversations/{id}/read`, `POST /ws/ticket` (30 s single-use Redis ticket).
2. `WS /ws/chat?ticket=…`: validate ticket, check `user_blocks`, sanitize with `nh3`, **persist to Postgres before** publishing to Redis Pub/Sub, broadcast message + unread increment. In-process fallback for single-worker local runs.
3. **Operational rules v2.0 left unspecified, all required here:** ping/pong heartbeat + idle timeout · per-user connection cap · max message size · Pub/Sub reconnect with backoff · explicit behaviour when the ticket store has been wiped (Render restart).
4. **Deal switcher** (ADR 006): the thread resolves the active campaign client-side from the pair's accepted applications; the API exposes them on the conversation payload.
5. Email via `BackgroundTasks` behind the `EmailProvider` interface: verification, pitch received, pitch accepted/declined, new-message digest.

**Exit gate:** A↔B delivery verified; C gets 403 on REST and is rejected on WS; blocked pairs rejected; fan-out verified **with two local Uvicorn workers** (proving the Pub/Sub path, not just in-process); heartbeat drops a dead connection; an email lands in Mailpit for each trigger.

---

### A7 · Feature-flagged billing — **M**

Keep v2.0's design; it was the strongest part of that document.

1. `app/modules/billing/gateways/` behind a `create_session` / `verify_webhook` strategy: **`MockSandboxGateway`** (HMAC-signed, deterministic, CI-usable with zero accounts), `SSLCommerzGateway` (`val_id` server-to-server), `BkashTokenizedGateway`, `AamarPayGateway`.
2. `GET /billing/plans` (authoritative prices + `charge_enabled` from `platform_settings`), `POST /billing/checkout` (ignores client prices, `PENDING` payment with unique `idempotency_key`), `POST /billing/webhooks/{provider}` (verify or 401; serializable transaction `PENDING → CONFIRMED` idempotently; grants `membership_expires_at` +30 d / `featured_until` +7 d / `is_verified`), `GET /billing/history`.

**Exit gate:** ten simultaneous identical webhooks credit exactly once; forged signatures 401; a client-supplied price is provably ignored; replayed `gateway_trx_id` is rejected by the unique constraint; an out-of-order webhook for an already-`CONFIRMED` payment is a no-op.

---

### A8 · Admin, audit, observability — **M**

1. `app/modules/admin/` — every route `ROLE_ADMIN`, every mutation writes an `audit_logs` diff: `overview` (North Star + funnel from `analytics_events` + readiness), `GET/PATCH settings` (toggles `charge_enabled`, **invalidating the Redis settings cache**), `payments` + approve/reject, `users` + verify/suspend (sets `users.status` **and** the Redis key, purges refresh tokens), `moderation` (pause/feature campaign, hide review → **recompute aggregates**), `disputes` (transcript by time range per ADR 006), `audit-logs`.
2. `prometheus-fastapi-instrumentator` on `/metrics` (internal-scoped), optional Sentry init.
3. `POST /admin/jobs/run-scheduled` — authenticated endpoint doing the nightly work Celery Beat would have done (membership + boost expiry). Driven by free external cron (ADR 009). Idempotent, safe to call twice.

**Exit gate:** full suite green at **≥ 85 %** overall and **100 %** on `auth`, `matching`, `billing`; every admin mutation produces an audit row; toggling `charge_enabled` changes guard behaviour within one request; the scheduled-jobs endpoint is idempotent.

---

## Track B — Frontend (starts with A1, parallel)

v2.0 put all frontend work in Phases 9–11 behind nine backend phases, with 19 screens on one person and no running product until the end. The dependency isn't real: freeze a module's Pydantic schemas, run `make codegen`, and the screen can be built against the typed client with MSW mocks, then swapped to live.

### B0 · Design system + app shell — **M**
Tokens from the verified prototype (`#059669` emerald, `#ecfdf5` tint, `#fafaf9` stone, `#0f172a` ink; Plus Jakarta Sans + Inter + Noto Sans Bengali; ≥ 44×44 px targets) replacing the current blue/navy config · UI kit (`Button`, `Badge`, `Card`, `Modal`, `SkeletonCards`, `EmptyState`, `ErrorBanner` with `correlation_id`, `MatchScoreRing`, `PlatformBadge`, `StatusBadge`, `MediaUploader`, `sonner` Toaster) · `AppProviders` (TanStack Query, silent refresh interceptor, `AuthHydrator`, `WebSocketProvider` with reconnect + Render cold-start handling) · `PortalShell` (375 px sticky top bar + bottom nav + drawer; desktop sidebar; live unread/pending badges; paywall redirect) · MSW mocks · the 4-state matrix as a reusable pattern.
**Gate:** Storybook-or-equivalent render of every primitive at 375 px and 1440 px, light and dark, zero console errors; axe clean.

### B1 · Public + onboarding, screens 1–4 — **M**
Landing (`charge_enabled`-aware pricing) · login/forgot/reset · dual-role register with Zod · 3-step onboarding wizard, **role-dispatched** across creator and brand field sets (ADR 007).
**Gate:** register → onboarding → login → silent refresh → logout, end to end against live FastAPI, zero hydration errors at 375 px and 1440 px.

### B2 · Creator portal, screens 16–23 — **L** · follows A3–A5
dashboard · feed (live match badges, filters, save) · campaign detail (dos/don'ts, references, single-pitch form + screening answer) · pitches (track status, submit proof, leave review) · chat · profile builder · reviews · billing.

### B3 · Brand portal, screens 5–15 — **XL** · follows A3–A5 · **two people**
dashboard (Chart.js funnel) · post-campaign builder · campaign manager · pitches (match breakdown ring, accept/decline) · discover + shortlist + invite · creator media kit · collabs (approve / request revision ×2 / dispute) · chat with deal switcher · reviews · billing · settings.

### B4 · Admin portal, screens 24–30 — **L** · follows A8
overview · settings (`charge_enabled` master switch + all pricing) · payments ledger · users/verification/suspension · moderation · disputes · audit log viewer.

**Each B-phase gate:** all four UI states exercised per screen · no horizontal overflow at 375 px · touch targets ≥ 44 px · Bengali and English strings render correctly · axe clean · zero console errors.

---

## Phase C · Staging deploy — **M**

v2.0 only *documented* deployment, in a runbook, at the very end — so PRD release Stage 3's trial cohort had nowhere to run and the first real deploy would have been straight to production.

Render service from the repo (auto-deploy from `main`) · Neon project + `alembic upgrade head` in the release command · Render Key Value · Cloudflare Workers/Pages for `apps/web` via the OpenNext adapter · Cloudflare DNS/TLS/WAF + a free subdomain · R2 bucket + CORS, `images.remotePatterns` **narrowed from `"**"` to the R2 host** (an open image proxy today) · Resend/Brevo cutover from Mailpit · cron-job.org warm-ping + nightly `run-scheduled` · GitHub Actions secrets + a `.env`-never-committed check · **encrypted nightly `pg_dump` to R2 and one executed restore drill with its output committed to this repo** (PRD §9's RPO ≤ 15 min / RTO ≤ 60 min is currently asserted, never demonstrated) · UptimeRobot free monitors.

**Gate:** a clean deploy from a fresh clone; the full two-sided flow passes on staging; a restore drill has actually been run and recorded. Team A dogfoods staging for the rest of Track B.

---

## Phase D · Verification and go-live verdict — **L**

1. **Playwright E2E** at 375×812 (throttled 4G) and 1440×900: creator journey, brand journey, admin journey, paywall journey — plus `@axe-core/playwright` on every route and an explicit Bengali-rendering assertion.
2. **NFR verification, not assertion** — PRD §9 commits to p95 < 150 ms reads, < 250 ms writes, < 80 ms WS fan-out, FCP < 1.8 s on 4G. `k6` scripts for search / pitch / chat and Lighthouse CI for FCP. Where the Render free instance cannot hit a number, **record the measured value and the hardware it needs** rather than quietly restating the target.
3. **Security audit:** OWASP API Top 10 walkthrough — BOLA/IDOR cross-tenant suite, BFLA on every admin route, `nh3` XSS, SQLi, JWT refresh reuse, webhook forgery, EXIF GPS removal, rate limits, non-root containers, CSP + security headers, `remotePatterns`, secret scanning.
4. **30-screen parity audit** against `docs/screenshots/` at both viewports.
5. **Legal & ops:** `/legal/privacy`, `/legal/terms`, `/legal/refund` · `SECURITY.md` · `DEPLOY_RUNBOOK.md` including every §3 constraint verbatim and the monetization upgrade path.
6. **Signed verdict** against the §12 PRD acceptance criteria.

---

## 5. Ownership

Phase-level ownership is held in a dedicated companion document: **[WORK_ALLOCATION.md](WORK_ALLOCATION.md)**.

Sarwar Jahin owns the complete critical path, so that when his scope is done BrandKotha is a working, demonstrable product. **Every other member owns whole backend modules end to end** — their own routers, services, repositories and tests — made safe by dependency inversion: A0 ships the `EmailProvider`, `PaymentGateway` and `MediaStorage` protocols with trivial stubs, so Sarwar's code never waits on an implementation and each implementation is real engineering off the critical path.

| Member | Modules owned |
| :--- | :--- |
| **Sarwar Jahin** | A0 foundation + the four protocols · migration `002` · `auth` · `campaigns` · `pitches` + matching · `reviews` · `chat` · billing engine + `MockSandboxGateway` · admin core · B0 design system and shell · B1 onboarding · primary B2/B3/B4 screens · Phase C deployment · security audit and go-live verdict |
| **Mahir Tajuar Akash** | `media` · `discovery` · `shortlists` · `moderation` (blocks, disputes, revision workflow, admin moderation) · `SSLCommerzGateway` + `AamarPayGateway` · brand discover, media kit and admin moderation screens |
| **Kalpona Koly** | `analytics` (event writer + admin funnel and retention aggregation) · seed data, shared test factories and `make create-admin` · landing content, four-state polish, Bengali/English typography, 30-screen parity audit, legal pages |
| **Rawfun Shovon** | `notifications` (Resend/Brevo adapters + HTML templates) · scheduled jobs (`run-scheduled`: membership and boost expiry, reconciliation) · `audit` viewer and CSV export · `BkashTokenizedGateway` · Playwright E2E, accessibility automation, k6 and Lighthouse |

---

## 6. Explicitly deferred to R1.1 (not scope creep, not forgotten)

| Deferred | Why | Returns when |
| :--- | :--- | :--- |
| **Celery + Celery Beat + `failed_jobs`** | Render free has no background workers; nothing in a `charge_enabled=False` trial needs a broker (ADR 009) | Monetization (Stage 4) or a VPS move |
| **Web Push / VAPID / FCM, `notifications` table and UI** | **No screen in the 30-screen prototype is a notification surface.** Needs a service worker, HTTPS and permission UX for zero designed UI | A notification drawer is designed |
| **Deal commission & pay-per-lead capture** | Requires trade licence, TIN/BIN and a settlement account (PRD §11) | Stage 4 |
| **Capacitor Android wrapper** | Correctly out of R1.0 in the PRD | After web traction |
| **Read replicas, PgBouncer** | Not needed below ~1,000 users (TRD §12) | The 1,000-user milestone |

---

## 7. Risk register — deltas from PRD §11

| Risk | Mitigation |
| :--- | :--- |
| Render free spin-down drops a WebSocket mid-chat | Free cron warm-ping every 10 min (fits 750 h for one service) + client reconnect with backoff + optimistic send queue |
| Render Key Value wipes tokens on restart | Postgres `users.status` authoritative for suspension; frontend treats refresh-401 as "log in again"; documented in the runbook |
| 0.1 CPU / 512 MB can't carry Argon2id at TRD §4 params | ADR 008 params in trial, cost factor stored with the hash so raising them later rehashes transparently |
| Neon free 0.5 GB / autosuspend | Warm-ping touches the DB; monitor storage; `analytics_events` retention policy from day one |
| "100 % free" vs. a paid domain at Stage 5 | Free subdomain through the trial; buy the domain at Stage 5 only; ~৳2,500/mo Render-paid or ~৳500/mo VPS path costed in §3.6 |
| Gateway sandbox access may require a trade licence | `MockSandboxGateway` makes A7 fully verifiable with zero gateway accounts; real sandbox onboarding runs in parallel, off the critical path |

---

*Plan v3.0 · Team A · 4 December 2026. Every phase updates [sarwar_logs.md](sarwar_logs.md), [ARCHITECTURE.md](ARCHITECTURE.md) and the PRD/TRD in the same pull request — see §4.*
