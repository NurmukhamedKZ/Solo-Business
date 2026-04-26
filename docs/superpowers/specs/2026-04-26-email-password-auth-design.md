# Email/Password Auth — Design Spec

**Date:** 2026-04-26  
**Status:** Approved

## Overview

Replace the static `DASHBOARD_AUTH_TOKEN` env-var auth with proper email/password registration and login. Multi-user system where each user owns their projects (isolated by `owner_id`). Auth uses JWT stored in an HttpOnly cookie (`SameSite=Lax`, 7-day TTL).

---

## Database

### New table: `users`

| Column | Type | Notes |
|--------|------|-------|
| id | UUID PK | default uuid4 |
| email | VARCHAR(255) UNIQUE NOT NULL | |
| hashed_password | TEXT NOT NULL | bcrypt via passlib |
| created_at | TIMESTAMP WITH TIME ZONE | server_default now() |

### Changed table: `projects`

- Add `owner_id UUID NOT NULL FK → users.id`
- All queries on `/api/projects/` filter by `owner_id = current_user.id`

### Migration strategy

- Delete all existing Alembic migration files
- Create single `001_initial.py` that creates all tables from scratch (users, projects, agent_runs, drafts, utm_links, clicks, ceo_inputs, research_seen)
- Fresh deploy: `docker compose down -v && alembic upgrade head`

### Removed

- `dashboard_auth_token` field removed from `Settings`
- `DASHBOARD_AUTH_TOKEN` removed from `.env.example` and `.env`

---

## Backend (FastAPI)

### New dependencies

- `python-jose[cryptography]` — JWT encode/decode
- `passlib[bcrypt]` — password hashing

### New config fields in `Settings`

- `secret_key: str` — used to sign JWTs (required, no default)
- `jwt_expire_days: int = 7`

### New router: `apps/dashboard/api/auth_router.py`

| Method | Path | Body | Response |
|--------|------|------|----------|
| POST | `/api/auth/register` | `{email, password}` | `{ok: true}` + sets JWT cookie |
| POST | `/api/auth/login` | `{email, password}` | `{ok: true}` + sets JWT cookie |
| POST | `/api/auth/logout` | — | `{ok: true}` + clears cookie |
| GET | `/api/auth/me` | — | `{id, email}` |

Cookie spec: `access_token`, HttpOnly, SameSite=Lax, Secure=False (dev), path=`/`.

### Auth dependency

`apps/dashboard/api/auth.py` — replace `require_bearer` with `require_user`:

```python
async def require_user(request: Request) -> User:
    token = request.cookies.get("access_token")
    # decode JWT → user_id → load User from DB → return
    # raise 401 if missing/invalid/expired
```

All existing routers (drafts, projects, memory, analytics, runs, onboarding) replace `Depends(require_bearer)` with `Depends(require_user)`.

### Project ownership enforcement

- `GET /api/projects` — returns only projects where `owner_id = user.id`
- All `/api/projects/{slug}/...` endpoints — verify `project.owner_id == user.id`, raise 403 if not
- `POST /api/projects` — sets `owner_id = user.id`

---

## Frontend (Next.js)

### `app/login/page.tsx` — rewrite

- Fields: `email` (type=email), `password` (type=password)
- Submit: `POST /api/auth/login` with `credentials: 'include'`
- On success: redirect to `/projects`
- Link: "Нет аккаунта? Зарегистрироваться" → `/register`

### `app/register/page.tsx` — new page

- Fields: `email`, `password`, `confirmPassword`
- Client-side validation: passwords match
- Submit: `POST /api/auth/register` with `credentials: 'include'`
- On success: redirect to `/projects`
- Link: "Уже есть аккаунт? Войти" → `/login`

### `lib/api.ts` — changes

- Remove: `setToken()`, `hasToken()`, `getToken()`, `localStorage` usage
- Add `credentials: 'include'` to all `apiFetch` calls
- Add: `api.login(email, password)`, `api.register(email, password)`, `api.logout()`
- On 401 response in `apiFetch`: redirect to `/login`

### `app/(dashboard)/layout.tsx` — route guard

- Call `GET /api/auth/me` (server-side or client-side)
- If 401 → redirect to `/login`

---

## Security Notes

- Passwords hashed with bcrypt (cost factor 12)
- JWT signed with HS256 using `SECRET_KEY`
- HttpOnly cookie prevents JS access
- SameSite=Lax prevents CSRF for cross-site POST requests
- No token stored in localStorage anywhere

---

## Testing

- Unit: JWT encode/decode, password hashing
- Integration: register → login → access protected route → logout → 401
- Integration: user A cannot access user B's projects (403)
- Update all existing integration tests: replace `Authorization: Bearer` header with cookie setup via `/api/auth/login`
