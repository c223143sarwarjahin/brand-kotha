# BrandKotha — Team A Work Allocation

**Companion to:** [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) v3.0 · [ARCHITECTURE.md](ARCHITECTURE.md) ADR 001–009
**Date:** 4 December 2026

---

## How this is split

**Sarwar Jahin owns the complete critical path** — foundation, schema, authentication, the marketplace loop, real-time chat, billing core, the admin core, the design system, the primary screens of all four portals, and deployment. When that scope is done, BrandKotha is a working, demonstrable product on its own: a brand registers, publishes a brief, sees ranked pitches, accepts one, chats live with the creator, approves the deliverable and exchanges reviews, with an admin running the platform behind it.

**Everyone else owns whole backend modules, not add-ons.** Akash, Kalpona and Rawfun each build self-contained modules end to end — their own routers, services, repositories, migrations-adjacent code and tests. Nobody is handed finished work to decorate.

The mechanism that makes this safe is **dependency inversion**: Sarwar owns the *interface*, a teammate owns the *implementation*.

| Interface (Sarwar, with a trivial stub) | Implementation (teammate) |
| :--- | :--- |
| `EmailProvider` protocol + a Mailpit/console stub in A0 | Rawfun — real Resend and Brevo adapters, HTML templates, retries |
| `PaymentGateway` protocol + `MockSandboxGateway` so webhook tests pass | Akash — SSLCommerz, aamarPay · Rawfun — bKash Tokenized |
| `MediaStorage` protocol + a local-filesystem stub | Akash — S3-compatible adapter for LocalStack (dev) and R2 (prod), presign, sanitization |
| Audit-row writer, called from every admin mutation | Rawfun — the audit viewer, filtering and CSV export |

Sarwar's code never waits on an implementation, and the implementations are real engineering rather than busywork. Each teammate item below also records **what the product does if that item has not landed yet** — always a graceful reduction, never a broken flow.

---

## Sarwar Jahin — Critical path

### Backend foundation

| Phase | Scope |
| :--- | :--- |
| **A0** | Entire phase. `uv` + Python 3.12 pin + committed `uv.lock`; `setup.sh` interpreter assertion; the pytest harness (`conftest.py`, test-DB lifecycle, per-test rollback, `get_db` override, per-role `AsyncClient` fixtures, `fakeredis`); `make test` switched to pytest; GitHub Actions CI including `alembic check` and `gitleaks`; existing lint/type debt cleared and `[tool.mypy]` configured; the three missing RFC 7807 handlers; production config guard and CORS parser; `Settings.CHARGE_ENABLED` removed; `structlog` with redaction; real `/health/ready`; `libmagic1` + non-root `USER` + `HEALTHCHECK` in the API image; LocalStack S3 and Mailpit in compose; `generate-client.sh` fixed; PRD/TRD Next.js 14→15 correction. **Plus the four protocols above with their stubs**, so teammates can start against a stable contract. |
| **A1** | Migration `002_prototype_alignment` in full — `uuid7` PKs, `brand_profiles`, creator-profile additions and timestamps, campaign brief columns, `applications` deliverable columns, `platform_settings` pricing, `disputes` / `user_blocks` / `shortlists` / `analytics_events`, `CREATE EXTENSION pg_trgm` inside the migration, the `001` enum and index drift repaired, `AuditLog.updated_at` dropped, the match-score SQL expression with its index and parity fixtures, GIN trigram indexes, and the written expand/contract policy. <br/>*One migration, one author — splitting a single Alembic revision across people is a merge-conflict factory. Teammates' tables are created here so their modules have schema to build on from day one.* |
| **A2** | Entire phase. `pwdlib` at ADR 008 parameters with the cost factor stored alongside the hash; `pyjwt` with `jti`; the full `auth` module; `get_current_user` with Postgres-authoritative suspension; `require_role`, `require_verified_email`, `require_active_membership`; the Redis settings cache with admin invalidation; the custom sliding-window rate limiter including the per-creator daily pitch quota; `Idempotency-Key` semantics. |

### Marketplace core

