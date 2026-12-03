# Mini AI Assistant (FastAPI + PostgreSQL + React)

A full-stack **Mini AI Assistant** built with **Python**, **FastAPI**, **PostgreSQL**, **JWT Authentication**, **Docker**, and a **React + TypeScript** frontend.

## Features

- **User Registration & Login**: Password hashing with `bcrypt` and unique username/email enforcement.
- **JWT Authentication**: Stateless `HS256` Bearer token protection for user and chat endpoints.
- **AI Question Answering (`POST /chat/ask`)**: Supports **OpenAI**, **Google Gemini**, or a **free zero-key AI API** (`https://text.pollinations.ai/openai`, active automatically when no API key is configured) with offline fallback.
- **PostgreSQL Persistence**: Stores users and user-scoped Q&A chat history in PostgreSQL (`database/schema.sql`).
- **Chat History (`GET /chat/history`)**: Paginated, sortable (`asc`/`desc`) history retrieval + message deletion.
- **User Profile (`GET /users/me`)**: Returns authenticated user info and total chat count.
- **Validation & Error Handling**: Pydantic v2 validation and uniform JSON error payloads across all endpoints.
- **Swagger / OpenAPI Docs**: Interactive API documentation at `/docs` and `/redoc`.
- **Dockerized Full Stack**: Single `docker compose up --build` starts PostgreSQL, FastAPI backend, and React Nginx frontend.

---

## Project Structure

```text
Taskapi/
├── .env.example
├── docker-compose.yml
├── README.md
├── database/
│   └── schema.sql            # PostgreSQL DDL schema
├── docs/
│   ├── API.md                # Endpoint reference & sample payloads
│   └── ARCHITECTURE.md       # System architecture explanation
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py           # FastAPI entry point, CORS, Swagger, lifespan
│   │   ├── config.py         # Environment settings
│   │   ├── database.py       # SQLAlchemy engine & session management
│   │   ├── models.py         # User & ChatMessage ORM models
│   │   ├── schemas.py        # Pydantic v2 request/response models
│   │   ├── security.py       # bcrypt hashing & JWT helpers
│   │   ├── dependencies.py   # Bearer token user dependency
│   │   ├── exceptions.py     # Global structured error handlers
│   │   ├── services/
│   │   │   └── ai_service.py # OpenAI / Gemini / Mock AI provider client
│   │   └── routers/
│   │       ├── auth.py       # /auth/register, /auth/login
│   │       ├── users.py      # /users/me
│   │       └── chat.py       # /chat/ask, /chat/history
│   └── tests/                # Pytest suite
└── frontend/
    ├── Dockerfile
    ├── nginx.conf            # SPA hosting + /api reverse proxy
    ├── package.json
    └── src/                  # React + TypeScript UI
```

---

## Deploy Public Link on Render (1-Click with Free PostgreSQL)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/vigneshwaran23td0730-ai/Taskapi)

1. Click **Deploy to Render** above (or open [render.com](https://render.com) -> **New +** -> **Blueprint** -> select `vigneshwaran23td0730-ai/Taskapi`).
2. Render automatically reads [render.yaml](render.yaml) and [Dockerfile.render](Dockerfile.render) to provision:
   - A managed **PostgreSQL** database (`taskapi-db`)
   - The **FastAPI + React** web service with `JWT_SECRET_KEY` auto-generated and `ALLOW_FREE_AI=true`
3. Once live, share your public Render URL (`https://<your-app>.onrender.com`) — `/` opens the React UI and `/docs` opens Swagger!

---

## Quick Start with Docker (Recommended for Local)

1. **Clone the repository**
   ```bash
   git clone https://github.com/vigneshwaran23td0730-ai/Taskapi.git
   cd Taskapi
   ```

2. **Create `.env` from `.env.example`**
   ```bash
   cp .env.example .env
   ```
   Update `JWT_SECRET_KEY` and set either `OPENAI_API_KEY` or `GEMINI_API_KEY` (leave empty to test with the built-in local demo responder).

3. **Build and run all services**
   ```bash
   docker compose up --build
   ```

4. **Open the application**
   - **Frontend UI**: http://localhost:3000
   - **Swagger API Docs**: http://localhost:8000/docs
   - **Health Check**: http://localhost:8000/health

---

## Local Development Setup (Without Docker)

### 1. Database (PostgreSQL)

Create a PostgreSQL database and apply `database/schema.sql`:

```bash
createdb taskapi_db
psql -d taskapi_db -f database/schema.sql
```

> **Quick Local Testing Note:** If PostgreSQL is not installed locally, you can temporarily set `DATABASE_URL=sqlite:///./taskapi.db` in `.env` for local development.

### 2. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Backend runs at `http://localhost:8000` and Swagger UI at `http://localhost:8000/docs`.

### 3. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` (proxying `/api/*` to `http://127.0.0.1:8000`).

---

## Running Tests

```bash
cd backend
pytest -v
```

---

## Additional Documentation

- [Architecture Explanation](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [PostgreSQL Schema](database/schema.sql)
