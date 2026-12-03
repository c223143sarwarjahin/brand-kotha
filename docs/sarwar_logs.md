# Contributor Engineering Log — Sarwar Jahin

**Role:** Backend Core, Security Architecture & DevOps CI/CD (Team A)  
**Git Author:** `SARWAR JAHIN <c223143.sarwar.jahin@gmail.com>`  
**Repository:** `brand-kotha`

> This log records dated engineering milestones, commits, architectural updates, and verification work completed by Sarwar Jahin so every contributor's progress is preserved transparently in `docs/`.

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