| Phase | Scope |
| :--- | :--- |
| **A3** *(part)* | `GET/PUT /profiles/me`, role-dispatched across `profiles` and `brand_profiles` — the write side that onboarding depends on. Creator summary fields embedded in the pitch payload, so the pitch review screen needs no separate profile call. |
| **A4** | Entire phase. Campaign CRUD with the full rich brief; `GET /campaigns` with match score and breakdown; the SQL match-score ranking with globally correct pagination; pitch submission with the single-pitch invariant and score snapshot; `PATCH /pitches/{id}/status` with `SELECT … FOR UPDATE` and the canonical conversation upsert; withdrawal. |
| **A5** *(part)* | The deliverable happy path — `POST /pitches/{id}/deliverable` and brand approval to `APPROVED` — because ADR 005 gates reviews on it. The full `reviews` module: eligibility gating, the 7-day fallback, one-per-side enforcement, and the single-statement aggregate recomputation shared with admin hide-review. |
| **A6** | Entire phase. Conversation and message endpoints with the strict pair guard and unread counts; the 30-second single-use WS ticket; `WS /ws/chat` with block checks, `nh3` sanitization, persist-before-publish and Redis Pub/Sub fan-out; heartbeat, connection caps, message size limits and reconnect behaviour; the ADR 006 deal switcher payload. |
| **A7** *(part)* | The `PaymentGateway` protocol and `MockSandboxGateway`; `GET /billing/plans`; `POST /billing/checkout` with server-side pricing and idempotency keys; the webhook handler with signature verification, the serializable entitlement transaction and duplicate-webhook immunity; `GET /billing/history`. <br/>*The whole billing engine is provably correct against the mock before a single real gateway credential exists.* |
| **A8** *(part)* | `admin/overview` shell, `GET/PATCH admin/settings` with cache invalidation, the payments ledger with approve/reject, user verification and suspension with token purge, the audit-row writer called from every admin mutation, and `/metrics`. |

### Frontend core

| Phase | Scope |
| :--- | :--- |
| **B0** | Entire phase. The emerald/teal token system replacing the current blue/navy config; the full UI kit; `AppProviders` with the silent refresh interceptor and the `WebSocketProvider` including Render cold-start handling; `PortalShell` for mobile and desktop with live badges and the paywall gate; MSW mocks; the four-state matrix as a reusable pattern. <br/>*Owned here because every screen in every portal renders through it.* |
| **B1** | Entire phase — sign-in, recovery, dual-role registration, and the role-dispatched onboarding wizard. |
| **B2** *(part)* | Creator dashboard, campaign feed with live match badges, campaign brief detail with the single-pitch form, pitch tracking, and creator chat. |
| **B3** *(part)* | Brand dashboard, the post-campaign brief builder, campaign manager, the pitch review screen with the match breakdown ring and accept/decline, brand chat with the deal switcher, collaborations approval, and brand settings. |
| **B4** *(part)* | Admin overview, the `charge_enabled` settings screen with all pricing inputs, the payments ledger, and user verification/suspension. |

### Deployment and sign-off

| Phase | Scope |
| :--- | :--- |
| **C** | Entire phase. Render service with auto-deploy and release-command migrations; Neon project; Render Key Value; Cloudflare Workers/Pages via the OpenNext adapter; Cloudflare DNS/TLS/WAF and subdomain; R2 bucket, CORS and the `images.remotePatterns` narrowing; Resend/Brevo cutover; the warm-ping and nightly-job cron; Actions secrets; the encrypted nightly `pg_dump` **and the executed restore drill**; uptime monitors. |
| **D** *(part)* | The OWASP API Top 10 audit, `SECURITY.md`, `DEPLOY_RUNBOOK.md` with every accepted constraint recorded verbatim, and the final go-live verdict. |

---

## Mahir Tajuar Akash — Discovery, media and trust modules

Four complete backend modules plus two payment gateway adapters, each owned end to end.

### `media` — full module, from scratch

