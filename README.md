# QuantLab

**Multi-Market Quantitative Trading Research & Simulation Platform**

QuantLab is a professional-grade platform designed to backtest trading strategies, perform Monte Carlo simulations, analyse financial risk, and evaluate proprietary trading firm challenges. It supports Forex, Gold, Silver, Cryptocurrency, Indices, and Stocks with historical market data.

---

## Features

### Current (v0.1 — Foundation)
- 🎨 Premium dark-themed trading dashboard with 10 navigation sections
- 📊 Interactive charts with Plotly
- 📁 Market data import (CSV & Excel) with comprehensive validation
- 🔐 JWT authentication (register, login, token refresh)
- 🗄️ PostgreSQL database with full schema for strategies, backtests, and simulations
- ⚙️ Background task infrastructure (Redis + Celery)
- 🐳 Docker Compose for one-command setup
- ✅ Automated test suite

### Planned
- Strategy builder and backtesting engine
- Monte Carlo simulation with configurable parameters
- Prop firm challenge simulator
- Risk analysis and metrics
- Strategy comparison tools
- Report generation and export
- External market data API integrations

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15, TypeScript, Tailwind CSS, Plotly |
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL 16 |
| Cache/Queue | Redis 7, Celery |
| Storage | Parquet (Apache Arrow) |
| Testing | Pytest, Playwright |
| Deployment | Docker, Docker Compose |

---

## Quick Start

### Prerequisites
- [Node.js](https://nodejs.org/) ≥ 20
- [Python](https://www.python.org/) ≥ 3.11
- [Docker](https://www.docker.com/) & Docker Compose
- [Git](https://git-scm.com/)

### Option 1: Docker Compose (Recommended)

```bash
# Clone the repository
git clone https://github.com/Dnosa/QuantLab-Monte-Carlo-Algorithmic-Trading-Backtesting-Simulator.git
cd QuantLab-Monte-Carlo-Algorithmic-Trading-Backtesting-Simulator

# Configure environment
cp .env.example .env
# Edit .env with your settings

# Start all services
docker-compose up -d --build

# Access the application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000/api/v1/health
```

### Option 2: Local Development

#### Backend

```bash
cd backend

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp ../.env.example ../.env
# Edit .env — ensure DATABASE_URL and REDIS_URL are set

# Run database migrations
alembic upgrade head

# Start the backend
uvicorn app.main:app --reload --port 8000
```

#### Frontend

```bash
cd frontend

# Install dependencies
npm install

# Start the frontend
npm run dev
```

#### Database & Redis (via Docker)

```bash
# Start only PostgreSQL and Redis
docker-compose up -d postgres redis
```

---

## Project Structure

```
quantlab/
├── frontend/              # Next.js 15 application
│   ├── src/
│   │   ├── app/           # App Router pages
│   │   ├── components/    # Reusable UI components
│   │   └── lib/           # Utilities and API client
│   └── package.json
├── backend/               # FastAPI application
│   ├── app/
│   │   ├── api/v1/        # API endpoints
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── schemas/       # Pydantic validation schemas
│   │   ├── services/      # Business logic
│   │   ├── tasks/         # Celery background tasks
│   │   └── utils/         # Logging, security utilities
│   ├── alembic/           # Database migrations
│   ├── tests/             # Backend test suite
│   └── requirements.txt
├── docker/                # Dockerfiles
├── docs/                  # Documentation
├── data/                  # Market data storage (gitignored)
│   ├── uploads/           # Raw uploaded files
│   └── parquet/           # Processed Parquet files
├── docker-compose.yml     # Multi-service orchestration
├── .env.example           # Environment variable template
└── README.md
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/health` | Health check |
| `POST` | `/api/v1/auth/register` | Register new user |
| `POST` | `/api/v1/auth/login` | Login and get JWT tokens |
| `GET` | `/api/v1/auth/me` | Get current user profile |
| `POST` | `/api/v1/auth/refresh` | Refresh access token |
| `POST` | `/api/v1/market-data/upload` | Upload CSV/Excel market data |
| `GET` | `/api/v1/market-data/datasets` | List user's datasets |
| `GET` | `/api/v1/market-data/datasets/{id}` | Get dataset details |
| `DELETE` | `/api/v1/market-data/datasets/{id}` | Delete a dataset |
| `POST` | `/api/v1/backtests/run` | Run a backtest on a validated dataset (SMA crossover) |
| `GET` | `/api/v1/backtests` | List your backtest runs |
| `GET` | `/api/v1/backtests/{id}` | Run details: metrics, equity curve, assumptions |
| `GET` | `/api/v1/backtests/{id}/trades` | Trades of a run |
| `POST` | `/api/v1/monte-carlo/run` | Monte Carlo (bootstrap/shuffle) over a run's trades |
| `GET` | `/api/v1/monte-carlo/{id}` | Get a Monte Carlo run |
| `POST` | `/api/v1/prop-firm/profiles` | Create a challenge profile with your own rules |
| `GET` | `/api/v1/prop-firm/profiles` | List your challenge profiles |
| `DELETE` | `/api/v1/prop-firm/profiles/{id}` | Delete a profile |
| `POST` | `/api/v1/prop-firm/simulate` | Replay a backtest's trades against a profile + Monte Carlo pass probability |
| `GET` | `/api/v1/prop-firm/simulations` | List challenge simulations |
| `GET` | `/api/v1/prop-firm/simulations/{id}` | Get a challenge simulation |
| `GET` | `/api/v1/tasks/{task_id}` | Get background task status |

---

## Testing

```bash
# Backend unit + API tests (SQLite in-memory; no services needed)
cd backend
pytest -v

# Frontend: type-check, lint, and Playwright (starts its own FastAPI on SQLite + a production build)
cd frontend
npx tsc --noEmit
npm run lint
npx playwright install chromium   # first time only
npm run test:e2e

# Live check of the real stack (PostgreSQL + Redis + containers)
docker compose up -d --build
python backend/scripts/smoke_postgres.py http://localhost:8000
```

### Database migrations

```bash
cd backend
# DATABASE_URL must point at PostgreSQL (docker compose up -d postgres redis)
alembic upgrade head
alembic check        # fails if the models and migrations have drifted apart
```

### Background tasks

The Celery worker must consume every queue named in `backend/app/tasks/celery_app.py`
(`backtests`, `monte_carlo`, `optimization`, `reports`); `docker-compose.yml` already does.
`run_optimization` and `generate_report` are not implemented yet and fail explicitly.

### Prop-firm simulator assumptions

Challenge rules are user-defined (QuantLab does not ship any firm's rulebook). Trades are applied when they close using their backtest return on equity; only realised P&L is checked (no floating drawdown, so results are optimistic). Days are UTC calendar days from the first trade. Paths that run out of trades before passing or breaching are reported as `incomplete`, never as passes.

### Modelling assumptions

Signals use the bar close and fill at the next bar's open; slippage is a proportional adverse
move per fill; commission is a rate on notional; no leverage, margin, financing or spread.
Sharpe/Sortino are annualised with `trading_days_per_year` (default 252; use 365 for crypto).
Every backtest response lists its assumptions and warnings (e.g. too few trades).
---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'Add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

---

## License

This project is proprietary. All rights reserved.

---

## Author

**Dnosa** — [GitHub](https://github.com/Dnosa)
