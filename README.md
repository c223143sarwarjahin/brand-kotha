# 🇧🇩 BrandKotha — Creator & Brand Freelancing Marketplace

[![Turborepo](https://img.shields.io/badge/monorepo-Turborepo-ef4444.svg)](https://turbo.build/)
[![FastAPI](https://img.shields.io/badge/backend-FastAPI-009688.svg)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/database-PostgreSQL_16-336791.svg)](https://www.postgresql.org/)
[![Next.js](https://img.shields.io/badge/frontend-Next.js_15-000000.svg)](https://nextjs.org/)
[![pnpm](https://img.shields.io/badge/package_manager-pnpm-f69220.svg)](https://pnpm.io/)

A dedicated, mobile-first two-sided freelancing and PR collaboration marketplace built specifically for content creators (10K–150K followers) and brands across Bangladesh. Features transparent BDT (৳) pricing, 100-point deterministic match scoring, real-time WebSocket chat, verified mutual reviews, and a feature-flagged monetization engine.

---

## 📌 Current Project Status

> **Note for Developers & Teammates:**  
> The project is executing [IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) v3.0 — parallel backend (A0–A8) and frontend (B0–B4) tracks. Current state:
> * **Sarwar Jahin's entire critical-path scope (backend A0–A8, frontend B0–B4) is complete and live-verified against the real local stack** — not against mocks. Backend: full `/auth`, `/profiles`, `/campaigns`, `/pitches` (incl. the brand-wide aggregate `GET /pitches`), `/reviews`, `/chat` (REST + ticketed WebSocket), `/billing`, and `/admin` modules, 158 passing tests, clean `ruff`/`mypy`/`bandit`/`pip-audit`. Frontend: the full creator portal, brand portal, and admin portal, plus auth/onboarding — 33 routes, clean `tsc`/`next build` — each screen built and manually verified against its prototype screenshot (`docs/screenshots/`) with a real seeded account and the real Postgres/Redis stack, including the three-screen admin approval/suspend/verify flows and the brand campaign-brief-to-live-listing round trip.
> * **Explicitly out of scope here (per [WORK_ALLOCATION.md](docs/WORK_ALLOCATION.md)):** Akash's discovery/media/moderation screens, Kalpona's shortlists/analytics/notifications/scheduled-jobs/audit-viewer, Rawfun's 3 real payment-gateway adapters, legal pages, and landing-copy polish — all left exactly on their documented graceful-degradation fallback (`MockSandboxGateway`, console email, etc.), with no dead nav links added for screens that don't exist yet.
> * **Phase C (cloud deployment) and the external parts of D are not yet executed** — provisioning Render/Neon/Cloudflare/R2/Resend needs real third-party accounts, which is a deliberate stop point for direct sign-off rather than something done unilaterally.
> * Phase-by-phase ownership and sequencing: [WORK_ALLOCATION.md](docs/WORK_ALLOCATION.md). Dated engineering history: [sarwar_logs.md](docs/sarwar_logs.md).

---

## 👥 Engineering Team (Team A)

Full phase-level ownership (what each person owns end to end, and what the product does if a piece hasn't landed yet) is in **[WORK_ALLOCATION.md](docs/WORK_ALLOCATION.md)**.

| Name | Role / Focus Area |
| :--- | :--- |
| **Sarwar Jahin** | Owns the complete critical path: foundation, schema, auth, the marketplace loop, chat, billing core, admin core, design system, and deployment |
| **Mahir Tajuar Akash** | `media`, `discovery`, `shortlists`, `moderation` modules end to end; SSLCommerz + aamarPay gateway adapters |
| **Kalpona Koly** | `analytics` module, seed data & test factories, landing content, 30-screen parity audit, legal pages |
| **Rawfun Shovon** | `notifications` module, scheduled jobs, `audit` viewer, bKash gateway adapter, Playwright/accessibility/load testing |

---

## 🏗️ Monorepo Architecture

```text
brand-kotha/
├── apps/
│   ├── api/                 # Python 3.12+ FastAPI Modular Monolith
│   └── web/                 # Next.js 15 (App Router, Tailwind CSS, Zustand)
├── packages/
│   └── api-client/          # Auto-generated TypeScript API SDK (@brandkotha/api-client)
├── docker/                  # Docker Compose (PostgreSQL 16, Redis 7, LocalStack S3, Mailpit, Dev Containers)
├── docs/                    # Official PRD, TRD v2.0, UI/UX Prototype, Screenshots & Logs
│   ├── BrandKotha_PRD_and_TRD_v2.md
│   ├── BrandKotha_PRD_and_TRD_v2.pdf
│   ├── ARCHITECTURE.md
│   ├── brandkotha_bangladesh_s_1_brand_creator_collaboration_marketplace_ui_ux_prototype.html
│   ├── screenshots/         # 30 Desktop (1440x900) + 30 Mobile (375x812) screenshots
│   └── sarwar_logs.md       # Contributor work log (Sarwar Jahin)
├── scripts/                 # Bootstrap & Client Generation Scripts
│   ├── setup.sh
│   └── generate-client.sh
├── Makefile                 # 1-command developer automation
├── turbo.json               # Monorepo build pipeline & dependency graph
└── pnpm-workspace.yaml      # pnpm workspace definition
```

---

## ⚡ Prerequisites

Before running the project, ensure you have:

* **Node.js 20+** and **pnpm 9+** (Globally installed):
  ```bash
  node -v   # Should be >= 20.0.0
  npm install -g pnpm
  pnpm -v   # Verified: 12.x
  ```
* **[`uv`](https://docs.astral.sh/uv/)** (For local backend development — manages its own pinned Python 3.12, no system Python version to worry about):
  ```bash
  uv --version
  ```
* **Docker & Docker Compose** *(Optional — only needed if using Docker options)*:
  * [Install Docker Desktop](https://docs.docker.com/get-docker/)

---

## 🚀 Running the Project (Choose Option A, B, or C)

You can run BrandKotha in three different ways depending on your preferred workflow:

```mermaid
flowchart TD
    A["Choose Run Mode"] --> B["Option A: Full Docker<br/>(Everything in Containers)"]
    A --> C["Option B: Local Hybrid (Recommended)<br/>(DB & Redis in Docker, Apps Native)"]
    A --> D["Option C: 100% Native without Docker<br/>(Local Postgres & Redis Services)"]
```

---

### Option A: Complete Docker Setup (Easiest — Everything in Docker)

Run this if you don't want to install Python packages locally or manage databases:

```bash
# 1. Copy environment variables
cp .env.example .env

# 2. Build and launch all containers (Postgres 16, Redis 7, FastAPI, Next.js)
make docker-up
```

* **Frontend Web App:** [http://localhost:3000](http://localhost:3000)
* **Backend API Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)
* **Admin Dashboard:** [http://localhost:3000/admin](http://localhost:3000/admin)
* **Stop containers:** `make docker-down`

---

### Option B: Local Hybrid Setup (Recommended — Fastest Hot-Reload DX)

Run this to have PostgreSQL 16 and Redis 7 managed effortlessly by Docker, while running the FastAPI backend and Next.js frontend directly on your host machine for instantaneous hot-reloading:

```bash
# 1. Setup environment & install packages
cp .env.example .env
pnpm install

# 2. Install Python 3.12 (isolated, via uv) & sync backend dependencies
#    from the committed lockfile — reproduces the exact environment.
cd apps/api && uv python install 3.12 && uv sync --frozen && cd ../..

# 3. Start PostgreSQL 16, Redis 7, LocalStack S3 & Mailpit in Docker
docker compose -f docker/docker-compose.yml up -d postgres redis localstack mailpit

# 4. Apply database migrations to PostgreSQL
cd apps/api && uv run alembic upgrade head && cd ../..

# 5. Run the apps locally
# Terminal 1 (Backend API):
make api-dev

# Terminal 2 (Frontend Web):
make web-dev
```

---

### Option C: 100% Native Setup (Completely WITHOUT Docker)

If you do not have Docker installed, you can run everything natively using local system services:

#### 1. Install & Start PostgreSQL 16 & Redis on Your OS:
* **Ubuntu / Debian:**
  ```bash
  sudo apt update
  sudo apt install -y postgresql postgresql-contrib redis-server
  sudo systemctl start postgresql redis-server
  ```
* **macOS (Homebrew):**
  ```bash
  brew install postgresql@16 redis
  brew services start postgresql@16
  brew services start redis
  ```

#### 2. Create the Database & User:
Access the PostgreSQL shell (`sudo -u postgres psql`):
```sql
CREATE USER brandkotha_user WITH PASSWORD 'brandkotha_secret_password';
CREATE DATABASE brandkotha_db OWNER brandkotha_user;
\c brandkotha_db
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";
GRANT ALL PRIVILEGES ON DATABASE brandkotha_db TO brandkotha_user;
\q
```

#### 3. Setup Python Backend Environment:
```bash
# uv installs and pins its own Python 3.12 — no system Python version to manage
cd apps/api
uv python install 3.12
uv sync --frozen

# Run initial Alembic migrations against local Postgres
uv run alembic upgrade head
cd ../..
```

#### 4. Setup Frontend Workspace:
```bash
pnpm install
```

#### 5. Launch the Applications:
* **Start FastAPI Backend (Terminal 1):**
  ```bash
  make api-dev
  # Or: cd apps/api && uv run uvicorn app.main:app --reload --port 8000
  ```
* **Start Next.js Frontend (Terminal 2):**
  ```bash
  make web-dev
  # Or: pnpm --filter @brandkotha/web dev
  ```

---

## 🛠️ Developer Command Reference (`make`)

| Command | Action |
| :--- | :--- |
| `make dev` | Start DB & Redis in Docker + run FastAPI & Next.js locally |
| `make docker-up` | Run complete stack (DB, Redis, API, Web) inside Docker |
| `make docker-down` | Stop and remove running Docker containers |
| `make docker-logs` | Follow real-time logs from Docker services |
| `make api-dev` | Start only the FastAPI backend standalone (`http://localhost:8000`) |
| `make web-dev` | Start only the Next.js frontend standalone (`http://localhost:3000`) |
| `make test` | Run backend Pytest unit tests and frontend typechecks |
| `make lint` | Run Ruff (check + format) and mypy (Python), and ESLint (Next.js) |
| `make security` | Run `bandit` (static security scan) and `pip-audit` (dependency CVEs) |
| `make db-migrate` | Apply latest Alembic database migrations |
| `make db-makemigrations` | Auto-generate a new Alembic migration based on model changes |
| `make codegen` | Export FastAPI `/openapi.json` and regenerate TypeScript API client |
| `make clean` | Remove temporary cache files, build outputs, and `.pyc` files |

---

## 🔑 Key Architectural Concepts

### 1. Deterministic 100-Point Match Score
Located in [`apps/api/app/modules/matching/engine.py`](apps/api/app/modules/matching/engine.py):
* **Niche Alignment (50 Points):** $+50$ if creator niche matches campaign category; $0$ otherwise.
* **Platform Alignment (25 Points):** $+25$ if creator platform matches campaign platform; $0$ otherwise.
* **Budget & Rate Fit (25 Points):** $+25$ if creator rate $\le$ campaign budget; $+12$ if within $20\%$ negotiable threshold; $0$ otherwise.

### 2. Built-in Monetization Switch (`charge_enabled`)
* **The `platform_settings` database singleton is the only source of truth** (ADR 004) — there is deliberately no `CHARGE_ENABLED` env var; the admin settings screen toggles it live, with the change taking effect within one request via a Redis-cached read.
  * `charge_enabled = false` $\rightarrow$ Platform runs 100% free during trial cohorts to build search liquidity in Dhaka & Chattogram.
  * `charge_enabled = true` $\rightarrow$ Activates paywall for creator/brand monthly subscriptions, profile/campaign boosts, and transaction commissions via bKash, SSLCommerz, and aamarPay.

### 3. Dedicated Admin Panel
* Located inside the web app at [`/admin`](http://localhost:3000/admin).
* Protected by layout guards and FastAPI role checks (`Depends(require_role(UserRole.ADMIN))`).
* Allows platform operators to inspect payments, review audit logs, and toggle platform settings without direct database access.

---

## 📚 Project Documentation

* 🗺️ **[Master Production Implementation Plan](docs/IMPLEMENTATION_PLAN.md)**: 12-phase step-by-step execution roadmap, free/OSS stack selections, exit gates, and Team A ownership.
* 🔍 **[Implementation Plan Engineering Review](docs/IMPLEMENTATION_PLAN_REVIEW.md)**: Senior review of the roadmap — blockers, design rework, re-sequenced parallel tracks, and the open decisions that gate Phase 0.
* 🧑‍💻 **[Team A Work Allocation](docs/WORK_ALLOCATION.md)**: Who owns which phase, and what the product still does if an additive track has not landed yet.
* 📖 **[Comprehensive PRD & TRD v2.0](docs/BrandKotha_PRD_and_TRD_v2.md)**: Full requirements, personas, workflows, database schema dictionary, and launch criteria.
* 🏛️ **[Architecture & ADR Guide](docs/ARCHITECTURE.md)**: Layer boundaries, WebSocket real-time messaging, and design decisions.
* 🎨 **[Interactive UI/UX v2.0 Prototype](docs/brandkotha_bangladesh_s_1_brand_creator_collaboration_marketplace_ui_ux_prototype.html)**: Complete 30-screen, 4-portal clickable prototype (`Desktop` + `375px Mobile` preview).
* 🖼️ **[Prototype Screenshots](docs/screenshots/)**: Full-page `desktop/` (`1440×900`) and `mobile/` (`375×812`) captures across all 30 screens.
* 📝 **[Contributor Engineering Logs — Sarwar Jahin](docs/sarwar_logs.md)**: Dated engineering & verification log.

---

## 🤝 Contribution Guidelines

1. **Branch Naming:**
   * Feature: `feat/short-description` (e.g., `feat/pitch-workflow`)
   * Bugfix: `fix/short-description` (e.g., `fix/chat-unread-badge`)
2. **Pre-commit Checklist:**
   ```bash
   make lint    # Ensure zero linter errors
   make test    # Ensure all unit tests pass
   ```
3. Open a Pull Request targeting `main`.
