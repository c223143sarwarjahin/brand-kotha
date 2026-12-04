# BrandKotha — Architecture & Monorepo Engineering Guide

**Version:** 2.0 (Production Engineering Baseline)  
**Authors:** Team A (Kalpona Koly, Mahir Tajuar Akash, Rawfun Shovon, Sarwar Jahin)  
**Target Domain:** `brandkotha.com`

---

## 1. Monorepo Architecture Overview

BrandKotha is organized as a decoupled, polyglot monorepo using **Turborepo** and **pnpm workspaces** for TypeScript/Node.js, with native virtual environments for the Python FastAPI backend.

```text
brand-kotha/
├── apps/
│   ├── api/                 # Python 3.12+ FastAPI Modular Monolith
│   └── web/                 # Next.js 15 (App Router, Tailwind CSS, TypeScript)
├── packages/
│   └── api-client/          # Auto-generated typed TypeScript SDK (@brandkotha/api-client)
├── docker/                  # Local PostgreSQL 16, Redis 7, LocalStack S3 & Mailpit container configs
├── docs/                    # PRD, TRD v2.0, UI/UX Prototype, Screenshots & Logs
│   ├── BrandKotha_PRD_and_TRD_v2.md
│   ├── BrandKotha_PRD_and_TRD_v2.pdf
│   ├── ARCHITECTURE.md
│   ├── brandkotha_bangladesh_s_1_brand_creator_collaboration_marketplace_ui_ux_prototype.html
│   ├── screenshots/         # 60 verified captures (30 Desktop 1440x900 + 30 Mobile 375x812)
│   └── sarwar_logs.md       # Contributor engineering log (Sarwar Jahin)
├── scripts/                 # Bootstrap & code generation scripts
├── Makefile                 # Standard developer command interface
└── turbo.json               # Monorepo build pipeline & dependency graph
```

---

## 2. Architectural Decision Records (ADRs)

### ADR 001: Modular Monolith vs. Microservices
* **Decision:** Implement a Clean Layered Modular Monolith with FastAPI.
* **Context:** Over-distributing into microservices adds distributed transaction complexity, network serialization latency, and deployment friction that harms fast MVP iteration in Bangladesh.
* **Consequence:** Clean domain boundaries (`auth`, `profiles`, `campaigns`, `pitches`, `chat`, `reviews`, `billing`, `admin`) exist as in-memory Python packages with zero network overhead. **Amendment (ADR 009):** background work runs via FastAPI `BackgroundTasks` and a cron-driven admin endpoint, not Celery — Render's free tier has no background workers at all, and nothing in a `charge_enabled=False` trial needs a broker. Celery returns with monetization.

### ADR 002: Single Source of Truth for API Contracts
* **Decision:** FastAPI Pydantic v2 models define all API requests, responses, and error shapes.
* **Context:** Manually synchronizing TypeScript interfaces with Python data schemas causes runtime bugs and schema drift.
* **Consequence:** The frontend consumes `@brandkotha/api-client` generated directly from `/openapi.json`. When a backend model updates, running `make codegen` automatically updates the frontend types.

### ADR 003: Deterministic 100-Point Match Score Formula
* **Decision:** Implement an explainable, deterministic scoring algorithm rather than a black-box AI model:
  $$\text{Total Score} = \text{Niche Alignment (50)} + \text{Platform Alignment (25)} + \text{Budget Fit (25)}$$
* **Context:** SME brands and creators in Bangladesh need clear, explainable reasons why a creator matches a campaign brief.
* **Rules:**
  * **Niche (50 pts):** $+50$ if creator niche equals campaign category; $0$ otherwise.
  * **Platform (25 pts):** $+25$ if creator primary platform equals campaign platform; $0$ otherwise.
  * **Budget & Rate (25 pts):** $+25$ if `creator.rate <= campaign.budget`. If creator rate exceeds budget by $\le 20\%$, awards $+12$ (negotiable fit); otherwise $0$.

### ADR 004: Server-Side Monetization Switch (`charge_enabled`)
* **Decision:** Build complete payment flows (bKash Tokenized Checkout, SSLCommerz, aamarPay) behind a server-side boolean flag (`charge_enabled`).
* **Context:** BrandKotha runs 100% free during closed and open trial cohorts to build marketplace liquidity and network effects in Dhaka and Chattogram.
* **Consequence:** Switching to monetization requires zero code changes or database migrations—an admin simply toggles the setting in the Owner Screen.

