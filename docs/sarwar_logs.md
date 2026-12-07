# Contributor Engineering Log — Sarwar Jahin

**Role:** Backend Core, Security Architecture & DevOps CI/CD (Team A)  
**Git Author:** `SARWAR JAHIN <c223143.sarwar.jahin@gmail.com>`  
**Repository:** `brand-kotha`

> This log records dated engineering milestones, commits, architectural updates, and verification work completed by Sarwar Jahin so every contributor's progress is preserved transparently in `docs/`.

---

## 2026-12-07 — Phase A2 Execution: Complete Auth Module

### Summary
A2 was left scaffolded (token rotation, dependency guards, Redis/rate-limit/idempotency/settings-cache plumbing) with no actual `/auth/*` HTTP surface. Completed the phase: a full auth module and its wiring into the one app-wide router, so this is now the first domain module with real, callable endpoints.

### Work Completed
- **`app/modules/auth/service.py`** (new): pure, HTTP-framework-free business logic — `register_user` (role-dispatched: creates a placeholder `Profile` for `CREATOR`, a placeholder `BrandProfile` for `BRAND`, both completed later by the onboarding wizard in B1), `authenticate_user` (verifies and transparently rehashes per ADR 008 on a cost-factor change), single-purpose email-verification and password-reset token helpers, and `verify_email`/`reset_password`.
- **`app/modules/auth/router.py`** (new): `POST /auth/register|login|refresh|logout|verify-email|forgot-password|reset-password` and `GET /auth/me`. The refresh token travels only as an httpOnly, `SameSite=Lax` cookie (never in a JSON body) — rotated via the existing `tokens.py` family logic, with the whole family burned on reuse detection. `forgot-password` returns an identical response whether or not the account exists (no user-enumeration). `reset-password` calls `revoke_all_user_sessions` — a credible compromise/recovery signal forces every device back through `/auth/login`. `register` and `login` are rate-limited (5/min, 10/min by IP) and `register` additionally honours `Idempotency-Key`. Wired into `app/api/v1/router.py` — the first non-health router registered.
- **Wired the `IdempotentReplay` exception handler into `app/main.py`**: it existed in `app/core/idempotency.py` since A2 scaffolding but was never actually registered, so no endpoint using `get_idempotency_context` could have worked until now.
- **Two pre-existing bugs caught and fixed by this module's own tests, not introduced by it:**
  - `app/core/exceptions.py`'s `validation_exception_handler` passed `exc.errors()` straight into `JSONResponse`, which 500s (`TypeError: Object of type ValueError is not JSON serializable`) the instant any `@field_validator` raises a bare `ValueError` — exactly what `RegisterRequest`'s password-complexity and role-not-admin validators do. Fixed with `jsonable_encoder(exc.errors())`.
  - `tests/conftest.py`'s `fake_redis` fixture constructed `fakeredis.aioredis.FakeRedis()` without `decode_responses=True`, unlike the real pool in `app/core/redis.py` — every value round-tripped as `bytes`, so a `str == str` comparison anywhere (the refresh-rotation family check) silently always failed and looked like token reuse. No test had exercised a Redis round-trip through the `client` fixture before this phase, since `get_redis` was never overridden in it at all until now.
- **`tests/conftest.py`**: `client`/`creator_client`/`brand_client`/`second_brand_client`/`admin_client` now also override `get_redis` with the fixed `fake_redis`, and the harness pins `EMAIL_PROVIDER=console` for the test process the same way it already pins `DATABASE_URL`/`ENVIRONMENT` — a local `.env` with `EMAIL_PROVIDER=mailpit` was otherwise leaking into test runs and firing real SMTP traffic at the dev Mailpit inbox on every background-task email send.
- **`tests/test_config.py`**: the three production-guard tests now construct `Settings(_env_file=None, ...)` — they were silently passing only because no local `.env` happened to set a non-default `JWT_SECRET_KEY` at the time they were written; a placeholder secret in today's `.env` (`change_me_to_a_super_secret_cryptographic_key_in_production`) defeated the guard's equality check and broke `test_refuses_default_jwt_secret_in_production` under the now-current environment.
- **`tests/test_auth.py`** (new, 21 tests): register (creator placeholder profile, brand placeholder profile, duplicate-email 409, admin self-assign 422, refresh cookie set, rate limit, idempotency replay, placeholder-handle shape), login (wrong password, success, suspended account), `/auth/me` (401 unauthenticated, 200 authenticated), refresh (rotates, reuse burns the whole family, no-cookie 401), logout (clears cookie, subsequent refresh 401), verify-email (flips `email_verified_at`, rejects garbage tokens), forgot/reset-password (generic response regardless of account existence, reset revokes all sessions and the old password stops working).
- Added `email-validator` (`pydantic[email]`'s `EmailStr` dependency, missing from `pyproject.toml` since A0 — `RegisterRequest`/`LoginRequest` couldn't even be imported without it) via `uv add`.

