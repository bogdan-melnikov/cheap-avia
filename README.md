# Cheap-Avia — Flight Ticket Buy-Window Advisor

A Telegram bot and price-history analytics service that helps travelers decide **when to buy a flight ticket** for a target departure date based on historical pricing dynamics stored in PostgreSQL.

The repository also includes a standalone `pandas`-based CLI analytics engine for quantile-based buy-window evaluation (`p25` / `p50` / `p75`, lead-time buckets, and Russian public holiday calendars).

---

## Problem Statement

Airfare prices fluctuate significantly depending on seasonality and how many days in advance a ticket is purchased. **Cheap-Avia** analyzes historical route pricing data (`13,140` records across 2025 for `MOW <-> LED`) to recommend the optimal purchase date and expected ticket price for a user-selected route and departure date.

## My Role

**Team Lead** (3-person engineering team):
- **System Architecture:** Designed the modular layout separating the Telegram bot (`bot/`), async database layer (`db/`), analytics/ETL pipeline (`analytics/`), dataset storage (`data/`), and standalone CLI analytics (`scripts/`).
- **Database & Infrastructure:** Designed the PostgreSQL schema (`routes`, `price_history` with foreign keys, composite indexes, and unique constraints), implemented async SQLAlchemy 2.0 models, and configured Docker & Docker Compose orchestration with PostgreSQL healthchecks and automatic idempotent database seeding (`db-init`).
- **Analytics & Data Loading:** Built the historical CSV batch ETL loader (`analytics/load_csv.py`) and the PostgreSQL-backed recommendation engine (`analytics/predictor.py`).
- **Git Workflow & Coordination:** Managed feature-branch workflow, reviewed Pull Requests, resolved schema and interface changes, and coordinated integration across all 3 team members.

---

## Architecture

```mermaid
flowchart TD
    User["Telegram User"] -->|"FSM Dialog: Destination → Origin → Date"| Bot["Telegram Bot<br/>(aiogram 3)"]
    Bot --> Predictor["Analytics Predictor<br/>(analytics/predictor.py)"]
    Predictor -->|"Async Queries<br/>(SQLAlchemy 2.0 + asyncpg)"| PG[("PostgreSQL 16<br/>routes, price_history")]

    CSV["Historical Dataset<br/>data/flight_price_history_2025.csv<br/>(13,140 rows)"] -->|"Auto Seed on Startup<br/>(db-init)"| Loader["Idempotent CSV Loader<br/>(analytics/load_csv.py)"]
    Loader -->|"Batch Insert"| PG

    CSV -->|"Direct pandas Read"| CLI["Standalone CLI Evaluator<br/>(scripts/check_price.py)"]
    CLI -->|"JSON Buy-Window Report"| Terminal["Developer / Analyst CLI"]
```

### Project Structure

```text
cheap-avia/
├── analytics/
│   ├── __init__.py
│   ├── load_csv.py                     # Idempotent batch ETL loader: CSV -> PostgreSQL
│   └── predictor.py                    # Optimal buy-date recommendation engine (PostgreSQL)
├── bot/
│   ├── __init__.py
│   ├── config.py                       # Telegram bot token loading & validation
│   ├── keyboards.py                    # Reply keyboards (main menu, navigation)
│   ├── main.py                         # Bot entrypoint (init_db + aiogram polling)
│   ├── states.py                       # FSM states (BuyFlow)
│   ├── texts.py                        # Bot message templates
│   ├── utils.py                        # Word-boundary city name -> IATA code resolver
│   └── handlers/
│       ├── __init__.py
│       ├── start.py                    # /start, /cancel, flow entry
│       └── search.py                   # Destination, origin, and date FSM handlers
├── data/
│   └── flight_price_history_2025.csv   # 2025 historical airfare dataset (MOW <-> LED)
├── db/
│   ├── __init__.py
│   ├── database.py                     # Async SQLAlchemy engine, session factory, init_db
│   └── models.py                       # ORM models: Route, PriceHistory
├── docs/
│   └── bd.excalidraw                   # Database schema diagram (Excalidraw)
├── scripts/
│   ├── __init__.py
│   ├── buy_window.py                   # Standalone quantile-based buy-window engine (pandas)
│   ├── check_price.py                  # Standalone CLI wrapper for buy_window.py
│   ├── config.py                       # Buckets, holiday calendars (2025-2027), CSV paths
│   └── history_store.py                # Seed/live CSV reader and cohort blending
├── .dockerignore
├── .env.example                        # Environment variables template
├── .gitignore
├── Dockerfile                          # Python 3.11-slim application image
├── docker-compose.yml                  # PostgreSQL 16 + db-init + Bot orchestration
├── README.md
└── requirements.txt                    # Python dependencies
```