The `MediaStorage` S3-compatible adapter for LocalStack (dev) and R2 (prod) behind Sarwar's protocol; `POST /media/presign` with MIME allow-list and the 5 MB / 15 MB size ceilings; `POST /media/confirm` with `python-magic` magic-byte verification against the declared type and Pillow EXIF-GPS stripping; short-lived presigned GET URLs for dispute and payment evidence; the full test suite including a real GPS-bearing JPEG round-tripped through LocalStack S3.

*If not yet landed:* avatars, logos and portfolios use pasted external URLs — which the PRD already supports as `portfolio_url` — so profiles are complete, just not self-hosted.

### `discovery` — full module, from scratch

`GET /creators` with every filter (`niche`, `platform`, `city`, follower band, `max_rate`, `verified_only`), `pg_trgm` fuzzy `q` search, all sort orders, featured-first pinning and cursor pagination; `GET /creators/{handle_or_id}` as the full media-kit payload with verified reviews; the brand-side match-score projection reusing Sarwar's SQL expression; cross-tenant and pagination-correctness tests.

*If not yet landed:* brands reach creators through the ranked pitch list on their own campaigns rather than outbound search. The loop is unaffected.

### `shortlists` — full module

`POST/DELETE /shortlists/creators/{id}`, `GET /shortlists` with the creator summary projection, unique-pair constraint handling, and BOLA isolation tests.

*If not yet landed:* no bookmarking; brands work from pitches and search.

### `moderation` — full module, from scratch

