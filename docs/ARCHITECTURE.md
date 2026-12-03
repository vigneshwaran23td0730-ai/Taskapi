# Architecture Overview

The **Mini AI Assistant** is structured as a decoupled three-tier web application:

```
+-------------------+        HTTP / JSON         +------------------------+        SQLAlchemy         +--------------------+
|   React + Vite    |  <---------------------->  |   FastAPI Backend      |  <--------------------->  |    PostgreSQL 16   |
|  (Nginx / SPA)    |    JWT Bearer Auth         |  (Uvicorn + Pydantic)  |    psycopg (v3)           |  users & chat_msgs |
+-------------------+                            +-----------+------------+                           +--------------------+
                                                             |
                                                             | HTTPS (httpx async)
                                                             v
                                                 +------------------------+
                                                 |  AI Provider Service   |
                                                 | OpenAI / Gemini / Mock |
                                                 +------------------------+
```

## Layer Breakdown

1. **Frontend (`frontend/`)**
   - Built with **React 18 + TypeScript + Vite**.
   - Handles registration/login, stores the JWT bearer token in `localStorage`, verifies active sessions via `GET /users/me`, submits prompts to `POST /chat/ask`, and displays persistent history from `GET /chat/history`.
   - In Docker, **Nginx** serves the production bundle on port `3000` and reverse-proxies `/api/*` requests to `backend:8000`, eliminating cross-origin friction.

2. **Backend API (`backend/app/`)**
   - **Routing (`routers/`)**: Separates concerns across `auth.py` (`/auth/register`, `/auth/login`), `users.py` (`/users/me`), and `chat.py` (`/chat/ask`, `/chat/history`).
   - **Validation (`schemas.py`)**: Uses Pydantic v2 schemas for strict input sanitization (email normalization, username pattern checks, password length, non-empty questions) and automatic Swagger/OpenAPI schema generation at `/docs`.
   - **Security (`security.py`, `dependencies.py`)**: Hashes passwords with `bcrypt` (12 rounds) and issues signed `HS256` JWT tokens via `PyJWT`. Protected routes extract and validate the active `User` through FastAPI's `HTTPBearer` dependency.
   - **AI Service (`services/ai_service.py`)**: Encapsulates async `httpx` calls to OpenAI (`/chat/completions`) or Google Gemini (`generateContent`), passing recent user turns for conversational continuity and mapping upstream failures into structured `502`/`429`/`504` responses. Includes a configurable local demo mode (`AI_PROVIDER=mock` or `auto` fallback) for offline testing.
   - **Error Handling (`exceptions.py`)**: Normalizes validation errors (`422`), HTTP errors, database errors (`500`), and AI provider errors into a single consistent JSON `ErrorResponse` format.

3. **Database (`database/schema.sql`, `models.py`)**
   - **PostgreSQL 16** stores two relational tables:
     - `users`: account credentials, profile metadata, and timestamps.
     - `chat_messages`: foreign-keyed (`user_id -> users.id ON DELETE CASCADE`) question/answer pairs, provider/model metadata, and composite index `(user_id, created_at DESC)` for fast paginated history queries.
