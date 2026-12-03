# API Documentation

Interactive documentation is served automatically by FastAPI:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI JSON**: `http://localhost:8000/openapi.json`

All protected endpoints expect the header:

```http
Authorization: Bearer <access_token>
```

---

## Endpoints Summary

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/health` | No | Service, database, and AI provider health status |
| `POST` | `/auth/register` | No | Register a new user and issue JWT token |
| `POST` | `/auth/login` | No | Authenticate existing user and issue JWT token |
| `GET` | `/users/me` | JWT | Retrieve authenticated user profile & chat count |
| `POST` | `/chat/ask` | JWT | Submit a question to AI and save Q&A in PostgreSQL |
| `GET` | `/chat/history` | JWT | Retrieve paginated chat history for current user |
| `DELETE` | `/chat/history/{id}` | JWT | Delete a single chat record owned by current user |

---

## 1. Register User — `POST /auth/register`

**Request Body**
```json
{
  "username": "vignesh_dev",
  "email": "vignesh@example.com",
  "full_name": "Vigneshwaran",
  "password": "StrongPassword123!"
}
```

**Response (`201 Created`)**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 3600,
  "user": {
    "id": 1,
    "username": "vignesh_dev",
    "email": "vignesh@example.com",
    "full_name": "Vigneshwaran",
    "is_active": true,
    "created_at": "2026-12-03T05:45:00Z"
  }
}
```

---

## 2. Login — `POST /auth/login`

**Request Body**
```json
{
  "email": "vignesh@example.com",
  "password": "StrongPassword123!"
}
```

**Response (`200 OK`)** — Returns the same `TokenResponse` structure with a fresh JWT.

---

## 3. Get User Profile — `GET /users/me`

**Response (`200 OK`)**
```json
{
  "id": 1,
  "username": "vignesh_dev",
  "email": "vignesh@example.com",
  "full_name": "Vigneshwaran",
  "is_active": true,
  "created_at": "2026-12-03T05:45:00Z",
  "total_chats": 3
}
```

---

## 4. Ask AI Question — `POST /chat/ask`

**Request Body**
```json
{
  "question": "How does JWT authentication work in FastAPI?"
}
```

**Response (`201 Created`)**
```json
{
  "id": 12,
  "user_id": 1,
  "question": "How does JWT authentication work in FastAPI?",
  "answer": "FastAPI verifies the signed Bearer token on each protected request...",
  "provider": "openai",
  "model_used": "gpt-4o-mini",
  "created_at": "2026-12-03T05:46:10Z"
}
```

---

## 5. Retrieve Chat History — `GET /chat/history`

Query parameters:
- `limit` (default `50`, range `1..100`)
- `offset` (default `0`, `>= 0`)
- `order` (`asc` or `desc`, default `desc`)

**Response (`200 OK`)**
```json
{
  "items": [
    {
      "id": 12,
      "user_id": 1,
      "question": "How does JWT authentication work in FastAPI?",
      "answer": "FastAPI verifies the signed Bearer token...",
      "provider": "openai",
      "model_used": "gpt-4o-mini",
      "created_at": "2026-12-03T05:46:10Z"
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

---

## Standard Error Format

All error responses (`401`, `404`, `409`, `422`, `500`, `502`) follow:

```json
{
  "error": "validation_error",
  "message": "Request input validation failed.",
  "details": [
    {
      "field": "question",
      "message": "Value error, Question cannot be empty or whitespace only."
    }
  ],
  "status_code": 422
}
```