### ADR 005: Review Eligibility Gated on Approved Deliverable (supersedes PRD §8.3 as written)
* **Decision:** A 1–5★ review is accepted only when the collaboration's `deliverable_status == 'APPROVED'`, with a fallback unlock at `status == 'ACCEPTED'` + N days so an unresponsive counterparty cannot block a legitimate review indefinitely.
* **Context:** PRD §8.3 as originally written gates reviews on `application.status == 'ACCEPTED'` alone. That lets a brand post 1★ before any work exists, and lets a creator and a friendly brand manufacture a 5★ history in under a minute with no deliverable and no payment. PRD §2.2 sells BrandKotha against informal Facebook/DM channels on exactly one axis — verified, collaboration-gated reputation — so an acceptance-only gate makes the platform's central trust claim unenforceable.
* **Consequence:** The `applications.deliverable_status` column (migration `002`) becomes load-bearing for the reviews module, not just the Phase 1.1 deliverables tracker. PRD §8.3 is amended. Aggregate recomputation is shared with the admin hide-review path (one SQL statement, no read-modify-write).

### ADR 006: Canonical Per-Pair Conversations with a Deal Switcher
* **Decision:** Keep one canonical conversation per user pair (`CHECK (user_one_id < user_two_id)`, `UNIQUE(user_one_id, user_two_id)`) and surface campaign context through a deal/campaign switcher in the chat header rather than per-deal threads.
* **Context:** The UI/UX v2.0 chat screens show a campaign context header, which a pair-canonical thread cannot resolve once the same brand and creator complete two deals — the marketplace's success case. The alternative (`conversations.application_id`, one thread per accepted pitch) would change the unique constraint, the accept-pitch upsert, and two screens.
* **Consequence:** No schema change; conversation history stays continuous across repeat collaborations, which is the relationship the marketplace wants to encourage. The chat header resolves the active deal client-side from the pair's accepted applications. Dispute transcripts are scoped by time range rather than by thread.

### ADR 007: Separate `brand_profiles` Table
* **Decision:** Brands get their own `brand_profiles` table rather than sharing `profiles` with creators.
* **Context:** `profiles` declares `handle`, `niche`, `platform`, `followers_count` and `rate_or_budget_bdt` as NOT NULL. A brand has no primary platform and no follower count, so brand registration would have to write placeholder values into creator-shaped columns — and the brand fields PRD §7.2 actually requires (industry category, website/social URL, typical campaign budget range, past campaign showcase) have no columns at all.
* **Consequence:** Migration `002` adds `brand_profiles`; the NOT NULL guarantees on `profiles` stay honest for creators, and placeholder data stops leaking into discovery queries and admin screens. Costs one join on brand-facing reads, which is irrelevant at the planned scale, plus a repository split in the profiles module.

### ADR 008: Argon2id Cost Parameters Are Environment-Scoped (amends TRD §4)
* **Decision:** Argon2id runs at OWASP-minimum parameters — **19 MiB memory, 2 iterations, parallelism 1** — on trial-grade hardware, and at TRD §4's 64 MiB / 3 / 4 only where the instance can carry it. Parameters are configuration, and the cost factor is stored alongside the hash so existing passwords rehash transparently on next login.
* **Context:** TRD §4 fixes 64 MiB / t=3 / p=4. On the trial host (Render free: 512 MB RAM, 0.1 CPU) each login allocates 64 MiB across four lanes, so a handful of concurrent logins exhausts memory or stalls the event loop. Hard-coding server-grade parameters into a 512 MB instance converts the login endpoint into a denial-of-service vector against ourselves.
* **Consequence:** `pwdlib`'s Argon2 hasher is constructed from settings, not constants. Raising the cost later requires no migration and no password resets. The deployed values are recorded in `DEPLOY_RUNBOOK.md` per environment, and the verification test asserts the hash's embedded cost factor matches the configured one.