### Exit gate — verified, not just claimed
`ruff check` / `ruff format --check` / `mypy app` / `bandit -r app` / `pip-audit` all clean. `pytest` is 62 passed (up from A1's 41 — the new `test_auth.py` suite plus the two pre-existing fixes above). Manually smoke-tested `POST /auth/register` against the live `api-dev` server and the real dev Postgres/Redis (not just the test DB) — 201, a working `access_token`, an httpOnly `refresh_token` cookie, and a verification email landed in Mailpit.

---

## 2026-12-04 — Phase A0 Execution: Toolchain, Test Harness, Hardening, Protocol Stubs

### Summary
Began executing [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) v3.0 starting with **Phase A0** (the hard gate for every other phase and teammate).

### Work Completed
- **Toolchain:** migrated `apps/api` from `requirements.txt` to `uv`, pinned `requires-python = ">=3.12,<3.13"`, installed an isolated Python 3.12.15 via `uv python install 3.12`, committed `uv.lock` (98 resolved packages), and rewrote `scripts/setup.sh` to assert the venv interpreter is 3.12 and fail loudly otherwise.
- **Dependency swap:** dropped `passlib`/`python-jose`/`argon2-cffi`/`celery` for `pwdlib[argon2]` + `pyjwt[crypto]` (`app/core/security.py` rewritten, `jti` added to both token types); added `nh3`, `boto3`, `pillow`, `python-magic`, `structlog`, `prometheus-fastapi-instrumentator`, `sentry-sdk`, `aiosmtplib`; dev-only group gets `pytest-cov`, `fakeredis`, `mypy`, `bandit`, `pip-audit`.
- **Test harness** (`tests/conftest.py`): session-scoped `alembic upgrade head` against a dedicated `brandkotha_test` database, per-test rollback via a SAVEPOINT-restarting nested transaction, `app.dependency_overrides[get_db]`, data factories for `User`/`Profile`/`Campaign`/`Application`, `fakeredis` fixture, and per-role authenticated `AsyncClient` fixtures (`creator_client`, `brand_client`, `second_brand_client`, `admin_client`). `tests/test_matching.py` converted off `unittest.TestCase`. `make test` now runs `uv run pytest --cov` instead of the red `unittest discover`.
- **RFC 7807 completed:** added handlers for `RequestValidationError` (422), bare `HTTPException`, and unhandled `Exception` (500, logged with `correlation_id`) — previously only `ProblemDetailException` was mapped.
- **Config hardening** (`app/core/config.py`): a `model_validator` refuses to boot when `ENVIRONMENT=production` with the default `JWT_SECRET_KEY` or `DEBUG=True`; `BACKEND_CORS_ORIGINS` now accepts a plain comma-separated env value instead of crashing on non-JSON input; `Settings.CHARGE_ENABLED`/`DEFAULT_COMMISSION_PCT`/`DEFAULT_LEAD_FEE_BDT` deleted (ADR 004 — `platform_settings` is the only source of truth); Argon2id cost factor (`ARGON2_MEMORY_COST/TIME_COST/PARALLELISM`) is now config, defaulting to the ADR 008 trial minimum.
- **Observability:** `app/core/logging.py` configures `structlog` JSON logging with `X-Request-ID` correlation (bound via `contextvars`) and redaction of `authorization`/`cookie`/`password`/`gateway_secret`; `/health/ready` now does a real async `SELECT 1` + Redis `PING` and returns 503 when either is down; `/metrics` wired via `prometheus-fastapi-instrumentator`; optional `sentry-sdk` init behind `SENTRY_DSN`.
- **Container hardening** (`Dockerfile.api`): rebuilt on `uv sync --frozen`, added `libmagic1` (required by `python-magic`, previously missing), a non-root `brandkotha` user, and a `HEALTHCHECK` against `/api/v1/health/live`.
- **The four A0 protocols landed with stubs**, so Akash/Kalpona/Rawfun can build real adapters without waiting on Sarwar's later phases: `EmailProvider` (`app/modules/email/provider.py` — `ConsoleEmailProvider` + `MailpitEmailProvider`), `MediaStorage` (`app/modules/media/storage.py` — `LocalMediaStorage`), `PaymentGateway` (`app/modules/billing/gateways/` — `MockSandboxGateway`, HMAC-signed and deterministic), and the audit-row writer (`app/core/audit.py`, called inside the same transaction as the mutation it describes).
- **Compose:** added Mailpit (SMTP catcher) and an S3-compatible dev store, wired `.env.example` and `docker-compose.yml` accordingly.

### Correction to the v3.0 plan (recorded here, not a silent divergence)
**MinIO is no longer freely available** as the dev-only S3-compatible store the plan named: `minio/minio` has been removed from Docker Hub, `quay.io/minio/minio` returns `401 Unauthorized` on an anonymous pull, and the `dl.min.io` binary endpoints return `410 Gone` — verified directly during this session, not assumed. Swapped in **LocalStack's S3 service** instead: it pulls anonymously, implements real SigV4 signing (so presigned-URL tests stay honest), and is a drop-in target for the boto3-based `MediaStorage` adapter, which only needs an S3-compatible `endpoint_url`. `docker/docker-compose.yml`, `docker/localstack/init-s3.sh`, `.env.example`, [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) §2/§4, and [WORK_ALLOCATION.md](WORK_ALLOCATION.md) updated to match.

### Still open in A0
CI workflow (`.github/workflows/ci.yml`), `generate-client.sh` cwd fix, remaining lint/type debt pass, and the Next.js 14→15 doc correction (PRD/TRD) — all now also landed, see below.

### Known gap carried into A1 (caught by this session's own tests, not newly introduced)
`tests/test_protocols.py::test_write_audit_log_persists_a_row` is `xfail` (strict): `AuditLog` inherits `updated_at` from `TimestampMixin`, but `001_initial_schema.py` never gave `audit_logs` that column — the exact `001` model/migration drift the plan already scoped A1 to repair ("Drop `updated_at` from `AuditLog` so 'append-only immutable' is true"). Net effect: `write_audit_log` cannot actually insert a row until A1 lands. Left as a scoped `xfail` rather than patched here, since A1 is one migration owned by one author per the plan; the test will start failing loudly (by design, `strict=True`) the moment A1's fix is correct, acting as its own regression check.

### A0 exit gate — verified, not just claimed
`ruff check` / `ruff format --check` / `mypy app` / `bandit -r app` / `pip-audit` all clean; `pytest --cov=app` is 26 passed, 1 xfailed (93% statement coverage on everything A0 touches — the 0%-covered lines are the teammate-owned adapter branches: real S3/SMTP/gateway code paths that don't exist yet). One item is deliberately still red: `alembic check` reports the full `001` enum/index/missing-column drift this log and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) A1 already named — confirmed empirically against a live Postgres 16, not newly introduced by anything in A0, and expected to go green only once A1's migration lands. CI (`.github/workflows/ci.yml`) runs it as a real, blocking step regardless — a known gap stays visible rather than being masked with `continue-on-error`.

### Environment note (not a code defect)
This dev machine's Docker Desktop VM does not have `/run/media/sarwar/others/brand-kotha` in its file-sharing allowlist, so every bind mount from this repo silently resolves to an empty directory inside the container instead of erroring — confirmed on both `postgres`'s `init-extensions.sql` mount (pre-existing) and the new `localstack` init-hook script. `localhost`-published ports (used by the test harness and `api-dev`/`web-dev`) are unaffected. Live-reload volumes under `make dev` / `make docker-up` need this fixed in Docker Desktop's Settings → Resources → File sharing before they'll work on this machine.

---

## 2026-12-04 — Phase A1 Execution: Migration `002_prototype_alignment`, Seed Data

### Summary
Executed [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) v3.0's **Phase A1** — the schema migration every other teammate's module work is blocked on.

### Work Completed
- **`uuid6.uuid7()` PKs** (`app/models/base.py`): `UUIDv7PKMixin` now defaults to a real time-ordered UUID instead of `uuid.uuid4`, and dropped its redundant `index=True` (a primary key already carries its own unique index).
- **`brand_profiles`** (ADR 007): `brand_name`, `industry`, `website_url`, `budget_min/max_bdt`, `bio`, `past_campaigns`, `logo_url`, `is_verified`, membership/featured/aggregate columns, GIN trigram on `brand_name`.
- **New tables:** `disputes`, `user_blocks` (unique pair + no-self-block check), `shortlists` (unique pair), `analytics_events` (fire-and-forget, off the hot request path) — unblocks Akash, Kalpona and Rawfun's module work.
- **New columns:** `profiles` gained `city`, `engagement_rate`, `avatar_url`, and (finally) `created_at`/`updated_at` — PRD §3's "profile completion within 24h" KPI was unmeasurable without them. `campaigns` gained `deadline`, `content_format`, `objective`, `dos`, `donts`, `reference_links` (not `references` — a reserved SQL word), `screening_question`. `applications` gained `screening_answer`, `proof_url`, `deliverable_status` (4-value enum incl. `REVISION_REQUESTED`), `revision_notes`. `platform_settings` gained the remaining PRD §7.3 price fields.
- **`001` drift fully repaired, not just the three items the plan named:** every enum column (`users.role/status`, `profiles.platform/membership_tier`, `campaigns.platform/campaign_type/status`, `applications.status`, `payments.kind/status`) now has a real `CHECK` constraint — **discovered empirically that Alembic never autogenerates CHECK constraints**, for new tables or existing ones, even with `Enum(create_constraint=True)` on the model; every constraint in `002` is an explicit `op.create_check_constraint(...)`, verified against `pg_constraint` directly (23 check constraints, zero duplicates). `idx_campaigns_search` gained the missing `featured_until DESC NULLS LAST` term. `idx_apps_creator` (model-only bug — the DB already had `DESC`) and `idx_payments_user_status` (a real DDL fix) both now sort `created_at DESC`. `audit_logs.updated_at` is gone — `AuditLog` no longer inherits `TimestampMixin`, so "append-only immutable" (M17 in [IMPLEMENTATION_PLAN_REVIEW.md](IMPLEMENTATION_PLAN_REVIEW.md)) is actually true. Half a dozen FK columns with bare `index=True` that duplicated an existing named composite index (`idx_campaigns_brand_id`, `idx_apps_campaign_status`/`idx_apps_creator`, `idx_payments_user_status`, `idx_messages_conversation`) were consolidated to the one named index each; genuinely new single-column indexes (`messages.sender_id/created_at`, `reviews.*_id`, `audit_logs.actor_id`) were kept.
- **`pg_trgm` created inside the migration** (`CREATE EXTENSION IF NOT EXISTS pg_trgm`), not left to `docker/postgres/init-extensions.sql`, which never runs in CI service containers or on Neon. GIN trigram indexes added on `profiles(display_name, handle)`, `brand_profiles(brand_name)`, `campaigns(title)`.
- **Match-score SQL expression** (`app/modules/matching/sql_expression.py`) with 11 parity fixtures (`tests/test_match_score_sql_parity.py`) proving it equals `engine.py` for every boundary case, executed against real Postgres. **Caught a real correctness bug in the plan's own illustrative SQL** before it shipped: `(:budget * 1.2)::int` *rounds* in Postgres (`123.6 → 124`) while `engine.py`'s `int(campaign_budget_bdt * 1.20)` *truncates* (`→ 123`) — using the rounding cast would have silently mis-ranked campaigns at specific budget values. Fixed with `FLOOR(budget * 1.2)::int`.
- **Expand/contract policy written down** — in the migration's own docstring and, more durably, as a new subsection of [ARCHITECTURE.md](ARCHITECTURE.md) §3: add-don't-rename, `server_default` for same-step `NOT NULL` additions, the Alembic CHECK-constraint limitation above, extension-in-migration not init-script, one migration per author.
- **`app/db/seed.py` (`make seed`):** idempotent — verified across three consecutive runs (identical row counts each time) both manually via `psql` and with an automated regression test (`tests/test_seed.py`). Singleton `platform_settings` (`charge_enabled=False`), 8 Dhaka/Chattogram brands across Beauty/Skincare/Fashion/Food, 12 creators across Beauty/Skincare/Fashion/Food/Tech, 8 campaigns, pitches with real match scores, accepted-pitch conversations, two reviewed collaborations, two sample payments.
- **`app/db/create_admin.py` (`make create-admin`):** one-shot, idempotent, writes an `audit_logs` entry — `/auth/register` correctly refuses `ADMIN`, so without this no admin could ever exist.
- The A0-era `xfail` on `write_audit_log` (blocked on this exact `AuditLog.updated_at` drift) now correctly flips to **XPASS** and was removed — a working regression check doing its job.

### Exit gate — verified, not just claimed
`alembic upgrade head` → `alembic downgrade -1` → `alembic upgrade head` → `alembic check` reports **zero diff**, confirmed against live Postgres 16. `ruff`/`mypy`/`bandit`/`pip-audit` all clean. `pytest` is 41 passed (up from A0's 26 — the match-score parity suite, seed idempotency tests, and the now-passing audit-log test). `make seed` run four times in a row with identical row counts each time.

### Also fixed in passing
`Makefile`'s `dev` target still referenced the pre-LocalStack `minio`/`minio-init` service names from the A0 MinIO→LocalStack swap — a leftover bug from that session, now pointing at `localstack`.

---

## 2026-12-04 — Senior Engineering Review of the 12-Phase Implementation Plan

### Summary
Completed a full senior-level review of [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) against [BrandKotha_PRD_and_TRD_v2.md](BrandKotha_PRD_and_TRD_v2.md), [ARCHITECTURE.md](ARCHITECTURE.md), the 30-screen UI/UX v2.0 prototype, and the live repository state at `9ce803c`. Verdict: **not approvable as-is** — findings and a re-sequenced plan recorded in [IMPLEMENTATION_PLAN_REVIEW.md](IMPLEMENTATION_PLAN_REVIEW.md). **6 blockers, 12 high-severity, 18 medium-severity findings.**

### Work Completed
- **Baseline re-verification:** independently confirmed every claim in the plan's §1 audit table (`uuid4` vs UUIDv7 at `models/base.py:26`, stubbed `/health/ready`, zero domain modules at 842 LOC of Python, blue/indigo Tailwind tokens, 30 screens + 60 screenshots, prototype tokens `#059669`/`#ecfdf5`/`#fafaf9`/`#0f172a`). The audit is accurate and not padded.
- **Blockers identified (Phase 0 cannot start):**
  - No pinned Python toolchain — only Python 3.14 exists on the dev machine and `scripts/setup.sh` builds its venv from it, against `passlib` (dead on 3.13+), `asyncpg`, `psycopg2-binary` and `greenlet`; `requirements.txt` is all `>=` floors with no lockfile, contradicting TRD §3.
  - No task anywhere builds the pytest integration harness that Phases 2–8 all gate on (`conftest.py`, test-DB lifecycle, `get_db` override, Redis double, factories).
  - `make test` runs `python -m unittest discover`, not pytest — verified currently **red**, and silently skipping every async test; the repo has two incompatible test styles.
  - GitHub Actions CI is scheduled for Phase 12, leaving eleven phases ungated.
  - Phase 0's own `ruff` / `mypy --strict` gate fails on existing unused imports and the absent `[tool.mypy]` config.
  - No application host is named anywhere, and "100% free" conflicts with binding the paid `brandkotha.com` domain (PRD Stage 5).
- **High-severity design findings:** `sort_by=match_score` is unimplementable as written (Python-computed score + SQL pagination; TRD §10's "mirrored in SQL" was dropped) · one `profiles` table cannot serve Brands (`niche`/`platform`/`followers_count` are NOT NULL, and PRD §7.2's brand fields have no columns) · canonical per-pair chat threads contradict the campaign-context chat UI · `charge_enabled` has two sources of truth with no caching strategy · the review gate (`ACCEPTED`) makes PRD §2.2's verified-reputation claim unenforceable · `avg_rating` recompute has no mechanism and admin hide-review forgets it entirely · migration 002 must create `pg_trgm` itself (CI has no init script) · models and `001_initial_schema.py` have already drifted (every enum column is an unconstrained `String(50)`) · `Dockerfile.api` lacks `libmagic1` and runs as root · the frontend is serialized behind nine backend phases with 19 screens on one person · `make codegen` runs once at Phase 8 and `generate-client.sh` is broken (`|| true` masking a bad cwd) · nothing stands up the staging environment that release Stage 3 depends on.
- **Re-sequenced plan proposed:** a decision gate, then parallel backend (A0–A8) and frontend (B0–B4) tracks with contract-first handover, a dedicated staging phase, and a final verification phase — with rebalanced Team A ownership and per-phase docs-sync gates.
- **Documentation drift flagged for correction:** PRD/TRD still specify Next.js 14 (repo is Next 15 + React 19), TRD §11 specifies `bleach` (plan picks `nh3`), TRD §4 specifies an opaque random refresh token (plan implements a JWT with `jti`), and `README.md:243` carries a broken `file:///home/sarwar/projects/...` link.
- **Open decisions escalated:** deployment target & budget, review gating, chat threading model, and brand-profile schema — all four block the `002` migration or the infrastructure work.

### Decisions Taken (now ADR 005–009 in [ARCHITECTURE.md](ARCHITECTURE.md))
- **ADR 005 — Review gating:** reviews require an `APPROVED` deliverable, with an `ACCEPTED` + 7-day fallback. Amends PRD §8.3, which as written let a brand post 1★ before any work existed and let a creator farm 5★ in under a minute.
- **ADR 006 — Chat threading:** canonical one-thread-per-user-pair retained, campaign context delivered via a deal switcher in the chat header. No schema change; history stays continuous across repeat collaborations.
- **ADR 007 — Brand profiles:** separate `brand_profiles` table. `profiles` keeps its creator-shaped NOT NULL guarantees instead of taking placeholder platform/follower values for brands.
- **ADR 008 — Argon2id parameters are environment-scoped:** 19 MiB / t=2 / p=1 (OWASP minimum) on trial hardware, TRD §4's 64 MiB / t=3 / p=4 only where the instance can carry it. On a 512 MB / 0.1 CPU host the TRD values make the login endpoint a self-inflicted DoS vector; the cost factor is stored with the hash so raising it later rehashes transparently.
- **ADR 009 — Deployment topology:** Render (API) + Cloudflare Workers/Pages (web) + Neon (Postgres) + Render Key Value (Redis) + R2 (media) + Resend/Brevo (email), behind Cloudflare DNS/TLS/WAF. **Celery, Celery Beat, `failed_jobs` and Web Push deferred to R1.1.**

### Hosting Research (verified December 2026)
- Oracle Cloud Always Free unavailable at signup (checked by Sarwar); Neon selected for PostgreSQL.
- **Vercel excluded:** the Hobby plan has been restricted to non-commercial personal use since its September 2026 fair-use update (ToS §4), and BrandKotha monetizes. Cloudflare's free plan carries no commercial-use restriction (its only relevant caveat — no card data collected on a free-plan property — does not apply, since the BD gateways host their own checkout).
- **Render free tier:** 512 MB / 0.1 CPU, spin-down after 15 min (~60 s wake), 750 instance-hours per *workspace* — enough for exactly one always-warm service, mitigated by a free 10-minute warm-ping. **No background workers on free at all** (paid compute only), which is what forced the Celery deferral rather than any WebSocket limitation. Free Key Value is 25 MB and **not persisted to disk**, so `users.status` in PostgreSQL is authoritative for suspension and the Redis key is only a fast path.
- **Managed free Redis rejected as a broker:** Upstash's Pub/Sub is HTTP-based and unsuited to persistent `SUBSCRIBE`, and Celery's broker polling would exhaust its 500K-commands/month free quota within days.

### ADR 008 Ratified & Work Allocation Issued
- **ADR 008 ratified by Sarwar Jahin:** Argon2id cost parameters are environment-scoped — OWASP minimum (19 MiB / t=2 / p=1) on the trial host, TRD §4's 64 MiB / t=3 / p=4 only on hardware that can carry it. TRD §4 is amended accordingly; the cost factor is stored alongside each hash so raising it later rehashes transparently with no migration and no password resets.
- **Created [WORK_ALLOCATION.md](WORK_ALLOCATION.md)** as a standalone companion to the plan. Sarwar Jahin owns the entire critical path — A0 foundation, A1 migration `002`, A2 auth, the A4 marketplace loop, the A5 review path, A6 chat, the A7 billing engine, the A8 admin core, B0 design system and shell, B1 onboarding, the primary B2/B3/B4 portal screens, Phase C deployment, and the Phase D security audit and go-live verdict — so that completing it yields a fully demonstrable product on its own.
- **Every other member owns whole backend modules end to end**, not additions to shipped endpoints. Made safe by dependency inversion: A0 now also ships the `EmailProvider`, `PaymentGateway` and `MediaStorage` protocols with trivial stubs, so the critical path never waits on an implementation while each implementation remains real engineering.
  - **Akash:** `media` (S3/MinIO/R2 adapter, presign, magic-byte verification, EXIF stripping), `discovery` (filters, `pg_trgm` search, sorting, featured pinning, media-kit payload), `shortlists`, `moderation` (blocks with REST + WS enforcement, disputes, the two-revision workflow, admin moderation surfaces), plus the `SSLCommerzGateway` and `AamarPayGateway` adapters and three frontend screens.
  - **Kalpona:** `analytics` (off-request-path event writer plus the admin funnel and D7/D30 retention aggregation), full ownership of `seed.py` and the shared test factories and `make create-admin`, then landing content, four-state polish, Bengali/English typography, the 30-screen parity audit and legal pages.
  - **Rawfun:** `notifications` (Resend and Brevo adapters with retry policy and responsive bilingual HTML templates), the scheduled-jobs module (`run-scheduled`: membership and boost expiry, payment reconciliation, `Asia/Dhaka` clock-edge correctness), the `audit` viewer with filtering and CSV export, the `BkashTokenizedGateway` adapter, and the Playwright/axe/k6/Lighthouse verification suites.
- The three real BD gateway adapters sit deliberately off the critical path: `MockSandboxGateway` proves the billing engine correct, so the adapters can land whenever sandbox credentials arrive — which may require a trade licence and is outside the team's control.
- Migration `002` creates `user_blocks`, `shortlists`, `disputes` and `analytics_events`, so all three teammates have schema to build against the moment A1 lands rather than waiting on later phases.
- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) §5 and [README.md](../README.md) now point at the allocation document.

### Plan v3.0 Issued
- Rewrote [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) as **v3.0**: eight locked decisions, a verified free stack, the deployment topology with its six accepted constraints, parallel backend (**A0–A8**) and frontend (**B0–B4**) tracks, a dedicated staging phase (**C**) and a verification/go-live phase (**D**), rebalanced Team A ownership, an explicit R1.1 deferral table, and risk-register deltas.
- Key corrections carried into v3.0: `uv` + Python 3.12 pin + committed lockfile · the pytest harness that six phases silently depended on · `make test` switched off `unittest` · CI moved from Phase 12 to A0 · the match-score ranking resolved as a SQL expression with parity fixtures · `pg_trgm` created inside migration `002` · the `001` enum/index drift repaired · the single-statement review-aggregate recompute shared with admin hide-review · `libmagic1` + non-root + HEALTHCHECK in the API image · `images.remotePatterns` narrowed from `"**"` · `make codegen` in every backend phase gate · a real restore drill as a Phase C exit condition.
- Documentation synchronised: [ARCHITECTURE.md](ARCHITECTURE.md) (ADR 005–009 + roadmap banner), [README.md](../README.md) (review-doc pointer, two broken `file:///home/sarwar/projects/...` links fixed), and this log.

---

## 2026-12-04 — Production Implementation Plan (12-Phase Free-Stack Roadmap)

### Summary
Completed a full-codebase audit across `apps/api`, `apps/web`, `packages/api-client`, `docker/`, and `docs/`, and authored the step-by-step [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) covering all 30 screens, backend modules, security controls, CI/CD gates, and 100% free/OSS infrastructure choices required to take BrandKotha to production.

### Work Completed
- **Codebase & Gap Audit:**
  - Verified existing `001_initial_schema.py`, `matching/engine.py`, `core/` scaffolding, and Next.js 15 mockup routes against [BrandKotha_PRD_and_TRD_v2.md](BrandKotha_PRD_and_TRD_v2.md) and the 30-screen UI/UX v2.0 prototype.
  - Identified exact gaps: `uuid4` vs. true UUIDv7 PKs, unimplemented `002_prototype_alignment` migration, stubbed `/api/v1/health/ready`, unimplemented domain modules (`auth`, `profiles`, `media`, `campaigns`, `pitches`, `collaborations`, `chat` WS, `reviews`, `moderation`, `notifications`, `billing`, `admin`, `workers`), `openapi-typescript` codegen wiring, and the Next.js UI/UX v2.0 emerald/teal port.
- **100% Free & Popular Stack Standardization:**
  - Standardized on free, industry-standard OSS packages (`pyjwt[crypto]`, `pwdlib[argon2]`, `uuid6`, `nh3`, `boto3`, `pillow`, `python-magic`, `structlog`, `prometheus-fastapi-instrumentator`, `zod`, `react-hook-form`, `sonner`, `chart.js`, `@playwright/test`) and free infra/tiers (**MinIO**, **Mailpit**, **Cloudflare Free DNS/WAF**, **Cloudflare R2 Free Tier**, **Brevo/Resend Free Tier**, **VAPID Web Push**, and BD gateway sandboxes behind `charge_enabled = False`).
- **12-Phase Execution Roadmap:**
  - Documented Phases 0–12 in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) with explicit exit gates (`ruff`, `mypy --strict`, `bandit`, `pip-audit`, `pytest >= 85%`, Playwright `375x812` & `1440x900` visual parity) and Team A ownership mapping.
- **Documentation Sync:**
  - Linked [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) across `README.md`, `docs/ARCHITECTURE.md`, and `docs/sarwar_logs.md`.

---

## 2026-12-04 — UI/UX v2.0 Prototype Audit, Fixes, Screenshots & Documentation Sync

### Summary
Audited the 30-screen interactive UI/UX v2.0 prototype against [BrandKotha_PRD_and_TRD_v2.md](BrandKotha_PRD_and_TRD_v2.md), [ARCHITECTURE.md](ARCHITECTURE.md), and the FastAPI SQLAlchemy models; captured 60 full-page screenshots across Desktop and Mobile viewports; fixed identified prototype bugs and PRD gaps; and synchronized repository documentation.

### Work Completed
- **PRD/TRD & Codebase Alignment Audit:**
  - Verified deterministic `50/25/25` match score alignment between the prototype's `calculateMatchScore()` and `apps/api/app/modules/matching/engine.py`.
  - Verified monetization settings (`charge_enabled = false`, `৳299` Creator, `৳999` Brand, `৳2,499` Brand Premium, `10%` commission, `৳199` lead fee) against `apps/api/app/models/settings.py`.
  - Documented schema differences between `001_initial_schema.py` and the prototype (rich brief fields, deliverable tracking fields, profile `city`/`engagement_rate`, `disputes`, and `failed_jobs`) for the next Alembic migration.
- **Screenshot Capture (60 PNGs via Chrome DevTools):**
  - Captured all **30 screens** at **Desktop (`1440×900`)** in `docs/screenshots/desktop/`.
  - Captured all **30 screens** at **Mobile (`375×812`)** in `docs/screenshots/mobile/`.
- **Prototype Fixes (`docs/brandkotha_bangladesh_s_1_brand_creator_collaboration_marketplace_ui_ux_prototype.html`):**
  - Fixed Chart.js rendering on `05-brand-dashboard` and `24-admin-overview` by setting `animation: false` in `initCharts()`.
  - Corrected header sitemap label (`All 29 Screens` → `All 30 Screens`) and added `admin-audit` (`30. Audit Logs & Dead-Letter Jobs`) to `ALL_SCREENS_MAP`.
  - Enforced PRD §8.4 paywall gating in `renderPortalShell()` when `charge_enabled = true` and `membership_tier === 'FREE_TRIAL'`, plus entitlement activation on checkout.
  - Added `Sponsored Banner (7d)` (`৳1,499`) to Brand Billing and added `Profile Boost 7d`, `Sponsored Banner 7d`, and `Verified Badge` pricing inputs to `admin-settings`.
  - Rendered Match Score badges on creator cards in `brand-discover`.
  - Added optional attachment URL (`attachment_url`), Block/Report toggle (enforcing PRD §7.7 blocked-pair messaging restriction), and auto-scroll to latest message in 1:1 chat (`renderSharedChatView`).
  - Added `Noto Sans Bengali` Google Font (PRD §9) and inline SVG favicon (eliminating `/favicon.ico` 404 console error).
- **Documentation Updates:**
  - Updated `docs/BrandKotha_PRD_and_TRD_v2.md`, `docs/ARCHITECTURE.md`, and `README.md` with prototype v2.0 references, screenshot inventory, and planned `002_prototype_alignment` schema extensions.
  - Created `docs/sarwar_logs.md`.

---

## 2026-11-03 — Monorepo Bootstrap, PostgreSQL 16 Schema, Docker & Developer DX

### Commits & Deliverables (`git log` baseline)
1. **`7f59659` — `feat(arch): initialize BrandKotha polyglot monorepo architecture (FastAPI + Next.js + pnpm + Turbo)`**
   - Bootstrapped polyglot monorepo (`apps/api`, `apps/web`, `packages/api-client`, `docker/`, `scripts/`, `Makefile`, `turbo.json`, `pnpm-workspace.yaml`, `.env.example`).
   - Implemented FastAPI core (`app/core/config.py`, `database.py`, `exceptions.py`, `security.py` with Argon2id/JWT setup), health endpoints (`/api/v1/health`), and all 8 SQLAlchemy 2.0 relational models (`user.py`, `profile.py`, `campaign.py`, `application.py`, `conversation.py`, `review.py`, `payment.py`, `settings.py`).
   - Implemented and unit-tested the deterministic 50/25/25 matching engine (`apps/api/app/modules/matching/engine.py`, `apps/api/tests/test_matching.py`) and health tests (`apps/api/tests/test_health.py`).
   - Scaffolded Next.js App Router frontend (`apps/web/src/app/` routes for `/`, `/campaigns`, `/creators`, `/login`, `/register`, `/admin`) and `@brandkotha/api-client` workspace package.
   - Committed `docs/BrandKotha_PRD_and_TRD_v2.md`, `docs/BrandKotha_PRD_and_TRD_v2.pdf`, and `docs/ARCHITECTURE.md`.
2. **`f1670fd` — `feat(db): add initial PostgreSQL 16 schema migration (001_initial_schema)`**
   - Created and formatted Alembic initial migration `apps/api/alembic/versions/001_initial_schema.py` (202 lines) covering the core tables, UUIDv7 PKs, constraints, and indexes.
3. **`e4771ea` — `chore: add pnpm lockfile and verify Next.js build and typecheck`**
   - Generated deterministic `pnpm-lock.yaml` and verified Next.js TypeScript check & production build.
4. **`bed66c3` — `chore: update gitignore and normalize file endings`**
   - Normalized line endings across 61 repository files and updated `.gitignore`.
5. **`34febbf` — `fix(deps): add greenlet to requirements and format initial migration`**
   - Added `greenlet` to `apps/api/requirements.txt` for SQLAlchemy 2.0 asyncpg support.
6. **`c10b337` — `docs: add no-docker running instructions and current implementation status`**
   - Expanded `README.md` and `docs/ARCHITECTURE.md` with Option A (Full Docker), Option B (Local Hybrid), and Option C (100% Native without Docker) setup guides plus baseline status.
7. **`923b9cc` — `chore: add dockerignore files and enhance Makefile targets for no-redis and no-docker runs`**
   - Added `.dockerignore`, `apps/api/.dockerignore`, and enhanced `Makefile` targets for flexible local development.
