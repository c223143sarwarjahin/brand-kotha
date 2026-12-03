# Engineering Review — Master Production Implementation Plan v2.0

**Reviewed artefact:** [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) (12-phase roadmap, 300 lines)
**Reviewer:** Senior engineering review for **Sarwar Jahin** (Backend Core, Security & DevOps owner, Team A)
**Review date:** 4 December 2026
**Baselines checked against:** [BrandKotha_PRD_and_TRD_v2.md](BrandKotha_PRD_and_TRD_v2.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [UI/UX v2.0 prototype](brandkotha_bangladesh_s_1_brand_creator_collaboration_marketplace_ui_ux_prototype.html) + 60 screenshots · live repository state at `9ce803c`

---

## 0. Verdict

**Not approvable as-is. Do not start Phase 0 against this document.**

The plan is a genuinely good *skeleton* — the audit in §1 is honest and I verified almost every claim in it, the phase boundaries are coherent, and several library calls are exactly right. But it fails as an execution contract on three counts:

1. **Its own exit gates cannot pass.** Phase 0 gates on `make lint`, `make test`, `mypy app --strict` and a working `/health/ready`. On the machine as it stands, `make test` errors out, `make test` is not even running pytest, `ruff check` fails on existing unused imports, there is no `mypy` config, and there is no Python 3.12 interpreter installed. Phase 0 is red before a line is written.
2. **Six phases gate on an integration test suite that nothing in the plan builds.** Phases 2–8 all say "Pytest integration suite passes". No task anywhere creates `conftest.py`, the test-database lifecycle, per-test transaction rollback, the `get_db` dependency override, or a Redis test double. The single most load-bearing asset in the plan is unassigned.
3. **"Production" has no destination.** The free-stack section names Cloudflare, email and CI — but no application host. FastAPI with persistent WebSockets + Celery + Celery Beat + durable Postgres + Redis does not fit the current free tiers of Render, Railway or Fly. Phase 12 promises a "Production Go-Live Verdict" for an environment that does not exist in the plan.

Below: what is right (§1), blockers (§2), high-severity design rework (§3), medium findings (§4), spec defects that need a **product** decision not an engineering one (§5), and the re-sequenced plan I recommend (§6).

Counts: **6 blockers · 12 high · 18 medium.**

---

## 1. What the plan gets right (keep all of this)

I re-verified the §1 baseline audit line by line against the repo. It is accurate and not padded — credit where due:

| Claim in plan | Verified |
| :--- | :--- |
| `UUIDv7PKMixin` uses `uuid.uuid4`, not UUIDv7 | ✅ `apps/api/app/models/base.py:26` |
| `/health/ready` is a stub | ✅ `apps/api/app/api/v1/health.py:19` returns a literal, probes nothing |
| Zero domain modules implemented | ✅ only `modules/matching/engine.py` exists; 842 LOC of Python total |
| Tailwind config is "older blue/indigo" | ✅ `#2563EB` + `#0F172A`, no Plus Jakarta Sans |
| Prototype tokens `#059669 / #ecfdf5 / #fafaf9 / #0f172a` | ✅ exact match in prototype CSS |
| 30 screens, 30 desktop + 30 mobile captures | ✅ and the plan's 4 / 11 / 8 / 7 screen split per portal is correct |
| `packages/api-client` is a manual skeleton | ✅ hand-written `types.ts`, no generation |

Decisions worth defending in review:

- **Dropping `python-jose` for `pyjwt`.** Correct and security-relevant, not cosmetic — `python-jose` is effectively unmaintained and carries known advisories. `security.py:3` imports it today.
- **`nh3` over `bleach`.** Correct; `bleach` is archived. TRD §11 still says `bleach` — the doc needs updating to follow the plan, not the reverse.
- **`uuid6` for real time-ordered UUIDv7.** Matches the TRD's stated reason (B-tree locality) which `uuid4` actively defeats.
- **`MockSandboxGateway` behind a strategy interface.** The single best idea in the document. It makes Phase 7 fully testable with zero gateway accounts, zero fees and no dependency on SSLCommerz onboarding timelines.
- **WebSocket auth by 30-second single-use Redis ticket**, not a JWT in the query string. Right call — query strings land in access logs.
- **Snapshotting `match_score` + `match_breakdown` onto the application row** at pitch time, so the score shown to the brand cannot drift when the creator later edits their rate.
- **Concurrency-shaped exit gates** (`asyncio.gather` double-accept, 10× duplicate webhook) — these are the right *kind* of gate, far better than coverage percentages.
- **Staying on Tailwind v3** instead of chasing v4 mid-project.
- **Not building the Capacitor Android wrapper.** Correctly left out of R1.0.

---

## 2. Blockers — fix before Phase 0 begins

### B1 · The Python toolchain is undefined, and the only interpreter on this machine is 3.14

`scripts/setup.sh:17` runs `python3 -m venv apps/api/.venv`. On this machine `python3` is **Python 3.14.4**, and no 3.12 interpreter is installed. `pyproject.toml` says `requires-python = ">=3.12"` with no upper bound, so nothing stops it.

That venv will then try to install `passlib[argon2]` (unmaintained since 2020, broken by the stdlib `crypt` removal in 3.13+), `asyncpg>=0.30`, `psycopg2-binary>=2.9.9` and `greenlet` — several of which have no cp314 wheels and will fall back to source builds or fail outright. Every version number in `requirements.txt` is a `>=` floor with **no lockfile**, so two team members running `make setup` a week apart get different stacks. TRD §3 explicitly promises "deterministic dependency lockfiles"; the repo has none.

**Fix (Phase 0, first task):** adopt **`uv`** (free, Astral, now the de-facto standard). `uv python install 3.12` pins the interpreter without touching the system Python, `uv sync` produces a committed `uv.lock`, and it replaces `requirements.txt` + venv juggling in both `setup.sh` and `Dockerfile.api`. Add `requires-python = ">=3.12,<3.13"` and a hard interpreter assertion in `setup.sh`. This closes B1 and the TRD §3 lockfile gap in one move.

### B2 · No task builds the test harness that six phases depend on

Phases 2, 3, 4, 5, 6, 7 and 8 all gate on an integration suite. Nothing creates it. The missing pieces:

- `tests/conftest.py` — session-scoped test database (create/drop or template clone), `alembic upgrade head` against it
- per-test transaction rollback so tests are isolated and fast
- `app.dependency_overrides[get_db]` wiring, because `get_db` in `core/database.py:33` binds the module-level engine
- an `httpx.AsyncClient` + `ASGITransport` fixture carrying auth headers per role (creator / brand / admin / second-brand-for-BOLA-tests)
- a Redis strategy for tests (`fakeredis` or a real service container) — needed for refresh rotation, rate limits, revocation, idempotency and WS tickets, i.e. most of Phase 2
- data factories for user+profile / campaign / application, or every test re-writes 20 lines of setup

**Fix:** this is a first-class Phase 0 deliverable with its own exit gate ("one authenticated integration test and one cross-tenant 403 test pass against a real Postgres"). Nothing else in the plan is credible until it exists.

### B3 · `make test` does not run pytest, and is red right now

`Makefile:84` runs `python -m unittest discover`. Consequences, confirmed by running it:

```
ModuleNotFoundError: No module named 'pytest'   (tests/test_health.py)
Ran 5 tests in 0.000s
FAILED (errors=1)
```

Only `test_matching.py` runs, because it is `unittest.TestCase`; `test_health.py` is `pytest.mark.asyncio` and `unittest` cannot collect it. So the project has **two incompatible test styles**, a runner that executes neither properly, and a Phase 0 exit gate ("`make test` passes") that is currently false and would stay false. `pyproject.toml` already configures `pytest` with `asyncio_mode = "auto"` — the Makefile just ignores it.

**Fix:** `make test` → `pytest --cov`; convert `test_matching.py` to plain pytest functions; delete the `unittest` path.

### B4 · CI lands in Phase 12, so eleven phases ship ungated

GitHub Actions is the *last* item of the *last* phase. That means every quality claim in Phases 0–11 is enforced by somebody remembering to run `make lint` locally.

**Fix:** CI moves to Phase 0, minimal but real: `ruff check` + `ruff format --check` + `mypy` + `pytest` against Postgres 16 and Redis 7 service containers, on every PR. Then each later phase *adds* its gate to the same workflow. Also add from day one:
- **`alembic check`** (autogenerate must produce an empty diff) — see H8, the drift already exists
- **`gitleaks`** (free) — `.env` is one `git add -A` away from the history
- `pip-audit` / `uv`-native audit, and `bandit`

### B5 · Phase 0's own lint/type gate fails on existing code

`mypy app --strict` is gated in Phase 0, but there is no `[tool.mypy]` section anywhere, no `plugins = ["pydantic.mypy"]`, and SQLAlchemy 2.0 `Mapped[...]` models under `--strict` need deliberate configuration. Meanwhile `ruff check` will flag existing dead imports — `config.py:1-2` imports `Union`, `AnyHttpUrl` and `field_validator` and uses none of them; `review.py` and `settings.py` import `Index` / mixins they don't use. Several functions (`main.py` `root()`, the middleware, both health handlers) are unannotated.

**Fix:** add an explicit Phase 0 task: "clear existing lint/type debt, add `[tool.mypy]` config with per-module overrides, land a green baseline." A gate you have to exempt on day one is not a gate.

### B6 · There is no deployment target, and "100% free" cannot survive contact with go-live

The plan's free-infrastructure list covers edge (Cloudflare), object storage (R2), email (Brevo/Resend), CI (Actions) and gateway sandboxes. It never names **where the application runs**. This matters because the workload is the awkward kind for free tiers: long-lived WebSockets (no cold starts, no request timeouts), a Celery worker *and* a Beat scheduler as separate always-on processes, durable Postgres, and a Redis that is simultaneously Pub/Sub broker, rate-limit store, token store and Celery broker. Render's free tier spins down and its free Postgres expires; Railway and Fly no longer have usable free allowances.

Also: **`brandkotha.com` is a paid purchase** (~৳1,200/yr), and PRD Stage 5 names it as the launch domain. The "zero cost" constraint and "bind production domain" are in direct conflict in the same document.

**Fix:** pick a target now (§7 Q1), and say out loud which costs are unavoidable. My recommendation: **Oracle Cloud Always Free ARM VM** (4 OCPU / 24 GB, genuinely free, indefinitely, runs the entire compose stack including WS and Celery) for the trial, with a ~৳700/mo Hetzner VPS as the fallback if the Oracle capacity queue blocks you. Free subdomain for Stage 3; buy the domain only at Stage 5. Either way this is a **Phase 0** decision, not a Phase 12 one, because it determines the Docker/Nginx/TLS work and the ARM-vs-x86 base image question.

---

## 3. High severity — design that will need rework mid-build

### H1 · Sorting by `match_score` is not implementable as specified

Phase 4 promises `GET /api/v1/campaigns` that "dynamically computes `match_score` using `engine.py`" **and** "supports sorting by `match_score`" with cursor pagination. You cannot `ORDER BY` / paginate in SQL on a value computed in Python after the rows come back — you'd be sorting one page at a time, so page 2 is not the second-best 20 matches. The same flaw applies to `GET /api/v1/creators?sort_by=match_score` for brands.

TRD §10 already anticipated this — "mirrored in SQL for fast database-level sorting" — and the plan dropped that half of the sentence.

**Fix:** decide in Phase 1 and write it down. The 50/25/25 formula is three `CASE` expressions over indexed columns, so option (a) is cheap and keeps one source of truth if you unit-test the Python engine and the SQL expression against identical fixtures:

```sql
(CASE WHEN lower(p.niche) = lower(:category) THEN 50 ELSE 0 END)
+ (CASE WHEN p.platform = :platform THEN 25 ELSE 0 END)
+ (CASE WHEN p.rate_or_budget_bdt <= :budget THEN 25
        WHEN p.rate_or_budget_bdt <= (:budget * 1.2)::int THEN 12 ELSE 0 END) AS match_score
```

Alternative, if you want exactly one implementation: restrict `sort_by=match_score` to a bounded candidate window (filter in SQL, score and sort the top N in Python, document the cap). That is an honest product behaviour; silently mis-paginated "best matches" is not — and this ranking *is* the product's core differentiator per PRD §2.2.

### H2 · One `profiles` table cannot serve both Creators and Brands

`profiles` has `handle`, `niche`, `platform`, `followers_count` and `rate_or_budget_bdt` all **NOT NULL** (`profile.py:38-43`). A brand has no primary platform and no follower count. Meanwhile PRD §7.2 requires brand fields that have no column at all: industry category, website / social page URL, typical campaign **budget range**, past campaign showcase.

So today, registering a brand forces junk values into creator-shaped columns, and Screen 15 (Brand Settings) has nothing to bind to. The plan's migration 002 only adds `city` and `engagement_rate` — it does not touch this.

**Fix:** resolve in 002 (§7 Q4). Either a separate `brand_profiles` table (cleanest, matches the role split, costs a join on discovery) or role-conditional nullable columns on `profiles` with `CHECK` constraints keyed on the user's role (fewer joins, weaker guarantees). Pick one before any profile or discovery code is written — this is the schema that Phases 3, 4, 9, 10 all build on.

### H3 · Chat threading contradicts the chat UI

Schema and PRD §7.5 enforce **one canonical thread per user pair** (`CHECK (user_one_id < user_two_id)`, `UNIQUE(user_one_id, user_two_id)`). Phase 10 then specifies a chat screen with a "campaign context header". When the same brand and creator do two deals — which is the *success case* for a marketplace — there is exactly one thread and no way to say which campaign it belongs to.

**Fix:** decide (§7 Q3). Either keep pair-canonical and put a deal switcher in the header (no schema change; chat history stays continuous across deals, which is arguably nicer), or add `conversations.application_id` for per-deal threads (changes the unique constraint, the accept-pitch upsert in Phase 4, and two screens). Deciding this *after* Phase 4 ships means rewriting the accept-pitch transaction and a migration on live data.

### H4 · `charge_enabled` has two sources of truth, and no caching strategy

It lives in **both** `Settings.CHARGE_ENABLED` (`config.py:49`, from `.env`) and `platform_settings.charge_enabled` (`settings.py:18`, the DB singleton). ADR 004 says an admin toggles it in the Owner Screen with zero code changes — so the DB must win and the env var must go, or be explicitly labelled bootstrap-only-for-seeding. The plan never says which, and PRD §8.4 writes it as `settings.charge_enabled`, which reads like the env one.

Second, unaddressed problem: `require_active_membership` will consult `platform_settings` on **every authenticated request**. That is a DB round-trip per request for a row that changes once a quarter.

**Fix:** declare the DB authoritative, delete `CHARGE_ENABLED` from `config.py`/`.env.example`, and cache the settings row in Redis with explicit invalidation on `PATCH /admin/settings` (plus a short TTL as a backstop). Record it as ADR 005. Add a test that toggling via the admin endpoint changes guard behaviour within one request.

### H5 · The review gate is exploitable, and reviews are the product's whole trust claim

Phase 5 copies PRD §8.3 verbatim: a review is allowed as soon as `application.status == ACCEPTED`. So:

- a brand can accept a pitch and immediately post 1★ before any work exists;
- a creator and a friendly brand can manufacture a 5★ history in under a minute, with no deliverable, no payment, nothing.

PRD §2.2 sells this platform against Facebook groups on exactly one axis: *"Mutual 1–5 star ratings strictly gated behind an accepted pitch collaboration."* If acceptance is the only gate, the ratings are as unverifiable as the DM screenshots they're meant to replace. The state machine in TRD §7.1 already has `DELIVERED → COMPLETED`, and migration 002 is already adding `deliverable_status`, so the correct gate is one column away.

**Fix:** gate reviews on `deliverable_status == APPROVED` (fall back to `ACCEPTED` + N days so a non-responsive counterparty can't block a legitimate review forever). This needs a PRD §8.3 amendment, so it's a product decision (§7 Q2) — but engineering-wise it is cheap now and expensive once reviews exist in production.

### H6 · `avg_rating` recomputation has no mechanism, and admin "hide review" forgets it

Phase 5 says review submission "atomically recomputes the recipient `profiles.avg_rating` and `review_count`" with no mechanism named. Two concurrent reviews for the same recipient, read-modify-write, and one is lost.

Worse: Phase 8 and Phase 11 both add admin "hide flagged review" (`is_hidden = true`) and **neither mentions recomputing the aggregate**. Hide a 1★ review and the cached average still contains it — so a moderation action silently produces wrong public data.

**Fix:** one statement, no read-modify-write, used by *both* paths:

```sql
UPDATE profiles p SET
  avg_rating   = COALESCE((SELECT ROUND(AVG(r.stars), 2) FROM reviews r
                           WHERE r.to_user_id = p.id AND NOT r.is_hidden), 0),
  review_count = (SELECT count(*) FROM reviews r
                  WHERE r.to_user_id = p.id AND NOT r.is_hidden)
WHERE p.id = :recipient_id;
```

Add a test that hiding a review moves the average.

### H7 · Migration 002 must create the `pg_trgm` extension itself

`pg_trgm` exists today only because `docker/postgres/init-extensions.sql` runs on first container init. That file does **not** run in GitHub Actions service containers, and does not exist on managed Postgres. The moment CI runs `alembic upgrade head`, Phase 1's GIN trigram indexes fail.

**Fix:** `op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")` at the top of 002's `upgrade()`, and drop the reliance on the init script. (Note `uuid-ossp` in that file is now dead weight — UUIDs are generated in the application.)

### H8 · Models and migration 001 have already drifted

The models declare `Enum(..., native_enum=False)`, which SQLAlchemy renders as `VARCHAR(n) + CHECK (value IN (...))`. Migration `001_initial_schema.py` instead wrote plain `sa.String(50)` with **no CHECK** for `role`, `status`, `platform`, `membership_tier`, `campaign_type`, `kind` — every enum column in the schema. Two consequences: the database does not actually constrain enum values, and `alembic revision --autogenerate` will emit phantom diffs forever, which is how real migrations get lost in the noise.

Separately, `idx_campaigns_search` (`001:81`) omits the `featured_until DESC NULLS LAST` term that TRD §5 specifies — and Phase 4's "pin active `featured_until > NOW()`" ranking is precisely the query that needs it. `idx_payments_user_status` and `idx_apps_creator` also sort `created_at` ASC where the TRD says DESC.

**Fix:** correct these in 002, and add the `alembic check` gate from B4 so drift can never silently accumulate again.

### H9 · The API container will fail on `python-magic`, and runs as root

Phase 3 adds `python-magic` for magic-byte inspection. It is a binding to the system **`libmagic1`** library, which `Dockerfile.api` does not install (it installs `libpq5` and `curl` only). This works on a dev laptop that happens to have it and fails in the container — the worst failure mode.

Same file: the image **runs as root** (no `USER` directive), there is no `HEALTHCHECK` despite compose depending on service health elsewhere, and dependencies install via `pip install --user` with no lockfile. Phase 12 lists "non-root Docker containers" on a checklist but no task creates the user.

**Fix:** add `libmagic1` to the runtime stage, add a non-root `USER` + `HEALTHCHECK` in Phase 0 (not Phase 12 — it affects file permissions for every volume mount in between), and switch the image to `uv sync --frozen` per B1.

### H10 · The frontend is serialized behind nine backend phases, which is the opposite of "ASAP"

Frontend work starts at **Phase 9 of 12**. Per the ownership table, Kalpona Koly owns Phases 9–11 — **all 19 portal screens plus the design system plus the admin portal, alone** — while three people split the backend and then have nothing left to do. Until Phase 9 there is no running product to show anyone, no usability feedback, and no early discovery of the API-shape problems that only surface when a real screen binds to a real response.

This is the plan's biggest *schedule* defect, and it is self-inflicted: the dependency is not real. The OpenAPI schema can be frozen per module, and the frontend can build against generated types with mocked responses.

**Fix:** two parallel tracks from Phase 1 with a contract-first handshake (§6). When a backend module's Pydantic schemas are written, run `make codegen` and hand over; the frontend builds that screen against the typed client with MSW mocks and swaps to the live API when the module lands. Rebalance: a second person joins the frontend from Phase 2, and the 19 screens split by portal.

### H11 · `make codegen` runs once, at Phase 8

ADR 002 makes the generated client the single source of truth for frontend types. The plan regenerates it exactly once, in Phase 8, after all backend work is done. Until then the frontend is either untyped or hand-typed — the precise failure ADR 002 exists to prevent.

Also, `scripts/generate-client.sh` is broken today: it runs `python3 -c "from app.main import app"` from the repo root, where `app` is not importable (it needs `cwd=apps/api`), and then swallows the failure with `|| true`. So it currently "succeeds" while producing nothing.

**Fix:** fix the script's working directory and remove `|| true` in Phase 0; add `make codegen` + `tsc --noEmit` to **every** backend phase's exit gate.

### H12 · No task stands up staging, which the trial release depends on

TRD §15 mandates a staging environment on continuous auto-deploy from `main`; PRD release Stage 3 is "Free Trial Deployment … onboard initial cohort". The plan has no task that creates it — Phase 12 only *documents* deployment in a runbook. So the 5–10 person closed trial has nowhere to run, and the first real deploy would be straight to production.

**Fix:** a short deploy phase after the backend is feature-complete and the core screens exist (§6 Phase 8.5), so the team is dogfooding on staging for the whole frontend build rather than discovering infrastructure problems at go-live.

---

## 4. Medium severity

| # | Finding | Fix |
| :--- | :--- | :--- |
| **M1** | **Five unresolved either/or choices** will cause churn: `pwdlib` vs `passlib`, `slowapi` vs custom limiter, Brevo vs Resend, VAPID vs FCM, `engagement_rate` NUMERIC vs string. | Decide now, record as ADRs. Recommended: **`pwdlib`** (passlib is dead); **custom Redis limiter** — `slowapi` cannot limit WebSockets, forces `request` into every signature, and you need "30 pitches/day **per creator**", a per-user quota it doesn't model; **Resend** in dev + **Brevo** for trial volume behind one provider interface; **drop push** (M2); `NUMERIC(5,2)` with formatting in the frontend. |
| **M2** | **Web Push is scope creep.** Phase 6 adds `pywebpush` + VAPID + subscription endpoints, but **no screen in the 30-screen prototype is a notification surface** — the prototype mentions "notification" once. It needs a service worker, HTTPS and a permission-prompt UX, for zero designed UI. | Cut push and the `notifications` UI from R1.0. Keep email (Celery) + in-app unread badges, which the shell already needs. Defer to R1.1 — or add a notification drawer to `PortalShell` and say so explicitly. |
| **M3** | `analytics_events` is written synchronously on `search.executed` (Phase 3) — a write on the hottest read path, against the p95 < 150 ms NFR. | Fire-and-forget via Celery, or sample. |
| **M4** | **Error contract is incomplete.** `core/exceptions.py` handles only `ProblemDetailException`. `RequestValidationError` (422), bare `HTTPException` and unhandled 500s return FastAPI's default shapes — so TRD §6's "all errors are RFC 7807" is false, and Phase 9's `ErrorBanner` expects `correlation_id` on *every* error. | Add the three missing handlers in Phase 0; test one of each. |
| **M5** | **Production config is not guarded.** `JWT_SECRET_KEY` ships an insecure default (`config.py:40`) with no fail-fast when `ENVIRONMENT=production`; `DEBUG` defaults `True` and feeds `echo=DEBUG` (`database.py:11`), so production logs every SQL statement including parameters; `BACKEND_CORS_ORIGINS` is typed `List[str]`, so a comma-separated env value crashes pydantic-settings at boot (the unused `field_validator` import shows a parser was intended and never written). | Phase 0: a `@model_validator` that refuses to boot in production with a default secret or `DEBUG=True`, a CORS origins parser, and a test for each. |
| **M6** | **No admin bootstrap path.** `/auth/register` correctly refuses `ADMIN` — so in production no admin can ever exist. The only admin creation is the dev seed script. | `make create-admin` one-shot CLI writing an `audit_logs` entry; document in the runbook. |
| **M7** | **Email-verification policy undefined.** `UserStatus.PENDING_VERIFICATION` exists but the model defaults to `ACTIVE` (`user.py:30`). Nothing says whether an unverified user can use the app. | Decide and encode. Recommended: full read access + a persistent banner, but block **pitching** and **campaign publishing** until verified — protects liquidity without letting throwaway emails spam the marketplace. |
| **M8** | `next.config.mjs` sets `images.remotePatterns` to `hostname: "**"` — an open image proxy on your own origin (bandwidth abuse, SSRF-flavoured probing). Phase 12's security checklist doesn't name it. | Restrict to the R2 / MinIO hosts. |
| **M9** | **No NFR verification.** PRD §9 commits to p95 < 150 ms reads, < 80 ms WS fan-out, FCP < 1.8 s on 4G. Nothing measures any of it; Phase 12 has no load test. | Add free **`k6`** (or `locust`) scripts for the search + pitch + WS paths, and Lighthouse CI for FCP. Otherwise those numbers are unverified claims at sign-off. |
| **M10** | **No accessibility gate**, despite "zero compromise" and mixed Latin/Bengali typography. | `@axe-core/playwright` (free) in the E2E suite + an explicit Bengali-rendering check at 375 px. |
| **M11** | **Backups are documentation-only.** Phase 12 writes a runbook; RPO ≤ 15 min / RTO ≤ 60 min (PRD §9) are asserted, never demonstrated. | Go-live requires a *running* encrypted `pg_dump` schedule **and** one executed restore drill with its output recorded in this repo. |
| **M12** | **WebSocket operations unspecified:** no heartbeat/ping-pong or idle timeout, no per-user connection cap, no max message size, no Redis Pub/Sub reconnect behaviour. Also the WS ticket lives in Redis, so the `dev-no-redis` profile cannot issue one — and the suspension kill-switch is a Redis key, so that profile silently disables it. | Specify all five in Phase 6. Fence `dev-no-redis` as local-only in the Makefile help and the runbook; it must never describe a deployed environment. |
| **M13** | `Idempotency-Key` handling is one sentence. Unspecified: cache key scope, replay-with-different-body behaviour, whether failures are cached. | Scope by `user + method + path + body-hash`; never cache 5xx; `409` on key reuse with a different body. |
| **M14** | **No migration-safety policy**, though TRD §15 claims zero-downtime migrations and 002 alters live tables. | State expand/contract explicitly: add nullable → backfill → enforce `NOT NULL` in a later migration; never rename in place. |
| **M15** | `campaigns.references` — `REFERENCES` is a reserved SQL word. SQLAlchemy quotes it, but it's a foot-gun in raw SQL, `pg_dump` output and any BI tool. | Rename to `reference_links` in 002 (and in TRD §5.1). |
| **M16** | `profiles` has **no `created_at` / `updated_at`** — it omits `TimestampMixin`. PRD §3's headline activation KPI is "profile completion within 24 hours of registration", which this table cannot answer. | Add timestamps in 002. |
| **M17** | `audit_logs` is documented as append-only and immutable but inherits `TimestampMixin`'s `updated_at` with `onupdate`. | Drop `updated_at` from `AuditLog`, or add a DB-level guard, so the claim is true. |
| **M18** | **Docs sync is not a per-phase task**, contrary to Sarwar's standing requirement. Known drift to fix: PRD/TRD say **Next.js 14** while the repo is Next 15 + React 19; TRD §11 says `bleach` while the plan picks `nh3`; TRD §4 specifies an **opaque random 256-bit** refresh token while Phase 2 implements a **JWT** refresh token with `jti` (a legitimate choice — but the TRD is the contract and must be amended, not silently diverged from); `README.md:243` contains a broken `file:///home/sarwar/projects/...` link. | Add "docs updated — `sarwar_logs.md`, ADR in `ARCHITECTURE.md`, PRD/TRD deltas, `README.md`" to **every** phase's exit gate. |

---

## 5. Defects inherited from the PRD/TRD (product decisions, not engineering ones)

These are not the junior's errors — the plan faithfully implements the spec. The spec is wrong, so implementing it faithfully ships the defect.

1. **Review gating on `ACCEPTED`** (PRD §8.3) — see H5. Makes the platform's central trust claim unenforceable. Needs a PRD amendment.
2. **One canonical chat thread per user pair** (PRD §7.5) vs. a campaign-aware chat UI — see H3.
3. **A single `profiles` table for two fundamentally different entities** (TRD §5) — see H2. The TRD schema dictionary simply has no brand fields.
4. **`charge_enabled` written as both an env setting and a DB column** across PRD §8.4 / ADR 004 / TRD §8 — see H4.
5. **"Zero cost" vs. "bind production domain `brandkotha.com`"** (PRD Stage 5) — see B6. Internally contradictory as written.
6. **Match score "mirrored in SQL"** (TRD §10) was specified and then dropped from the plan — see H1.

---

## 6. Recommended re-sequenced plan

Same 12 phases of *content* — re-ordered so gates are real, infrastructure risk is front-loaded, and four people work in parallel. **T-shirt sizes assume four part-time contributors; the critical path is the backend track.**

### Phase −1 · Decision gate (½ day, Sarwar + Team A)
Resolve §7 Q1–Q4 plus M1, M2, M7. Record each as an ADR in `ARCHITECTURE.md`. **Nothing else starts until these are written down** — four of them change the database schema, and one changes where the product runs.

### Track A — Backend (critical path)

| Phase | Content | Size |
| :--- | :--- | :--- |
| **A0 · Foundation** | `uv` + Python 3.12 pin + `uv.lock` (B1) · pytest harness & fixtures (B2) · `make test` → pytest (B3) · GitHub Actions CI with Postgres+Redis services, `alembic check`, gitleaks (B4) · lint/type debt cleared + `[tool.mypy]` (B5) · RFC 7807 handlers for 422/HTTPException/500 (M4) · prod config guard + CORS parser (M5) · structlog + redaction · real `/health/ready` · Dockerfile: `libmagic1`, non-root, HEALTHCHECK (H9) · fix `generate-client.sh` (H11) · MinIO + Mailpit + celery-worker + celery-beat in compose | **M** |
| **A1 · Schema 002** | `uuid7` PKs · brand-profile resolution (H2) · chat-threading decision (H3) · `pg_trgm` extension **in the migration** (H7) · fix enum/index drift from 001 (H8) · profile timestamps (M16) · `reference_links` (M15) · `audit_logs` immutability (M17) · match-score SQL expression + supporting index (H1) · `disputes`, `failed_jobs`, `user_blocks`, `shortlists`, `analytics_events` · idempotent seed + `make create-admin` (M6) | **M** |
| **A2 · Auth & security middleware** | As planned, plus: DB-authoritative `charge_enabled` with Redis caching (H4) · email-verification policy (M7) · custom Redis limiter incl. per-user daily quotas (M1) · full `Idempotency-Key` semantics (M13) | **L** |
| **A3 · Profiles, discovery, shortlists, media** | As planned | **M** |
| **A4 · Campaigns, matching, pitches** | As planned, with the SQL match expression from A1 and parity tests against `engine.py` | **L** |
| **A5 · Collaborations & reviews** | As planned, plus the corrected review gate (H5) and the single-statement aggregate recompute shared with admin hide-review (H6) | **M** |
| **A6 · Chat, Celery, email notifications** | As planned, **minus web push** (M2), plus the five WS operational rules (M12) | **L** |
| **A7 · Billing** | As planned — the strongest phase in the original document, keep it verbatim | **M** |
| **A8 · Admin & observability** | As planned, plus `/metrics`, and aggregate recompute on hide-review | **M** |

Every A-phase exit gate additionally requires: CI green · `make codegen` + `tsc --noEmit` (H11) · docs updated (M18).

### Track B — Frontend (starts at A1, parallel)

| Phase | Content | Size |
| :--- | :--- | :--- |
| **B0 · Design system & shell** | Emerald/teal tokens, type scale (Plus Jakarta Sans / Inter / Noto Sans Bengali), UI kit, `PortalShell`, providers, 4-state matrix, MSW mocks against the generated client | **M** |
| **B1 · Public + onboarding** (screens 1–4) | Swaps to live API when A2 lands | **M** |
| **B2 · Creator portal** (16–23) | Follows A3/A4/A5 | **L** |
| **B3 · Brand portal** (5–15) | Follows A3/A4/A5 — **split across two people**, 11 screens is not a one-person phase (H10) | **XL** |
| **B4 · Admin portal** (24–30) | Follows A8 | **L** |

### Phase C · Staging deploy (after A8 + B1; H12, B6)
Stand up the chosen host, Nginx + TLS, Cloudflare, R2, Mailpit→Brevo cutover, auto-deploy from `main`, encrypted `pg_dump` schedule **plus one executed restore drill** (M11). The team dogfoods staging through all of Track B.

### Phase D · Verification & go-live verdict
Playwright E2E at 375×812 (throttled) and 1440×900 · `@axe-core/playwright` (M10) · k6 load test + Lighthouse against the PRD §9 NFRs (M9) · OWASP checklist including `remotePatterns` (M8) · 30-screen visual parity audit against `docs/screenshots/` · legal pages · `SECURITY.md` + `DEPLOY_RUNBOOK.md` · **signed verdict**.

### Ownership (rebalanced)

| Member | Track |
| :--- | :--- |
| **Sarwar Jahin** | A0, A2, A7, A8, Phase C, Phase D (backend core, security, billing, admin API, infra, CI/CD, go-live) |
| **Mahir Tajuar Akash** | A1, A3, A4, A5 (schema, data integrity, marketplace loop) |
| **Rawfun Shovon** | A6, then **B3 with Kalpona** (realtime/workers, then brand portal) |
| **Kalpona Koly** | B0, B1, B2, B3, B4 (design system and portals) |

---

## 7. Decisions required from Sarwar

> ✅ **All four resolved on 4 Dec 2026** and recorded as **ADR 005–009** in [ARCHITECTURE.md](ARCHITECTURE.md); [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) has been reissued as **v3.0** against them. Outcomes: **Q1** → Render + Cloudflare + Neon, with Celery and Web Push deferred to R1.1 (ADR 009) · **Q2** → gate reviews on an `APPROVED` deliverable (ADR 005) · **Q3** → pair-canonical threads + deal switcher (ADR 006) · **Q4** → separate `brand_profiles` table (ADR 007). A fifth decision surfaced during hosting research: **Argon2id parameters are environment-scoped** (ADR 008), because TRD §4's 64 MiB / p=4 cannot run on a 512 MB / 0.1 CPU instance. The table below is retained as the record of what was asked and why.

| # | Question | Blocks | Recommendation |
| :--- | :--- | :--- | :--- |
| **Q1** | Where does the trial / production stack actually run, and is any spend allowed? | B6, Phase C, all Docker/Nginx work | **Oracle Cloud Always Free ARM VM**; fall back to a ~৳700/mo Hetzner VPS. Free subdomain for Stage 3, buy `brandkotha.com` at Stage 5. |
| **Q2** | Review gating: keep `ACCEPTED` (current PRD) or require an approved deliverable? | H5, A5, PRD §8.3 amendment | **Require `APPROVED`**, with an `ACCEPTED` + N-day fallback. |
| **Q3** | Chat: one thread per user pair with a deal switcher, or one thread per accepted pitch? | H3, A1 schema, A4 accept transaction, 2 screens | **Per user pair + deal switcher** — no schema change, continuous history across repeat deals. |
| **Q4** | Brand profiles: separate `brand_profiles` table, or role-conditional nullable columns on `profiles`? | H2, A1, A3, A4, B2, B3 | **Separate table.** The two entities share almost no fields; the join cost is trivial at this scale. |

Plus three I will take as decided unless you say otherwise: **web push cut from R1.0** (M2) · **unverified users can browse but not pitch or publish** (M7) · the M1 library picks.

---

## 8. Research / access I'd want

I do **not** need Chrome remote access — I have a built-in browser in this session and can research directly. What I would confirm before Phase C and Phase A7, because all of it changes faster than any document:

- Current Oracle Always Free ARM capacity/eligibility in the BD region, and whether the fallback VPS is needed
- Live free-tier limits: Cloudflare R2, Brevo, Resend, Grafana Cloud, UptimeRobot
- SSLCommerz / bKash Tokenized Checkout / aamarPay **sandbox onboarding requirements** — specifically whether sandbox credentials need a trade licence, since that determines whether Phase A7 can be verified against anything other than the mock gateway
- Google Play billing policy for digital memberships from Bangladesh, only if the Capacitor wrapper is ever revived

Say the word and I'll run that research and fold the answers into the revised plan.

---

*Review prepared for Team A. Once Q1–Q4 are answered I will rewrite [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) as v3.0 against the structure in §6, and update [ARCHITECTURE.md](ARCHITECTURE.md) (new ADRs), [BrandKotha_PRD_and_TRD_v2.md](BrandKotha_PRD_and_TRD_v2.md) (§5 amendments) and [sarwar_logs.md](sarwar_logs.md) in the same pass.*