### ADR 009: Deployment Topology and the Deferral of Celery to R1.1
* **Decision:** R1.0 deploys as **FastAPI on Render (free web service) + Next.js on Cloudflare Workers/Pages + PostgreSQL on Neon + Redis on Render Key Value + media on Cloudflare R2 + email via Resend/Brevo**, all behind Cloudflare DNS/TLS/WAF. **Celery, Celery Beat, the `failed_jobs` dead-letter table, and Web Push are deferred to R1.1.** Email is sent with FastAPI `BackgroundTasks`, EXIF stripping runs synchronously on upload, and nightly expiry work is driven by a free external cron calling an authenticated, idempotent `POST /api/v1/admin/jobs/run-scheduled`.
* **Context:** Oracle Cloud Always Free was unavailable at signup. Vercel is excluded because its Hobby plan has been restricted to non-commercial personal use since September 2026 and BrandKotha monetizes; Cloudflare's free plan carries no commercial-use restriction. Render's free tier offers **no background workers at all** (paid compute only) and 750 instance-hours per workspace — enough for exactly one always-warm service. Nothing in a `charge_enabled = False` trial actually needs a broker: there are no payments to reconcile, no memberships to expire, and uploads are capped at 5–15 MB. Managed free Redis was rejected as a broker on separate grounds — Upstash's Pub/Sub is HTTP-based and unsuited to persistent `SUBSCRIBE`, and Celery's broker polling would exhaust its 500K-commands/month quota within days.
* **Consequence:** Two always-on processes collapse to one, and roughly a third of the original Phase 6 disappears, so R1.0 ships sooner. The Redis Pub/Sub chat fan-out is still built per TRD §2.1 and must be tested with two local Uvicorn workers, because it is what makes horizontal scaling possible — but it is not load-bearing at a single instance. Three constraints are accepted and documented verbatim in `DEPLOY_RUNBOOK.md`: free-tier spin-down (mitigated by a 10-minute warm-ping plus client reconnect), Render Key Value's 25 MB non-persisted store (so `users.status` in PostgreSQL is authoritative for suspension and the Redis key is only a fast path), and the 512 MB / 0.1 CPU envelope (see ADR 008). Celery returns with monetization at PRD Stage 4, alongside either Render paid compute (~৳2,500/mo) or a VPS (~৳500/mo).

---

## 3. Database Schema Dictionary (PostgreSQL 16)

Primary keys utilize time-ordered **UUIDv7** for indexing locality and zero ID-guessing vulnerabilities. All monetary currencies are stored as integer Bangladeshi Taka (`INT` in BDT).

| Entity | Primary Key | Key Foreign Keys & Indexes | Core Invariants & Rules |
| :--- | :--- | :--- | :--- |
| `users` | `id` (UUID PK) | Index: `(role, status)` | `UNIQUE(email)`, `UNIQUE(phone)`. Argon2id password hashes. |
| `profiles` | `id` (UUID PK) | FK $\rightarrow$ `users.id` (1:1 cascade) | `UNIQUE(handle)`. Composite index on `(niche, platform, rate, followers)`. |
| `campaigns` | `id` (UUID PK) | FK $\rightarrow$ `users.id` (`brand_id`) | Composite search index on `(status, category, platform, budget)`. |
| `applications` | `id` (UUID PK) | FK $\rightarrow$ `campaigns.id`, FK $\rightarrow$ `users.id` | **Single-Pitch Invariant:** `UNIQUE(campaign_id, creator_id)`. |
| `conversations`| `id` (UUID PK) | FK $\rightarrow$ `users.id` (`user_one_id`, `user_two_id`) | **Canonical Pair Invariant:** `CHECK(user_one_id < user_two_id)` & `UNIQUE(user_one_id, user_two_id)`. |
| `messages` | `id` (UUID PK) | FK $\rightarrow$ `conversations.id`, FK $\rightarrow$ `users.id` | Partial Index: `WHERE read_at IS NULL` for instant unread badge counts. |
| `reviews` | `id` (UUID PK) | FK $\rightarrow$ `applications.id` | **1 Review Per Side:** `UNIQUE(application_id, from_user_id)`. Gated on an `APPROVED` deliverable (ADR 005). |
| `payments` | `id` (UUID PK) | FK $\rightarrow$ `users.id` | `UNIQUE(gateway_provider, gateway_trx_id)`, `UNIQUE(idempotency_key)`. |
| `platform_settings` | `id` (INT PK) | Singleton constraint: `CHECK(id = 1)` | Stores `charge_enabled`, commission %, lead fee, and tier rates. |
| `audit_logs` | `id` (UUID PK) | Index: `(created_at, actor_id)` | Append-only immutable log for all administrative modifications. |

