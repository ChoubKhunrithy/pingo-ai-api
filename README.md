# Pingo AI — Backend API

FastAPI + SQLAlchemy backend for the Pingo AI language-learning app (matches
the Flutter/GetX client: onboarding → paywall → auth → home → scenarios →
conversation → summary).

## Stack

- **FastAPI** — async web framework
- **SQLAlchemy 2.0** — ORM (SQLite for dev, swap to Postgres for prod)
- **JWT** (python-jose) — access + refresh tokens
- **bcrypt** — password hashing
- **httpx** — outbound calls to AI provider / Apple / Google
- Pluggable **AI service** — uses a real OpenAI-compatible endpoint if
  `AI_PROVIDER_API_KEY` is set, otherwise falls back to deterministic mock
  dialogue so the whole API runs with zero external dependencies.

## Quick Start

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env            # edit values as needed

uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** for interactive Swagger UI (auto-generated
from the code — every endpoint below is documented and testable there).

On first run, tables are auto-created and the 14 scenarios are seeded
automatically (see `app/db/seed.py`) — no manual migration step needed for dev.

For production, use Alembic migrations instead of `create_all` and switch
`DATABASE_URL` to Postgres.

## Project Structure

```
app/
├── main.py                    # FastAPI app, lifespan, CORS, seed on startup
├── core/
│   ├── config.py               # Settings (env vars via pydantic-settings)
│   └── security.py             # bcrypt hashing + JWT create/decode
├── db/
│   ├── base.py                 # SQLAlchemy declarative Base
│   ├── session.py               # Engine + get_db() dependency
│   └── seed.py                  # Seeds the 14 Pingo scenarios
├── models/                     # SQLAlchemy ORM models
│   ├── user.py
│   ├── subscription.py
│   ├── scenario.py
│   └── message.py              # ConversationSession + Message
├── schemas/                    # Pydantic request/response models
│   ├── auth.py / user.py / scenario.py / conversation.py / subscription.py
├── services/
│   ├── ai_service.py           # Chat logic (real AI or mock fallback)
│   ├── apple_iap.py            # App Store receipt verification
│   └── google_iap.py           # Play Store purchase verification
└── api/
    ├── deps.py                 # get_current_user / get_current_pro_user
    ├── router.py                # Aggregates all routers
    └── routes/
        ├── auth.py             # register, login, social, refresh
        ├── users.py            # profile, onboarding, update, delete
        ├── scenarios.py        # list/search/filter, premium-lock
        ├── conversations.py    # start / chat / end / history
        └── subscriptions.py    # Apple + Google IAP verify, cancel
```

## API Endpoints

| Method | Path                                       | Auth | Description                          |
|--------|---------------------------------------------|------|---------------------------------------|
| POST   | `/api/v1/auth/register`                    | —    | Create account, returns JWT pair      |
| POST   | `/api/v1/auth/login`                       | —    | Email/password login                  |
| POST   | `/api/v1/auth/social`                      | —    | Google/Apple social login             |
| POST   | `/api/v1/auth/refresh`                     | —    | Exchange refresh token for new pair   |
| GET    | `/api/v1/users/me`                         | ✅   | Current user profile                  |
| PUT    | `/api/v1/users/me`                         | ✅   | Update profile fields                 |
| POST   | `/api/v1/users/me/onboarding`              | ✅   | Save onboarding selections            |
| DELETE | `/api/v1/users/me`                         | ✅   | Delete account                        |
| GET    | `/api/v1/scenarios`                        | —    | List scenarios (search/category)      |
| GET    | `/api/v1/scenarios/{id}`                   | ✅   | Get one (402 if premium & not Pro)    |
| POST   | `/api/v1/conversations/start`              | ✅   | Start session, get opening AI message |
| POST   | `/api/v1/conversations/{id}/messages`      | ✅   | Send message, get AI reply            |
| POST   | `/api/v1/conversations/{id}/end`           | ✅   | End session → mastery score & feedback|
| GET    | `/api/v1/conversations/history`            | ✅   | Past completed sessions               |
| GET    | `/api/v1/conversations/{id}/messages`      | ✅   | Full transcript of a session          |
| GET    | `/api/v1/subscriptions/me`                 | ✅   | Current subscription status           |
| POST   | `/api/v1/subscriptions/verify/apple`       | ✅   | Verify App Store receipt              |
| POST   | `/api/v1/subscriptions/verify/google`      | ✅   | Verify Play Store purchase            |
| POST   | `/api/v1/subscriptions/cancel`             | ✅   | Mark local record cancelled           |

All ✅ routes require `Authorization: Bearer <access_token>`.

## Connecting the Flutter App

In the GetX app, replace mock API calls in the Dio-based repository layer with
calls to these endpoints, e.g.:

```dart
// lib/app/data/services/api_service.dart
class ApiService {
  final Dio _dio = Dio(BaseOptions(baseUrl: 'http://localhost:8000/api/v1'));

  Future<Response> login(String email, String password) => _dio.post(
    '/auth/login',
    data: {'email': email, 'password': password},
  );

  Future<Response> startConversation(String scenarioId) => _dio.post(
    '/conversations/start',
    data: {'scenario_id': scenarioId},
    options: Options(headers: {'Authorization': 'Bearer $accessToken'}),
  );
  // ...
}
```

Store `access_token`/`refresh_token` from `TokenResponse` in `GetStorage`,
attach the access token via a Dio interceptor, and refresh on 401 using
`/auth/refresh`.

## Enabling a Real AI Model

Set in `.env`:
```
AI_PROVIDER_API_KEY=sk-...
AI_PROVIDER_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
```
Any OpenAI-compatible `/chat/completions` endpoint works (OpenAI, Azure OpenAI
gateway, local vLLM/Ollama proxy, etc). If unset or the call fails, the API
gracefully falls back to the built-in mock dialogue — nothing breaks.

## IAP Verification Setup

**Apple**: set `APPLE_SHARED_SECRET` (from App Store Connect → your app → App
Information → App-Specific Shared Secret).

**Google**: create a service account with access to the Play Console API,
download its JSON key, set `GOOGLE_SERVICE_ACCOUNT_JSON_PATH` and
`GOOGLE_PLAY_PACKAGE_NAME`, and `pip install google-api-python-client google-auth`.

## Notes on This Being a Portfolio/Learning Build

- Password hashing uses `bcrypt` directly (not `passlib`) to sidestep a known
  passlib/bcrypt 5.x compatibility bug.
- Dev DB is SQLite for zero-setup running; swap `DATABASE_URL` to Postgres and
  add Alembic migrations before shipping to production.
- Social login trusts the client-provided token contents for simplicity —
  in production, verify Google/Apple ID tokens server-side against their
  public JWKS before trusting the email/name.
