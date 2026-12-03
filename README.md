# Coretas take-home: unified Google & Meta Ads dashboard

[![CI](https://github.com/giorgospetropoulos/coretas-assessment/actions/workflows/ci.yml/badge.svg)](https://github.com/giorgospetropoulos/coretas-assessment/actions/workflows/ci.yml)

A small version of Coretas:

- **Dashboard:** Google Ads and Meta Ads campaigns side by side.
- **Create Campaigns:** turns three inputs into a media plan and creates one campaign on each platform. Creation is mocked.
- **Performance insights:** rules that spot problems in the metrics and suggest an action.

Ad platforms are mocked and there is no OAuth, so the app runs fully locally.

## Contents

- [Quick start](#quick-start)
- [Key decisions at a glance](#key-decisions-at-a-glance)
- [Project structure](#project-structure)
- [Setup and run](#setup-and-run) · [Run with Docker](#run-with-docker) · [Tests and lint](#tests-and-lint) · [Continuous integration](#continuous-integration) · [Environment variables](#environment-variables)
- [Database](#database)
- [What is real and what is mocked](#what-is-real-and-what-is-mocked)
- [Decisions and trade-offs](#decisions-and-trade-offs)
- [How source data is normalized](#how-source-data-is-normalized)
- [API](#api): [`GET /api/campaigns`](#get-apicampaigns) · [`GET /api/insights`](#get-apiinsights) · [`POST /api/plans`](#post-apiplans) · [`POST /api/campaigns`](#post-apicampaigns)
- [Frontend](#frontend): [Dashboard](#dashboard) · [Create Campaigns](#create-campaigns)
- [How the dashboard numbers are calculated](#how-the-dashboard-numbers-are-calculated)
- [Performance insights](#performance-insights)
- [Media plan](#media-plan) · [Platform mapping](#platform-mapping) · [Campaign creation (mocked)](#campaign-creation-mocked)
- [Data problems found](#data-problems-found)
- [What I would do with more time](#what-i-would-do-with-more-time)
- [How I used AI tools](#how-i-used-ai-tools)

## Quick start

**With Docker** (only Docker with Compose needed):

```bash
docker compose up --build
```

Open **http://localhost:8080** (API docs: http://localhost:8000/docs). See [Run with Docker](#run-with-docker).

**Without Docker** (needs Python 3.11+ with [uv](https://docs.astral.sh/uv/getting-started/installation/), and Node.js 26 LTS). Run each part in its own terminal:

```bash
# Terminal 1: backend API on http://localhost:8000
cd backend && uv sync && cp .env.example .env && uv run uvicorn app.main:app --reload

# Terminal 2: frontend on http://localhost:5173
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173**. Details are in [Setup and run](#setup-and-run).

**Seeing the data:** the provided data covers 2026‑11‑16 to 2026‑11‑29. The dashboard opens on the last 7 days of data (23–29 Nov); pick another range to see the rest.

## Key decisions at a glance

Each point is explained further down; the link goes to the details.

| Area | Decision |
|---|---|
| **Backend structure** | Layers `http → domain → repositories / integrations`. Business logic is plain Python, tested without a server or database. [Details](#project-structure) |
| **Unified schema** | Kept exactly as the brief defines it: one table, one row per campaign per day. The database is wiped and re-seeded from the data files on every start. [Details](#database) |
| **Money** | Always integer cents inside the app; decimal amounts only at the API boundary. No float rounding errors in totals. [Details](#decisions-and-trade-offs) |
| **Clicks and CTR** | Meta clicks are `inline_link_clicks` (comparable to Google clicks). CTR is computed by us as clicks / impressions, never taken from the source. [Details](#decisions-and-trade-offs) |
| **Missing values** | `conversion_value` is `null` when a platform doesn't report it (Meta leads), not 0. The dashboard then shows conversions, and the totals row sums money only. [Details](#how-the-dashboard-numbers-are-calculated) |
| **Currency** | Campaigns keep their own currency. Reports are in EUR or USD, converted per day at the ECB rate (Frankfurter API, no key), with a fixed fallback rate offline. [Details](#decisions-and-trade-offs) |
| **Default date range** | The last 7 days of data, found by querying the database, not hardcoded. [Details](#decisions-and-trade-offs) |
| **Insights** | The brief's low-CTR rule, plus a per-campaign low-value rule instead of the brief's platform-efficiency example. [Details](#performance-insights) |
| **Media plan** | Rules and templates, no LLM, so it runs without an API key. The budget split is adjustable (default Sales 60/40, Leads 50/50) and every plan is validated, again after editing. [Details](#media-plan) |
| **Campaign creation** | One mapper per platform builds the real request body; only the API call is mocked. One platform failing never blocks the other, and a failure can be simulated per request. [Details](#campaign-creation-mocked) |
| **Configuration** | Every setting is required in `.env`; there are no hidden defaults in code. [Details](#environment-variables) |

## Project structure

```
coretas-assessment/
├── data/                         # provided source files, committed unchanged
│   ├── google_ads_campaigns.json
│   └── meta_ads_insights.csv
├── frontend/                     # React + TypeScript (Vite), antd, TanStack Query
│   ├── package.json              # scripts: dev, build, lint, test
│   ├── vite.config.ts            # dev server (proxies /api to the backend) + Vitest config
│   └── src/
│       ├── main.tsx              # providers: TanStack Query, antd theme
│       ├── App.tsx               # page layout
│       └── test/setup.ts         # test setup (jest-dom matchers, browser API stubs)
└── backend/
    ├── pyproject.toml            # dependencies + pytest/ruff config (managed by uv)
    ├── uv.lock                   # exact locked versions
    ├── .env.example              # every setting, documented
    ├── app/
    │   ├── main.py               # FastAPI app factory; startup work runs in `lifespan`
    │   ├── config.py             # settings from .env
    │   ├── http/                 # HTTP layer
    │   │   └── routes/
    │   ├── domain/               # business logic
    │   │   └── services/
    │   ├── repositories/         # database access
    │   └── integrations/         # external HTTP services
    └── tests/
```

The backend is split into layers. Dependencies only point downwards: `http → domain → repositories / integrations`.

| Layer | Responsible for | Never does |
|---|---|---|
| `http` | Routes, request parsing and shape validation (types, enums, ranges), status codes, turning domain errors into HTTP errors | Business rules, calculations, SQL |
| `domain/services` | All logic: normalization, reporting, planning, platform mapping, mocked creation, insights | Import FastAPI, write SQL, know about status codes |
| `repositories` | Database operations only (insert, select), returning plain data | Make decisions or apply business rules |
| `integrations` | Calls to external services (e.g. FX rates) | Business rules, database access |

## Setup and run

Requirements:
- **Python 3.11+** and [uv](https://docs.astral.sh/uv/getting-started/installation/). uv can also install Python 3.11 itself if it's missing.
- **Node.js 26 LTS** with npm. `frontend/.nvmrc` pins it, so with [nvm](https://github.com/nvm-sh/nvm): `cd frontend && nvm use`.

Run the backend and the frontend in two terminals.

**Terminal 1: backend API** (http://localhost:8000)

```bash
cd backend
uv sync                       # install dependencies (creates backend/.venv)
cp .env.example .env          # local config, required: there are no defaults in code
                              # Windows (cmd): copy .env.example .env
uv run uvicorn app.main:app --reload
```

**Terminal 2: frontend** (http://localhost:5173)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**. The frontend's dev server forwards every `/api/...` request to the backend on port 8000, so the backend must be running.

- Health check: http://localhost:8000/api/health → `{"status": "ok"}`
- Interactive API docs: http://localhost:8000/docs

### What happens on startup

1. The SQLite database (`DATABASE_PATH`) is **wiped**: all tables are dropped and recreated.
2. Both files in `DATA_DIR` are read, normalized into the unified schema and stored ([seed_service.py](backend/app/domain/services/seed_service.py)).
3. A summary and every data issue are logged.
4. USD/EUR exchange rates are loaded into memory, from the first day of data up to today ([fx_service.py](backend/app/domain/services/fx_service.py)).

```
INFO app.domain.services.seed_service: Seeded 280 rows (google: 140, meta: 140); 2 data issue(s)
INFO app.domain.services.seed_service: Data issue [google/duplicate_row] results[24]: dropped exact duplicate of campaign 21458730012 on 2026-11-25
INFO app.domain.services.seed_service: Data issue [meta/summary_row] line 142: dropped 'Total' row with no campaign_id (a totals row, not campaign data)
INFO app.domain.services.fx_service: FX rates loaded from ECB: 17 days (2026-11-16..2026-12-02)
```

Without internet access, the last line is instead a warning that the fixed fallback rate is used.

If a data file is missing, startup stops with an error naming the path. Restarting the server always gives the same 280 rows. With `--reload`, saving a file restarts the server, so the database is re-seeded each time.

## Run with Docker

```bash
docker compose up --build      # build both images and start; add -d to run in the background
docker compose down            # stop and remove the containers
```

- **App:** http://localhost:8080
- **API and its docs:** http://localhost:8000/docs

[compose.yaml](compose.yaml) runs two containers:

```
browser ──► :8080  frontend (nginx)
                   ├── /          built React app (static files)
                   └── /api/...  ──► backend (FastAPI, :8000) ──► SQLite inside the container
                                                       └──► ECB rates (Frankfurter API, internet)
```

- **Start order:** the backend has a health check (`/api/health`), and the frontend starts once the backend is healthy. On start the backend seeds the database and loads the exchange rates, as in local development; `docker compose logs backend` shows it.
- **Configuration with zero setup:** the backend reads [backend/.env.example](backend/.env.example) as its defaults, then `backend/.env` **if it exists**, which overrides them. For example, `SIMULATE_FAILURE=meta` in `backend/.env` makes every Meta creation fail. Run `docker compose up` again after changing it. The paths inside the container (`DATA_DIR`, `DATABASE_PATH`) are set by Compose.
- **Ports:** if 8080 or 8000 are taken (e.g. by the local dev backend on 8000), choose others: `APP_PORT=8090 API_PORT=8091 docker compose up --build`.
- **After code changes,** rebuild with `--build`. Created campaigns are lost when the backend container restarts, as in local development, because the database is re-seeded.
- **Exchange rates** need internet access from the container. Without it, the backend uses `FX_FALLBACK_USD_EUR` and the dashboard shows a "fixed FX rate" tag.
- **"Today"** (the date of created campaigns) is the container's date, which is UTC.
- **Troubleshooting:** Compose builds images with Docker's `buildx` plugin. If `docker compose up --build` fails with `fork/exec …/docker-buildx: no such file or directory`, the plugin is missing or a leftover link points to an old Docker Desktop install. Reinstall it (e.g. `docker-buildx-plugin`), or remove the broken link from `/usr/local/lib/docker/cli-plugins/`.

### Images

- **Backend** ([backend/Dockerfile](backend/Dockerfile)), built from the repository root because it needs `data/`:
  - `python:3.11-slim`, with the same `uv` version as local development.
  - Dependencies are installed with `uv sync --frozen --no-dev`: exactly the versions in `uv.lock`, without test or lint tools, in a cached layer.
  - The **data files are copied into the image**, so it is self-contained.
  - It runs `uvicorn` on port 8000 as a **non-root user**. The SQLite file is created inside the container, in `/app/var`, and re-seeded on every start, so no volume is needed.
  - Settings come from the environment, like local development (see [Environment variables](#environment-variables)). Inside the container, `DATA_DIR=/app/data` and `DATABASE_PATH=/app/var/coretas.db`.

- **Frontend** ([frontend/Dockerfile](frontend/Dockerfile)), built in two stages:
  1. `node:26.14.0-slim` installs the locked packages (`npm ci`) and runs `npm run build`, which includes the TypeScript type check. It uses the glibc-based slim image, not alpine, because Vite, Rolldown and oxlint ship native binaries.
  2. `nginx:1.30.8-alpine` serves the built files. There is no Node in the final image (about 70 MB).

  [frontend/nginx.conf](frontend/nginx.conf):
  - **Proxies `/api/` to the backend container**, the production counterpart of Vite's dev proxy: the browser sees one origin, so the backend needs no CORS. nginx looks the backend up through Docker's DNS when a request arrives, so it starts even before the backend is ready and follows it if it restarts.
  - **Caches `/assets/` for a year.** Vite puts a content hash in their file names, so a new build gets new names.
  - **Serves `index.html` for any other path** (single-page app).

[.dockerignore](.dockerignore) keeps local artefacts (`node_modules`, `.venv`, `dist`, caches, `*.db`, `.env`) out of the images.

## Tests and lint

**Backend**, from `backend/`:

```bash
uv run pytest            # all tests
uv run pytest -v         # list each test
uv run ruff check .      # lint
uv run ruff format .     # format
```

**Frontend**, from `frontend/`:

```bash
npm test                 # all tests (Vitest + React Testing Library, jsdom)
npm run test:watch       # re-run on change
npm run lint             # lint (oxlint)
npm run build            # type check + production build
```

Frontend tests don't need the backend: API calls are mocked.

Tests don't need `.env` or a running server. [tests/conftest.py](backend/tests/conftest.py) sets its own configuration and uses a temporary database, so a test run never touches your local `coretas.db`.

The seed tests ([tests/test_seed.py](backend/tests/test_seed.py)) load the **real data files** and check the result against the source:
- 140 rows per platform
- exactly the two expected data issues
- Meta spend equal to the CSV's own Total row (14,120.19)
- spot checks on the paused campaign, a leads campaign and the USD campaigns

## Continuous integration

[.github/workflows/ci.yml](.github/workflows/ci.yml) runs on **every push and pull request**, as three parallel jobs on GitHub Actions:

| Job | Steps |
|---|---|
| **Backend** | `uv sync --frozen`, `ruff check`, `ruff format --check`, `pytest` |
| **Frontend** | `npm ci`, `npm run lint` (oxlint), `npm run build` (TypeScript type check and production build), `npm test` |
| **Docker images** | `docker compose build`: builds both images as `docker compose up --build` would, so a broken Dockerfile, `nginx.conf` or `compose.yaml` is caught. Nothing is pushed to a registry. |

- **Same versions as local development:** dependencies come from the lock files (`uv.lock`, `package-lock.json`), uv is pinned to the same version, Python from `backend/.python-version`, and Node from `frontend/.nvmrc`. A run that passes locally passes in CI.
- **Results** appear in the repository's **Actions** tab and as ✓ / ✗ next to each commit and pull request. The **CI badge** at the top of this README shows the latest result on `main`.
- **One run per branch:** a newer push cancels a run still going for an older one. The workflow only needs read access to the repository.

## Environment variables

All variables live in `backend/.env`; copy [backend/.env.example](backend/.env.example). **Every variable is required.** The app refuses to start, and names the missing ones, rather than guessing defaults. **Relative paths are resolved from the `backend/` folder**, so commands work no matter which folder they are started from.

| Variable | Example | Meaning |
|---|---|---|
| `DATABASE_PATH` | `coretas.db` | SQLite database file |
| `DATA_DIR` | `../data` | Folder holding the two provided data files |
| `DEFAULT_CURRENCY` | `EUR` | Currency the dashboard reports in when a request doesn't specify one (`EUR` or `USD`) |
| `FX_API_URL` | `https://api.frankfurter.dev/v1` | [Frankfurter](https://frankfurter.dev) API: European Central Bank reference rates, no API key |
| `FX_FALLBACK_USD_EUR` | `0.91` | USD→EUR rate used when the ECB rates can't be fetched at startup. Must be greater than 0; the app won't start otherwise. |
| `SIMULATE_FAILURE` | `none` | Simulate a failed campaign creation: `none`, `google`, `meta` or `both` |
| `LOG_LEVEL` | `INFO` | Python logging level |

## Database

SQLite, with a single table `campaign_daily_metrics`. Each row is one campaign on one day, with exactly the fields of the unified schema.

| Column | Type | Notes |
|---|---|---|
| `platform` | text, **PK** | `google` or `meta` |
| `campaign_id` | text, **PK** | Platform campaign ID (mock ID for campaigns created in the app) |
| `date` | date, **PK** | |
| `campaign_name` | text | Stored per day, so renames are preserved |
| `campaign_type` | text | `pmax`, `search`, `sales` or `leads` |
| `status` | text | `active`, `paused`, `created` or `failed`; stored per day |
| `spend` | integer | **Cents**, in the campaign's own currency |
| `impressions` | integer | |
| `clicks` | integer | |
| `ctr` | real | Ratio (`0.0204` = 2.04%), computed as clicks / impressions |
| `conversions` | real | Can be fractional (Google) |
| `conversion_value` | integer, nullable | **Cents**; `NULL` when the platform doesn't report a value |
| `currency` | text | `EUR` or `USD` |

The primary key `(platform, campaign_id, date)` makes a duplicate day for the same campaign impossible.

## What is real and what is mocked

| Real | Mocked |
|---|---|
| The provided Google Ads and Meta data, loaded into SQLite and normalized | The ad platform APIs: no campaign is really created on Google or Meta |
| Every number on the dashboard and in the insights, computed from that data | The campaign IDs returned on creation (`google-…`, `meta-…`) |
| USD/EUR exchange rates: live ECB rates from the Frankfurter API | Account, page, pixel and lead form IDs, landing URL and image in the request bodies (placeholders) |
| Media plan generation and validation | OAuth and ad account connection (skipped, as the brief allows) |
| The request bodies built for each platform, following each API's structure | Metrics for new campaigns: they stay at zero, as nothing really runs |

## Decisions and trade-offs

- **Layered backend (http / domain / repositories / integrations).** Each layer has one job, so the business logic is plain Python that can be tested without a database or server, and most changes touch a single module.
- **Money is always an integer (cents).** `spend` and `conversion_value` are stored and computed as integer minor units: 36.60 EUR is stored as `3660`.
  - **Why:** floats are binary approximations (`0.1 + 0.2 == 0.30000000000000004`). Summing hundreds of rows, and multiplying by exchange rates, makes those errors grow into totals that are off by a cent. Integer sums are exact.
  - **Where it lives:** [app/domain/money.py](backend/app/domain/money.py) holds the only conversions: `to_cents`, `micros_to_cents` and `cents_to_decimal`.
  - **Where rounding happens:** source values are parsed through `Decimal`, never float arithmetic, so the conversion is exact. A value with more precision than cents is rejected rather than silently rounded. Every provided amount has at most 2 decimals, and Google's `costMicros` is always a multiple of 10,000. Currency conversion rounds once per day.
  - **Where decimals come back:** the brief defines spend as a decimal amount, so cents are converted to and from 2-decimal numbers only in the HTTP request and response models ([app/http/schemas/](backend/app/http/schemas/), shared `Money` type in [money.py](backend/app/http/schemas/money.py)). The field names stay exactly as in the unified schema; only the internal unit differs.
  - `ctr` (a ratio) and `conversions` (Google reports fractional conversions such as `3.42`) are not money and stay as floats.
- **The database is wiped and re-seeded on every startup.** The source files are the single source of truth, and every run starts from a known state. The trade-off is that campaigns created through the app don't survive a restart.
- **All configuration is required.** There are no hidden defaults in code: every value is visible in `.env.example`.
- **SQLAlchemy 2.0 ORM** for the database layer: typed models and queries, with the table defined once in Python. Repositories return plain dataclasses, so the domain never depends on the ORM.
- **uv** for dependency management. One `uv sync` gives the exact locked environment from `uv.lock`.
- **`httpx2` for the test client** (dev only). The installed Starlette version deprecates its `httpx` fallback for `TestClient` and recommends `httpx2`. The app itself uses `httpx` for outgoing calls.
- **Meta clicks are `inline_link_clicks`, not `clicks`.** Meta's `clicks` counts every interaction with the ad: likes, comments, shares, profile clicks and expanding the text. Link clicks (clicks that lead to the advertiser's destination) are the comparable metric to Google's clicks. Using all clicks would roughly double Meta's CTR (1.83% vs 0.95% over the last 7 days of data) and make the platform comparison misleading.
- **CTR is calculated by us, never taken from the source.** CTR = clicks / impressions, stored as a ratio (`0.0204` = 2.04%), and 0 when impressions are 0. Meta's own `ctr` column is ignored: it is a percentage and based on all clicks.
- **Bad source rows are skipped and reported, not fatal.** A record that can't be normalized (unknown campaign type or status, unparsable number or date, money with more precision than cents) is dropped and recorded as a data issue with its location, so one bad row doesn't stop the whole load.
- **Real exchange rates, no API key, held in memory.** USD campaigns keep their own currency in the database. Conversion uses the European Central Bank's daily reference rates from the free [Frankfurter](https://frankfurter.dev) API.
  - **When rates are loaded:** once at startup, for every day from the first day of data up to today, into an in-memory dictionary ([fx_service.py](backend/app/domain/services/fx_service.py)). Requests never call the API.
  - **Per-day conversion:** each day's amount is converted at **that day's** rate before summing, not at today's rate.
  - **Weekends and holidays:** the ECB doesn't publish on these days, so they use the previous working day's rate (the standard convention).
  - **Rounding:** a conversion rounds once, to whole cents (half up), so money stays an integer.
  - **Offline:** if the rates can't be fetched at startup, the app still starts. It uses the fixed `FX_FALLBACK_USD_EUR` for every day and logs a warning saying so.
  - **HTTP lives in its own layer:** [frankfurter_client.py](backend/app/integrations/frankfurter_client.py) in `integrations/`. Tests replace it with a fake and never reach the internet.
- **The default dashboard range is the last 7 days of data**, as the brief asks, not the last 7 days up to today. The end date is not hardcoded: on each request the backend asks the database for the latest day on which any campaign had impressions or spend, and the range is the 7 days ending on it (23–29 Nov for the provided data). Campaigns created from a media plan are dated today with zero metrics, so they don't move the range; they are still listed, since the dashboard lists every campaign. With an empty database the range ends today. Any range can be selected with `start` and `end`.
- **The report currency is chosen per request** (`EUR` or `USD`, defaulting to `DEFAULT_CURRENCY`). Every amount in the response is in that currency, so sorting and totals compare like with like.
- **Frontend: React + TypeScript with antd.** antd provides what the dashboard needs out of the box:
  - a table with column sorters and a summary (totals) row
  - a modal with steps, forms with validation and character counters
  - a date range picker, slider and tags

  That keeps the frontend code about the app, not about building widgets. The trade-off is a larger bundle (about 390 kB gzipped, mostly antd), which is fine for an internal dashboard. With more time, the Create Campaigns modal could be loaded on demand to shrink the first load.
- **TanStack Query for server data:** caching per filter combination, built-in loading and error states, and one call after "Create All" refreshes the table and the insights. UI state (filters, modal step) stays in plain React state.
- **The backend does the numbers, the frontend displays them.** Filters, currency conversion and totals are computed by the API; the frontend only formats them and sorts rows. The numbers on screen therefore come from the same tested code as the API, and the totals row always matches the filtered table. The one calculation repeated in the frontend is the budget split's live preview (see [Frontend](#frontend)).
- **One origin, no CORS.** The browser only talks to the frontend's server, which forwards `/api` to the backend: Vite's proxy in development, nginx in [Docker](#run-with-docker).
- **Docker Compose for a one-command run**, with zero setup: see [Run with Docker](#run-with-docker).

## How source data is normalized

[app/domain/services/normalization.py](backend/app/domain/services/normalization.py) turns each source record into one unified row. It's pure logic: no files or database.

| Unified field | Google Ads (JSON) | Meta Ads (CSV) |
|---|---|---|
| `campaign_id`, `campaign_name` | `campaign.id`, `campaign.name` | `campaign_id`, `campaign_name` |
| `campaign_type` | `PERFORMANCE_MAX` → `pmax`, `SEARCH` → `search` | `OUTCOME_SALES` → `sales`, `OUTCOME_LEADS` → `leads` |
| `status` | `ENABLED` → `active`, `PAUSED` → `paused` | `ACTIVE` → `active`, `PAUSED` → `paused` |
| `date` | `segments.date` | `date_start` (must equal `date_stop`) |
| `spend` (cents) | `costMicros` ÷ 10,000 | `spend` × 100 |
| `impressions` | `impressions` (string → int) | `impressions` |
| `clicks` | `clicks` (string → int) | `inline_link_clicks` |
| `ctr` | clicks / impressions | clicks / impressions |
| `conversions` | `conversions` | sales: `actions:offsite_conversion.fb_pixel_purchase`; leads: `actions:lead` |
| `conversion_value` (cents) | `conversionsValue`; `null` only if missing | sales: `action_values:offsite_conversion.fb_pixel_purchase` (`null` if empty); leads: `null` |
| `currency` | `customer.currencyCode` | `account_currency` |

Empty count cells in the Meta CSV mean 0. A reported value of 0 stays 0; only a missing value becomes `null`.

## API

Interactive documentation for every endpoint: http://localhost:8000/docs

### `GET /api/campaigns`

Every campaign with its metrics summed over a date range, plus a totals row.

| Query parameter | Values | Default |
|---|---|---|
| `start` | date, `YYYY-MM-DD` | 6 days before `end` |
| `end` | date, `YYYY-MM-DD` | the last day with data (impressions or spend) |
| `currency` | `EUR`, `USD` | `DEFAULT_CURRENCY` |
| `platform` | `google`, `meta` | all |
| `campaign_type` | `pmax`, `search`, `sales`, `leads` | all |

```
GET /api/campaigns?start=2026-11-23&end=2026-11-29&currency=EUR
```

```json
{
  "start": "2026-11-23",
  "end": "2026-11-29",
  "currency": "EUR",
  "fx_source": "ecb",
  "campaigns": [
    {
      "platform": "google",
      "campaign_id": "21458730016",
      "campaign_name": "PMax | Clearance",
      "campaign_type": "pmax",
      "status": "active",
      "spend": 315.55,
      "impressions": 54286,
      "clicks": 883,
      "ctr": 0.016265703864716503,
      "conversions": 36.31,
      "conversion_value": 1438.45,
      "currency": "EUR"
    }
  ],
  "totals": {
    "spend": 10179.13,
    "impressions": 1350660,
    "clicks": 16921,
    "ctr": 0.012527949298861297,
    "conversion_value": 41880.78,
    "currency": "EUR"
  }
}
```

The example is shortened to one of the 20 campaigns.

- **Money** (`spend`, `conversion_value`) is a decimal amount in the requested currency.
- **`ctr`** is a ratio (`0.0163` = 1.63%).
- **`conversion_value`** is `null` when the campaign reports no value in the range (Meta leads campaigns).
- **`fx_source`** is `ecb`, or `fallback` when the fixed rate from `.env` was used.
- **Errors:** an invalid date, currency, platform or campaign type, or `start` after `end`, returns `422` with a message explaining the problem.

### `GET /api/insights`

Problems found in the same report the dashboard shows, each with a suggested action (see [Performance insights](#performance-insights)).

It takes the **same `start`, `end` and `currency` parameters, with the same defaults and validation**, as `GET /api/campaigns`; both endpoints share one implementation of these parameters. There is no platform or type filter, because every rule compares a campaign with its whole platform.

```
GET /api/insights?start=2026-11-23&end=2026-11-29
```

```json
{
  "start": "2026-11-23",
  "end": "2026-11-29",
  "currency": "EUR",
  "fx_source": "ecb",
  "insights": [
    {
      "rule": "low_ctr",
      "platform": "meta",
      "campaign_id": "120214857360010474",
      "campaign_name": "Sales | Fitness Apparel | Broad",
      "issue": "Low CTR on Meta",
      "suggestion": "Refresh the creative or narrow the targeting of 'Sales | Fitness Apparel | Broad'",
      "reason": "CTR 0.30% vs Meta average 0.98% over 2026-11-23..2026-11-29 (221,316 impressions)"
    },
    {
      "rule": "low_value",
      "platform": "google",
      "campaign_id": "21458730015",
      "campaign_name": "PMax | Kids Sportswear",
      "issue": "Low return on Google",
      "suggestion": "Reduce the budget of 'PMax | Kids Sportswear' or pause it",
      "reason": "Returns 3.27 EUR per EUR vs Google average 6.76 over 2026-11-23..2026-11-29 (spend 127.07 EUR)"
    }
  ]
}
```

The example is shortened to two of the five insights for this range. A range without data returns an empty `insights` list.

### `POST /api/plans`

Generates a media plan to preview. Nothing is created on the ad platforms.

**Body:** `objective`, `daily_budget` and `product_categories` (required), `country` and `google_share` (optional). Their rules and defaults are in [Media plan](#media-plan).

```
POST /api/plans
{"objective": "sales", "daily_budget": 100, "product_categories": ["running shoes", "sports bags"]}
```

```json
{
  "plan": {
    "objective": "sales",
    "daily_budget": 100.0,
    "geo": ["GR"],
    "product_categories": ["running shoes", "sports bags"],
    "budget_split": {"google": 60.0, "meta": 40.0},
    "creative": {
      "headlines": [
        "Shop Running Shoes",
        "Shop Sports Bags",
        "Running Shoes Deals",
        "Sports Bags Deals",
        "New Running Shoes In Stock"
      ],
      "descriptions": [
        "Discover running shoes and sports bags at great prices. Order online today.",
        "Quality running shoes and sports bags for every need. Browse the full range online."
      ],
      "primary_text": "Find the best running shoes and sports bags. Shop the collection online today."
    },
    "keywords": [
      "running shoes", "buy running shoes", "running shoes online", "best running shoes",
      "sports bags", "buy sports bags", "sports bags online", "best sports bags"
    ]
  },
  "source": "rules"
}
```

- **`budget_split`** holds amounts in EUR that add up exactly to `daily_budget`.
- **`source`** says how the plan was generated: `rules` for now; an LLM provider would add another value.
- **Errors:** an invalid request, or a request that breaks a plan rule, returns `422` with one entry per problem:

```json
{"detail": [{"field": "country", "message": "Unsupported country 'XX'; supported: CY, DE, ES, FR, GB, GR, IT, NL, US"}]}
```

### `POST /api/campaigns`

"Create All": creates the plan's campaign on Google and on Meta (mocked; see [Campaign creation](#campaign-creation-mocked)).

- **Body:** the `plan` object returned by `POST /api/plans`, as is or edited in the preview. It is validated again with the same rules, so an invalid edit returns `422` and nothing is created.
- **Query:** `simulate_failure` = `none`, `google`, `meta` or `both` (optional, overrides `SIMULATE_FAILURE`).
- **Response:** `201` with one result per platform. A platform that fails is reported **in the body** (`status: "failed"` and an `error`), because the request itself succeeded and the other platform may have been created.

```
POST /api/campaigns?simulate_failure=google
{ ...the plan from POST /api/plans... }
```

```json
{
  "google": {
    "status": "failed",
    "campaign_id": "failed-google-67843aa1f1",
    "campaign_name": "Coretas | Sales | Running Shoes, Sports Bags | GR",
    "request_body": {"customerId": "1234567890", "mutateOperations": ["..."]},
    "error": "Simulated Google failure"
  },
  "meta": {
    "status": "created",
    "campaign_id": "meta-419d2d8bff",
    "campaign_name": "Coretas | Sales | Running Shoes, Sports Bags | GR",
    "request_body": {"ad_account_id": "act_1234567890", "campaign": {"...": "..."}, "ad_set": {"...": "..."}, "ad": {"...": "..."}},
    "error": null
  }
}
```

`request_body` is the full body built for the platform (shortened here), so the preview or a reviewer can see exactly what would be sent. Both campaigns then appear in `GET /api/campaigns` with their status and zero metrics.

## Frontend

React + TypeScript built with Vite, [antd](https://ant.design) for the UI components and [TanStack Query](https://tanstack.com/query) for loading data from the API.

```
frontend/src/
├── api/
│   ├── types/          # every shared type, one file each (Campaign.ts, MediaPlan.ts, FieldError.ts, …)
│   │   └── index.ts    # re-exports them all: import type { Campaign } from '../api/types'
│   ├── client.ts       # fetch wrapper: JSON in/out, every failure becomes an ApiError
│   └── endpoints.ts    # one function per endpoint: getCampaigns, getInsights, createPlan, createCampaigns
├── lib/
│   ├── format.ts       # money (€1,439.65), CTR (1.63%), counts (221,316), conversions
│   ├── budget.ts       # Google/Meta budget split, mirrored from the backend
│   ├── countries.ts    # countries a plan can target (the backend's supported list)
│   └── formErrors.ts   # API errors -> antd form field errors
├── hooks/
│   ├── useDashboard.ts       # queries: useCampaigns(filters), useInsights(range)
│   └── useCreateCampaigns.ts # mutations: useGeneratePlan, useCreateCampaigns
├── components/
│   ├── types/          # component prop types, one file each
│   ├── Dashboard.tsx   # filters + insights panel + campaign table
│   ├── DashboardFilters.tsx
│   ├── CampaignTable.tsx
│   ├── InsightsPanel.tsx
│   └── create/         # Create Campaigns modal: inputs -> preview -> result
│       ├── CreateCampaignsModal.tsx
│       ├── PlanInputForm.tsx
│       ├── PlanPreviewForm.tsx
│       └── CreationResult.tsx
└── test/               # test setup, render helper, data builders
```

- **Types mirror the API.** The request and response types in [api/types/](frontend/src/api/types/) match the backend's schemas one-to-one, e.g. `Campaign.conversion_value: number | null`, where `null` means not reported. Each type has its own file, and `index.ts` re-exports them; component prop types are in [components/types/](frontend/src/components/types/), also one file each.
- **One error shape.** The backend reports problems in two shapes: plan rules as `{field, message}`, and FastAPI's own request validation as `{loc, msg}`. [client.ts](frontend/src/api/client.ts) turns both, plus plain messages and an unreachable server, into an `ApiError` with a list of `{field, message}`. The UI can therefore show each error next to its field (e.g. `creative.headlines.0`) without caring where it came from.
- **Empty filters aren't sent**, so the backend's defaults apply (e.g. the default date range).
- **The budget split is mirrored in cents.** In the Create Campaigns modal, the Google/Meta amounts update live as the share slider moves. [budget.ts](frontend/src/lib/budget.ts) computes them exactly like the backend (see [Media plan](#media-plan)), and its tests use the same cases as the backend's. The backend still validates the plan again when campaigns are created.

### Dashboard

- **Filters are sent to the backend.** The date range, currency, platform and campaign type become query parameters of `GET /api/campaigns`, so the backend filters, converts the currency per day, and computes the totals for exactly the campaigns shown. With nothing selected, the backend's defaults apply (the last 7 days of data, `DEFAULT_CURRENCY`), and the filters show the range and currency it used. Clearing the date range goes back to the default.
- **Results are cached per filter combination** (TanStack Query, with the filters in the query key). Going back to an earlier combination is instant. While a new combination loads, the previous table stays on screen instead of flashing empty.
- **Sorting happens in the browser, on every column.** It only reorders rows, so the totals don't change. In the Conversion Value column, campaigns with a value are sorted by it, and those without one (Meta leads) always come last in either direction.
- **Conversion Value column:** the money value when the campaign reports one, otherwise "N conversions" (the brief's rule).
- **Totals row:** the backend's `totals` (see [How the dashboard numbers are calculated](#how-the-dashboard-numbers-are-calculated)). A tooltip on the value total explains that conversions of campaigns without a value aren't included.
- **Insights:** a collapsible panel above the table (open by default) lists each insight with its suggestion and reason. Flagged campaigns get a ⚠ marker in the table, whose tooltip names the issues. Insights use the same date range and currency as the table, but always cover all campaigns, whatever platform or type is selected.
- **Exchange rate notice:** if the backend couldn't load live ECB rates and used its fixed fallback rate, a "fixed FX rate" tag appears next to the table's title.

### Create Campaigns

"+ Create Campaigns" opens a modal with three steps:

1. **Inputs.**
   - Objective (Sales / Leads), daily budget in EUR, product categories (type and press Enter, or separate with commas), and country (default Greece).
   - **Budget split:** a slider sets Google's share (1–99%), and the Google and Meta amounts per day update live. It starts at the objective's default (Sales 60/40, Leads 50/50) and follows the objective until the user moves it.
   - **"Generate plan"** calls `POST /api/plans`.
2. **Preview: every field of the plan can be edited.**
   - Objective, daily budget, the split (slider), countries, categories, keywords.
   - Headlines (3–5, with add and remove buttons) and the two descriptions, each with a live character counter at its limit, and Meta's primary text.
   - **"Create All"** calls `POST /api/campaigns` with the edited plan.
   - "Back" returns to the inputs with the values kept.
3. **Result:** each platform's status (`created` / `failed`), campaign ID and name, any error, and the full request body that was built for that platform. The dashboard refreshes automatically (campaigns and insights), so the new campaigns appear with their status and zero metrics.

**Validation errors appear on their field.** If the backend rejects the inputs or an edited plan (422), each error is shown under the field it is about, e.g. an unsupported country, or the third headline. Errors about the plan as a whole appear above the form. The inputs are kept, so the user can correct them and try again.

**Demo: simulate a failure.** The preview has a "Simulate a failure" choice (Google, Meta, Both), sent as `?simulate_failure=` (see [Campaign creation](#campaign-creation-mocked)). "Off" leaves it to the server's setting.

## How the dashboard numbers are calculated

[app/domain/services/reporting_service.py](backend/app/domain/services/reporting_service.py) builds the dashboard report for a date range and a currency:

- **Every campaign is listed.** A campaign with no data in the selected range (for example one just created in the app) appears with zero metrics.
- **Name, type and status are the campaign's current values**, taken from its latest day. A renamed campaign shows its new name, and a paused campaign shows `paused`.
- **Metrics are summed over the selected range**, both dates included.
- **Currency is converted per day.** Each day's spend and conversion value are converted at that day's ECB rate into the report currency, then summed.
- **CTR = total clicks / total impressions**, for each campaign and for the totals row. It is never an average of daily CTRs.
- **Conversion value is `null` when no day in the range reports a value**, as with Meta leads campaigns. The dashboard then shows conversions instead.
- **Totals row:** spend, impressions and clicks are summed over the campaigns shown, with CTR recomputed. The value column sums **only reported conversion values (money)**; conversions of campaigns without a value aren't added to it, because a lead count can't be added to an amount of money.

**Where the work happens:** the date range is filtered in SQL ([metrics_repository.py](backend/app/repositories/metrics_repository.py)). A second query returns each campaign's latest row, for its current name and status. The sums are done in Python, because each row has to be converted at its own day's rate and the rates live in memory.

[tests/test_reporting_real_data.py](backend/tests/test_reporting_real_data.py) checks the report for 2026‑11‑23…29 against totals computed directly from the source files:
- Google spend 3,524.31 EUR
- Meta EUR account spend 5,572.56 EUR
- Meta USD account spend 1,185.50 USD

## Performance insights

[app/domain/services/insights_service.py](backend/app/domain/services/insights_service.py) runs rules over the same report the dashboard shows: same date range, same currency, all campaigns. The numbers in an insight therefore always match the table. **Every number is computed in code**; nothing is generated by an LLM. Each rule is one function, listed in `RULES`, so adding a rule means adding one function. Thresholds are named constants at the top of the module. Threshold comparisons use exact fractions, so a value exactly on a threshold behaves predictably.

| Rule | Fires when | Suggestion |
|---|---|---|
| **Low CTR** (`low_ctr`) | A campaign has **at least 1,000 impressions** and a CTR **below half its platform's average CTR**. The platform average is the platform's total clicks / total impressions. | Refresh the creative or narrow the targeting of that campaign |
| **Low value** (`low_value`) | A campaign has **at least 100 (currency units) of spend** and returns **less than half its platform's average conversion value per unit of spend**. The platform average is the platform's total value / total spend, over campaigns that report a value. | Reduce that campaign's budget or pause it |

- **Each campaign is compared with its own platform only.** Google and Meta measure and attribute conversions differently, so their CTRs and returns aren't directly comparable.
- **Campaigns that report no value are left out of the low-value rule** (Meta leads campaigns). Their spend has no value attached, so counting it would lower the platform average and hide real problems. They are never flagged by it.
- **The minimums (1,000 impressions, 100 of spend)** keep small campaigns, whose ratios are mostly noise, from being flagged.

On the provided data for 2026‑11‑23…29 (EUR, ECB rates):

```
Low CTR on Meta: Refresh the creative or narrow the targeting of 'Sales | Fitness Apparel | Broad'
  CTR 0.30% vs Meta average 0.98% over 2026-11-23..2026-11-29 (221,316 impressions)

Low return on Google: Reduce the budget of 'PMax | Kids Sportswear' or pause it
  Returns 3.27 EUR per EUR vs Google average 6.76 over 2026-11-23..2026-11-29 (spend 127.07 EUR)

Low return on Google: Reduce the budget of 'Search | Competitors' or pause it
  Returns 1.78 EUR per EUR vs Google average 6.76 over 2026-11-23..2026-11-29 (spend 281.45 EUR)

Low return on Meta: Reduce the budget of 'Sales | Fitness Apparel | Broad' or pause it
  Returns 0.55 EUR per EUR vs Meta average 3.41 over 2026-11-23..2026-11-29 (spend 1,439.65 EUR)

Low return on Meta: Reduce the budget of 'Sales | Kids Sportswear' or pause it
  Returns 1.23 EUR per EUR vs Meta average 3.41 over 2026-11-23..2026-11-29 (spend 324.32 EUR)
```

### Why not the brief's "platform efficiency" rule

The brief's second example rule says: *one platform takes most of the spend but returns less value per euro, so move budget to the other*. On this data it would fire (Meta has 65% of spend at 3.41 per EUR vs Google's 6.76), but its advice would be misleading:

- **The platform average hides the cause.** Meta's 3.41 is pulled down mostly by one campaign, `Sales | Fitness Apparel | Broad`, at 0.55; without it Meta returns about 4.48. Cutting Meta's budget across the board would also cut `Sales | Retargeting 30d`, the best campaign on either platform at 12.16.
- **An average isn't what the next euro returns.** Google's average is lifted by `Search | Brand` (9.97), which only captures people already searching for the brand. More budget doesn't buy more of those searches.
- **The platforms do different jobs and count value differently.** Search captures existing demand while Meta prospecting creates it, and each platform credits conversions with its own attribution model.

The low-value rule points at the campaigns that actually cause the problem, comparing like with like.

## Media plan

"+ Create Campaigns" turns a few inputs into a **platform-agnostic media plan** ([plan.py](backend/app/domain/plan.py), [planning_service.py](backend/app/domain/services/planning_service.py)). The plan is shown in a preview before anything is created.

**Inputs**

| Input | Rules |
|---|---|
| Objective | `sales` or `leads` |
| Daily budget | EUR, more than 0, at most 2 decimals |
| Product categories | 1–10, each at most 50 characters; duplicates (ignoring case) removed |
| Country | Optional, default `GR`. Supported: CY, DE, ES, FR, GB, GR, IT, NL, US |
| Google share (`google_share`) | Optional, whole percent **1–99** of the daily budget for Google; Meta gets the rest. Default below. |

**Budget split.** The user can adjust the split before creating. Without a choice, the default is **Sales 60/40** (Google/Meta) and **Leads 50/50**:
- Sales leans to Google because Performance Max captures existing purchase intent.
- Leads start even.

The split is computed in cents (Google's share rounded half up, Meta gets the rest), so the two amounts **always add up exactly** to the daily budget: 99.99 at 60% → 59.99 + 40.00. The share is limited to 1–99% because the brief creates one campaign on *each* platform, so neither can get a zero budget.

**How the plan is generated: rules and templates, no LLM.** The app must run without an API key, and templates are deterministic and easy to test.
- **Headlines:** templates per objective ("Shop {Category}", "{Category} Deals", …) filled with each category. Any over 30 characters are dropped and the first 3–5 kept. Generic headlines fill in when the categories are too long.
- **Descriptions:** two templates that mention the categories. A generic fallback replaces any that would exceed 90 characters.
- **Primary text:** one sentence per objective, mentioning the categories. A generic sentence replaces it if it would exceed 500 characters (many long categories).
- **Keywords:** for each category: `{category}`, `buy {category}`, `{category} online`, `best {category}`. Up to 20, without duplicates.

**When an LLM is integrated** (a planned `LLM_PROVIDER` option), it should propose the creative and **its own budget split** as the default. The split stays configurable: a Google share chosen by the user always overrides the LLM's proposal. Its output would go through the same validation, with one retry and then a fall back to these rules.

**Validation** ([plan.py](backend/app/domain/plan.py), Pydantic). Every plan is validated, both when it is generated and again when an edited plan is sent back to create campaigns:
- 3–5 headlines, each at most 30 characters
- exactly 2 descriptions, each at most 90 characters
- primary text of at most 500 characters
- `budget_split` adds up exactly to `daily_budget`, with more than 0 for each platform
- at least one supported country, 1–10 categories of at most 50 characters, and 1–20 keywords (keywords at most 80 characters, Google's limit)
- unknown fields are rejected

Errors name the field, e.g. `creative.headlines.2: String should have at most 30 characters`.

**Request size caps.** Before any of this, the API rejects oversized requests (`422`): any list longer than 50 items or any text longer than 1,000 characters ([schemas/plans.py](backend/app/http/schemas/plans.py)). These caps are deliberately generous; they only bound what a request can contain (and what gets stored in campaign names and written to the logs). The real limits above stay in the domain.

## Platform mapping

One mapper per platform turns the platform-agnostic plan into the request body that platform's API expects: [google_mapper.py](backend/app/domain/services/mapping/google_mapper.py) (`map_to_google(plan)`) and [meta_mapper.py](backend/app/domain/services/mapping/meta_mapper.py) (`map_to_meta(plan)`). They are pure functions returning plain JSON-ready dicts, so they are tested without any API. Both create campaigns as **`PAUSED`**, the usual practice for campaigns created through an API, so someone can review them before they spend.

| Plan field | Google Ads (Performance Max) | Meta (Marketing API) |
|---|---|---|
| `budget_split` | Campaign budget `amountMicros` = Google's share in **micros** (60.00 → `"60000000"`) | Ad set `daily_budget` = Meta's share in **cents** (40.00 → `4000`) |
| `objective` | Bidding: `maximizeConversionValue` (sales) or `maximizeConversions` (leads, which have no value to maximize) | Campaign objective `OUTCOME_SALES` / `OUTCOME_LEADS`; ad set optimizes for purchases on the pixel (sales) or lead generation (leads) |
| `geo` | Campaign location criterion with Google's location ID (GR → `geoTargetConstants/2300`) | Ad set `targeting.geo_locations.countries` |
| `creative.headlines` | One text asset per headline, linked to the asset group as `HEADLINE` | First headline as the ad's headline |
| `creative.descriptions` | One text asset per description, linked as `DESCRIPTION` | First description as the ad's description |
| `creative.primary_text` | — (PMax has no primary text) | The ad's primary text (`message`) |
| `keywords` | Asset group **search themes** (PMax has no keyword list; search themes are its keyword signals) | — (broad targeting) |
| Targeting | Performance Max finds the audience itself | **Broad:** country plus ages 18–65, no interests |
| Landing page | Asset group `finalUrls`: placeholder `https://example.com` | Link `https://example.com` and a placeholder image; call to action `SHOP_NOW` (sales) or `SIGN_UP` with a lead form (leads) |

**Google** is one batch `mutate` request (budget, campaign, location, one asset group, text assets and search themes). The operations reference each other through temporary resource names (`campaigns/-2`, …), as the Google Ads API allows within one batch.

**Meta** is three objects created in order (campaign → ad set → ad), each referencing the previous one by the ID Meta returns.

**Placeholders:** the account IDs, Meta page, pixel and lead form IDs, the URL and the image are constants at the top of each mapper. A real integration would take them from the connected ad accounts.

**What a real integration would add:**
- **Google:** a Performance Max asset group also needs images, a logo, a long headline and a business name before it can serve.
- **Meta:** the image must be uploaded first (its hash is used instead of a URL).
- **Both:** OAuth, error handling for each API's validation errors, and retries.

## Campaign creation (mocked)

"Create All" creates the planned campaign on both platforms through [creation_service.py](backend/app/domain/services/creation_service.py). For **each platform, independently**:

1. **Map** the plan to the platform's request body (see [Platform mapping](#platform-mapping)).
2. **Submit** it. This is mocked by `_submit()`, the one place a real API call would go: it logs the full request body and returns a mock campaign ID (`google-3f9a1c…`, `meta-8b2e47…`).
3. **Store** the campaign in the database, so it appears in the dashboard:
   - status `created`, with zero metrics and today's date
   - type `pmax` on Google, and `sales` or `leads` on Meta (see the note below)
   - currency EUR

**Why every created Google campaign has type `pmax`, whatever the objective.** In the unified schema, `campaign_type` means a different thing on each platform, following the source data:
- **On Google it is the channel:** `advertisingChannelType`, either `PERFORMANCE_MAX` → `pmax` or `SEARCH` → `search`.
- **On Meta it is the objective:** `OUTCOME_SALES` → `sales` or `OUTCOME_LEADS` → `leads`.

The brief asks for a Performance Max campaign on Google, so every created Google campaign is `pmax`, for Sales and for Leads alike. Its objective is in the **bidding strategy** instead: `maximizeConversionValue` for Sales, `maximizeConversions` for Leads (visible in the request body). It is also in the campaign name, e.g. `Coretas | Leads | Running Shoes | GR`.

As a consequence, the dashboard's "Campaign type = Leads" filter shows Meta campaigns only; the Google half of a leads plan is listed under `pmax`. The same is true for the imported Google campaigns, which are only ever `pmax` or `search`.

**One platform failing never blocks the other.** Any error on one platform (a rejected request, a bug in its mapper, or even a database error while saving it) is caught for that platform only:
- its campaign is stored with status **`failed`** and a local ID (`failed-google-…`)
- the other platform carries on

**What the user sees depends on the kind of error:**
- **The platform's own answer** (e.g. "Simulated Meta failure") is shown as is, and logged.
- **An unexpected error** (a bug, e.g. in a mapper) is shown only as "Unexpected error while creating the campaign". The details and the stack trace are written to the server log, never sent to the browser.
- **A database error while saving** marks that platform `failed` with "Could not save the campaign", and is logged in full. The other platform is still created and saved. The repository rolls back the failed save, so the database session stays usable for the next platform.

Created campaigns live in the database until the next restart, which re-seeds from the data files.

**Simulating a failure.** There are two ways:
- **Per request, without a restart:** `POST /api/campaigns?simulate_failure=google` (or `meta`, `both`, `none`).
- **For every request:** set `SIMULATE_FAILURE` in `backend/.env` to `google`, `meta` or `both` (default `none`) and restart. The query parameter overrides this setting.

The chosen platform's submit then fails with "Simulated … failure". For example, with `?simulate_failure=google`:

```
INFO    creation_service: Google create request: {"customerId": "1234567890", "mutateOperations": [...]}
WARNING creation_service: Google campaign creation failed: Simulated Google failure
INFO    creation_service: Meta create request: {"ad_account_id": "act_1234567890", ...}
```

The Google campaign appears in the dashboard as `failed` and the Meta campaign as `created`.

## Data problems found

Found by profiling both files before writing code. Every dropped row is logged as a data issue with its location in the file.

| # | Problem | Handling |
|---|---|---|
| 1 | **Google duplicate row:** campaign `21458730012` has two identical rows for 2026‑11‑25 | Drop exact duplicates of (platform, campaign, date). Otherwise Sports Bags would be double counted. |
| 2 | **Meta "Total" row** at the end of the CSV (empty `campaign_id`), summing all rows across **both currencies** | Drop it. It would double every total. Its spend (14,120.19) is used in a test as a checksum. |
| 3 | **Google spend in micros, stored as strings** (`"36600000"` = 36.60); impressions and clicks also strings | Convert micros to cents; parse numbers explicitly |
| 4 | **Renamed campaign:** `PMax \| Running Shoes` becomes `PMax \| Running Shoes \| GR` from 2026‑11‑25 | Group by campaign ID, not name; show the latest name |
| 5 | **Status change:** `Search \| Gym Equipment` is paused from 2026‑11‑25, with all-zero rows | Keep the daily status; show the latest status |
| 6 | **Two Meta accounts in different currencies:** two US campaigns (`act_552019384417`) are in **USD**, the rest in EUR | Keep each campaign's own currency; convert per day at ECB rates when reporting |
| 7 | **Meta `ctr` column** is a percentage (`2.28` = 2.28%) and based on all clicks | Ignored; CTR = clicks / impressions computed by us |
| 8 | **Meta `clicks` vs `inline_link_clicks`:** `clicks` counts every interaction (likes, profile clicks…) and is about twice the link clicks | Use `inline_link_clicks`, which compares with Google clicks |
| 9 | **Meta leads campaigns report no conversion value** (`actions:lead` only) | `conversion_value = null` (not reported, which is different from 0); the dashboard shows conversions instead |
| 10 | **Zero-impression days:** Meta `Sales \| Kids Sportswear` (11‑27, 11‑28) and the paused Google campaign | CTR = 0 when impressions are 0 |

## What I would do with more time

**Product**
- **Real platform integrations.** Replace the mocked `_submit()` with the Google Ads and Meta Marketing APIs: OAuth per ad account, real account, page, pixel and lead form IDs instead of placeholders, image upload, and handling each API's validation errors and rate limits.
- **Keep created campaigns.** They're lost on restart because the database is re-seeded. A real database (Postgres) would keep campaigns and import new daily data incrementally instead of starting over.
- **Several clients and accounts.** Coretas serves agencies, so campaigns should be grouped by client and ad account, with access control per user.
- **A platform comparison chart** on the dashboard (an optional extra I didn't get to), e.g. spend and value over time for Google vs Meta.
- **AI-written plans.** I prototyped this with a small local model (Ollama, `qwen2.5:3b`, no API key), validated with the same rules as the templates plus checks for offers and claims the model invents ("10% off", "free shipping"), with a retry and a fallback to templates. I removed it before submitting: the model added about 5 GB to the Docker setup and took 15–60 seconds per plan on CPU. With more time I'd use a hosted model behind an optional API key, keeping the same validation and fallback.

**Engineering**
- **Browser end-to-end tests** (e.g. Playwright) covering the full flow: dashboard numbers, create a plan, edit it, create the campaigns, see them in the table.
- **Exchange rates that refresh** during the day (they're loaded once at startup) and a cache that survives restarts.
- **Operations:** structured logs, error tracking, and a database migration tool once the schema evolves.

## How I used AI tools

I used **Claude Code** (Anthropic's coding assistant) throughout, as a pair programmer. I made the decisions and reviewed and committed every change myself.

- **Discussing before building.** For each phase I discussed the options with it first: the architecture, money handling, the API design, the frontend stack, Docker and CI. I chose between the options it laid out. Several design rules are mine and were applied across the code:
  - **three backend layers** (HTTP, domain services, repositories), with repositories doing database work only
  - **money as integer cents** everywhere
  - **all configuration required**, with no defaults in code
  - **one file per type** on the frontend
  - **the HTTP schemas split per endpoint**
- **Plans, then small commits.** For every phase it wrote a plan that I reviewed and changed before approving. Each plan was implemented in small parts, and I stopped after each part to review the diff and commit it myself, so the history reflects reviewed steps.
- **Checking its work.** It profiled the data files before any code was written, which found the problems listed in [Data problems found](#data-problems-found). It also verified numbers against the source files, ran end-to-end checks against the running app, and reviewed the code for bugs, which led to four fixes. It also made mistakes, for example a GitHub Action version tag that doesn't exist; CI caught it and we fixed it.

I can explain and change any part of the code.