---

## 4. Real-Time Chat & Concurrency Controls

1. **State Machine Locking:** Transitions from `PENDING` $\rightarrow$ `ACCEPTED` use PostgreSQL `SELECT ... FOR UPDATE` row locks to prevent duplicate acceptance races.
2. **WebSocket Messaging Architecture:**
   * Incoming WebSocket connections at `/api/v1/ws/chat` authenticate via short-lived JWT ticket tokens.
   * Redis 7 Pub/Sub acts as the central fan-out message bus across horizontally scaled Uvicorn workers.
   * Messages are persisted transactionally in PostgreSQL before broadcast to active client connections.

---

## 5. Security & Threat Mitigation

* **BOLA / IDOR:** Repository queries strictly bind `current_user.id` to prevent cross-tenant access.
* **Password Security:** Argon2id (memory cost 64 MiB, 3 iterations, 4 parallelism threads).
* **Payment Webhook Verification:** Server-to-server HMAC-SHA256 signature and `val_id` verification against gateway servers.
* **Rate Limiting:** Redis sliding-window limiters: 5 req/min on registration, 10 req/min on login, 30 pitches/day per creator.

---

## 6. Implementation Status & Upcoming Sprint Roadmap

### Current Status (Baseline Scaffolding Complete)
| Component | Implementation Status | Notes |
| :--- | :--- | :--- |
| **Database Schema** | **Applied & Active** | Alembic migration `001_initial_schema.py` executed on PostgreSQL 16. |
| **Matching Engine** | **Completed & Tested** | Pure Python 50/25/25 scoring engine verified with unit test suite. |
| **Health & Core API** | **Active** | `/api/v1/health/live` and `/ready` endpoints returning HTTP 200. |
| **Web Frontend** | **Scaffolded (Static Mockups)** | Next.js 15 pages render initial UI mockups; align palette/components with the emerald/teal UI/UX v2.0 prototype. |
| **UI/UX Prototype v2.0** | **Completed & Verified** | 30-screen interactive HTML prototype (`docs/`) covering Public, Brand, Creator, and Admin portals + 60 Desktop/Mobile screenshots (`docs/screenshots/`). |
| **Docker Services** | **Operational** | PostgreSQL 16 and Redis 7 healthy in Docker Desktop. |

### Next Sprint Tasks (Full 12-Phase Roadmap: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md))

> ✅ **Plan v3.0 is current.** The roadmap was rewritten after the senior review in [IMPLEMENTATION_PLAN_REVIEW.md](IMPLEMENTATION_PLAN_REVIEW.md) (6 blockers / 12 high / 18 medium). All four blocking decisions are now recorded as ADR 005–009 above. The serial 12-phase sequence has been replaced by parallel backend (A0–A8) and frontend (B0–B4) tracks plus a staging phase, and Celery/Web Push are explicitly deferred to R1.1. The summary below is superseded by [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) §4.
1. **Phase 0–1 (Tooling & Schema Migration `002`):** Upgrade `/health/ready`, switch to true UUIDv7 (`uuid6`), add LocalStack S3/Mailpit to Docker, and apply `002_prototype_alignment` (`deadline`, `dos`, `donts`, `references`, `screening_question`, `city`, `proof_url`, `disputes`, `failed_jobs`, `user_blocks`, `shortlists`, `notifications`, `analytics_events`).
2. **Phase 2–5 (Core Marketplace APIs):** Implement `auth` (Argon2id + rotating Redis-backed refresh tokens + paywall guard), `profiles` + `media` (EXIF-stripped presigned uploads), `campaigns` + `pitches` (`SELECT ... FOR UPDATE`), `collaborations`, `reviews`, and `moderation`.
3. **Phase 6–8 (Realtime, Billing & Admin):** Implement `/api/v1/ws/chat` (Redis Pub/Sub), Celery workers/Beat, feature-flagged BD billing adapters (`SSLCommerz`, `bKash`, `aamarPay`, `MockSandbox`), Admin endpoints, and `make codegen`.
4. **Phase 9–12 (UI/UX v2.0 Port & Go-Live):** Port all 30 emerald/teal screens into Next.js 15 (`apps/web`) with TanStack Query v5, verify 375px/1440px parity against `docs/screenshots/`, wire GitHub Actions CI/CD, and complete security/ops sign-off.