---

## Tech Stack

- **Language:** Python 3.11
- **Telegram Bot:** `aiogram 3.15` (FSM, Router-based handlers, async polling)
- **Database & ORM:** PostgreSQL 16 (`postgres:16-alpine`), `SQLAlchemy 2.0` (async), `asyncpg`
- **Data Analysis (CLI):** `pandas 2.2`
- **Configuration:** `python-dotenv`
- **Containerization:** Docker, Docker Compose

---

## Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

| Variable | Description | Example / Default |
|---|---|---|
| `BOT_TOKEN` | Telegram Bot API token from `@BotFather` (**required**) | `123456:ABC-DEF...` |
| `POSTGRES_USER` | PostgreSQL username | `postgres` |
| `POSTGRES_PASSWORD` | PostgreSQL password | `postgres` |
| `POSTGRES_DB` | PostgreSQL database name | `cheap_avia` |
| `POSTGRES_HOST` | PostgreSQL hostname (`db` inside Docker, `localhost` locally) | `db` |
| `POSTGRES_PORT` | PostgreSQL port (bound to `127.0.0.1:5432` on host) | `5432` |
| `DATABASE_URL` | Async SQLAlchemy connection string (`@db:5432` in Docker, `@localhost:5432` locally) | `postgresql+asyncpg://postgres:postgres@db:5432/cheap_avia` |

---

## Quick Start (Docker Compose)

> **Prerequisites:** Docker and Docker Compose installed, plus a Telegram bot token obtained from `@BotFather`.

### 1. Clone the repository and configure `.env`

```bash
git clone https://github.com/Bogdan16167/cheap-avia.git
cd cheap-avia
cp .env.example .env
# Edit .env and set your BOT_TOKEN (and a strong POSTGRES_PASSWORD)
```

### 2. Build and start the stack with a single command

```bash
docker compose up -d --build
```

What happens automatically on startup:
1. **`db`** starts PostgreSQL 16 and waits until `pg_isready` reports healthy.
2. **`db-init`** runs `python -m analytics.load_csv` once: it creates the `routes` and `price_history` tables (if missing) and loads all `13,140` historical rows from `data/flight_price_history_2025.csv`. On subsequent restarts, `load_csv.py` detects existing records and exits without duplicating or wiping data.
3. **`bot`** waits until `db` is healthy and `db-init` completes successfully, then starts Telegram polling.

*(To trigger or inspect data loading manually at any time, run `docker compose run --rm db-init`.)*

### 3. Verify logs and test the bot

```bash
docker compose logs -f bot
```

Open your bot in Telegram, press **«✈️ Найти билет»**, and try a supported route (**Москва -> Санкт-Петербург** or **Санкт-Петербург -> Москва**) with a future departure date in `DD.MM.YY` or `DD.MM.YYYY` format (for example, `15.05.27`).

---

## Standalone CLI Buy-Window Evaluator

You can also evaluate a specific flight date and current ticket price directly against `data/flight_price_history_2025.csv` using the standalone `pandas` CLI tool:

```bash
python -m scripts.check_price --direction 1 --date 2027-05-15 --price 5500
```

- `--direction`: `1` (`MOW -> LED`) or `2` (`LED -> MOW`)
- `--date`: Target departure date (`YYYY-MM-DD`)
- `--price`: Optional current observed price in RUB for `p25`/`p75` comparison

The command outputs a JSON report containing `action` (`buy_now`, `wait`, `buy_if_fixed`, `low_data`), `recommended_buy_date`, `window_buy_dates`, and the full price quantile curve across lead-time buckets.

---

## Roadmap

- Expand historical pricing datasets beyond `MOW <-> LED` to additional domestic and international routes.
- Integrate the quantile- and holiday-aware algorithm from `scripts/buy_window.py` into the PostgreSQL-backed bot predictor.
- Add an automated scheduled price collector to continuously update `price_history` with live fares.