`POST/DELETE /users/{id}/block` and `GET /users/blocked`; blocked-pair enforcement at both the REST and WebSocket boundaries; `POST /disputes` with the revision-reason snapshot; the revision workflow in `applications` — `revision_count` capped at two, `revision_notes`, and the 422 escalation beyond the cap; the admin surface for all of it (moderation queue, pause/feature campaign, hide review calling Sarwar's shared recompute, dispute queue and resolution).

*If not yet landed:* deliverables submit and approve cleanly; a revision request is a chat message instead of tracked state; blocking and disputes arrive in R1.1.

### Payment gateway adapters

`SSLCommerzGateway` (session creation plus `val_id` server-to-server validation) and `AamarPayGateway` (transaction-check API) behind Sarwar's `PaymentGateway` protocol, each with sandbox and production configuration and signature-verification tests against recorded fixtures.

*If not yet landed:* billing runs on `MockSandboxGateway`, which is all a `charge_enabled = False` trial needs.

### Frontend

Brand creator-discovery screen with the multi-filter panel, shortlist toggle and invite-to-brief modal; the creator media kit screen; admin moderation and dispute screens.

---

## Kalpona Koly — Data seeding, analytics and public surface

### `analytics` — full module, from scratch

The `analytics_events` writer, dispatched off the request path so `search.executed` never adds a synchronous insert to the hottest read endpoint; event emission across all ten PRD §10 funnel events; and the aggregation queries behind the admin overview — North Star collaboration count, the registration→profile→pitch→accept→review funnel, and cohort D7/D30 retention from session activity.

*If not yet landed:* the admin overview shows live counts from the primary tables instead of funnel history; no retention curves.

### Seed data and fixtures — full ownership

`app/db/seed.py` (`make seed`), idempotent across repeated runs: singleton `platform_settings`, admin, Dhaka and Chattogram brands across Beauty, Skincare, Fashion and Food, creators in the 10K–150K band with realistic Bengali and English bios and handles, campaigns with complete briefs, pitches at varied match scores, conversations with message history, reviews, and sample payments. Plus the shared test data factories every other module's tests import, and the `make create-admin` CLI with its audit entry.

*Owned here because she consumes it:* the screens can only be judged against the prototype with data that looks real, so the person auditing fidelity should author the fixtures.

*If not yet landed:* demos run on hand-registered accounts — slower to set up, nothing blocked.

### Frontend and design

Marketing landing page content, the three-step brand and creator explainers and the `charge_enabled`-aware pricing presentation; empty, loading and error state copy and illustration across all portals; Bengali and English typography verification in `Noto Sans Bengali` alongside `Plus Jakarta Sans` and `Inter`; the 30-screen parity audit against `docs/screenshots/` at 1440×900 and 375×812, fixing horizontal overflow, sub-44px touch targets and type-scale drift; `/legal/privacy`, `/legal/terms` and `/legal/refund`.

*If not yet landed:* screens are functional and on-brand with minor layout drift at the extremes; default skeletons and plain-text empty states ship. Legal pages are required before public launch (PRD §12), not before the closed trial.

---

## Rawfun Shovon — Notifications, scheduled jobs and verification

### `notifications` — full module, from scratch

The real `EmailProvider` implementations behind Sarwar's protocol: Resend and Brevo adapters with a shared retry and backoff policy, provider selection by environment, and clean degradation to the Mailpit stub when no key is configured. Responsive HTML email templates for verification, password reset, pitch received, pitch accepted or declined, deliverable approved and the new-message digest — all rendering correctly in Bengali and English. Bounce and failure logging.

*If not yet landed:* emails print to the console or land in Mailpit, which is enough for local and trial use; nothing in the product flow stalls.

### Scheduled jobs — full module

`POST /api/v1/admin/jobs/run-scheduled`, authenticated and idempotent, doing the work Celery Beat would have done under ADR 009: expiring 30-day memberships, expiring 7-day profile and campaign boosts, and the payment-reconciliation pass comparing `CONFIRMED` records against gateway settlement. Correct `Asia/Dhaka` boundary handling, safe to call twice in the same window, with tests covering the clock edges.

*If not yet landed:* nothing expires during the trial, which is correct — `charge_enabled` is false and no memberships exist. Required before Stage 4.

### `audit` — viewer and export

`GET /api/v1/admin/audit-logs` with actor, action, entity-type and date-range filtering and cursor pagination over the append-only table; CSV export for financial and moderation review; the admin audit-log screen.

*If not yet landed:* audit rows are written from day one by Sarwar's admin mutations and readable directly from the database until the viewer ships.

### `BkashTokenizedGateway`

Tokenized checkout — grant-token lifecycle, create and execute payment, query-verify — behind Sarwar's `PaymentGateway` protocol, with sandbox and production configuration and signature tests against recorded fixtures.

*If not yet landed:* billing runs on the mock gateway.

### Automated verification

The Playwright E2E suite — creator, brand, admin and paywall journeys at 375×812 under 4G throttling and at 1440×900 — wired into CI as its own job; `@axe-core/playwright` assertions across all routes plus the explicit Bengali-rendering check; `k6` load scripts for the search, pitch and chat paths and Lighthouse CI for FCP, measured against the PRD §9 targets.

*If not yet landed:* flows are covered by the backend integration suite and manual walkthroughs, with no automated UI regression net. More importantly, the PRD §9 numbers stay unverified — which must then be stated plainly in the go-live verdict rather than assumed, since the free instance is unlikely to reach all of them.

---

## Sequencing notes

1. **A0 is a hard gate for everyone.** No other phase can be verified until the test harness, CI and the four protocols exist, so it runs first and alone.
2. **A1 unblocks all three teammates at once.** Migration `002` creates `user_blocks`, `shortlists`, `disputes` and `analytics_events`, so Akash, Kalpona and Rawfun all have schema to build against from the moment it lands — they are not waiting on Sarwar's later phases.
3. **Every teammate module is reachable through a protocol or a new router**, never by editing a file Sarwar owns. That keeps merge conflicts near zero and lets all four tracks run genuinely in parallel.
4. **The three real gateway adapters are deliberately off the critical path.** `MockSandboxGateway` proves the billing engine correct, so the adapters can land whenever sandbox credentials arrive — which may require a trade licence and is outside the team's control.
5. **Kalpona and Rawfun's verification work is strongest after B2 and B3 exist**, since both audit real screens. Neither blocks function.
6. **Every pull request, regardless of author,** carries its docs update: an entry in [sarwar_logs.md](sarwar_logs.md), any ADR change in [ARCHITECTURE.md](ARCHITECTURE.md), PRD/TRD deltas, and `README.md` if commands changed.

---

*Team A · BrandKotha · 4 December 2026*
