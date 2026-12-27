# Krikbuzz Live

**Krikbuzz Live** is a mobile-first live cricket match centre built with Django, Django REST Framework, Django Channels, PostgreSQL, React, and Vite. It provides a continuously simulated demo match, live ball-by-ball updates, reconnect replay, predictions, a fan leaderboard, moderated chat, AI commentary, match Q&A, history, scorecards, and an innings summary.

**Live demo:** https://krikbuzz-f3xu.onrender.com/

## Features

- **Live scoreboard and feed:** runs, wickets, overs, run rate, batter/bowler information, and chase details update with each delivery.
- **Continuous demo match:** match ID `demo`; the simulator runs repeatedly, finishing innings/matches and starting the next match cycle.
- **WebSocket delivery:** broadcasts balls to connected clients, with sequence numbers and replay after reconnect.
- **Authentication:** email/password signup and login using Bearer tokens; fan and admin roles.
- **Predictions:** select `0-5`, `6-10`, or `11+` runs for an upcoming over. Predictions lock when that over starts, are unique per user/over, and score 10 points for an exact bucket or 3 for an adjacent bucket.
- **Leaderboard:** ranks fans by prediction points.
- **Fan chat:** authenticated posting, recent-message feed, 5-message/10-second rate limit, and AI plus blocklist moderation. Rejected abusive messages return HTTP `422`.
- **AI commentary:** short commentary is generated asynchronously in batches after balls are broadcast. The LLM is instructed to use only delivery facts; invalid or unavailable output falls back to a deterministic line.
- **Ask the Match:** supported questions are answered from stored match data; unsupported or ungrounded questions receive a refusal.
- **History and scorecards:** past demo match cycles and innings batting/bowling details.
- **Innings summary:** summary and three computed highlights for the latest completed innings.
- **Voice Ask:** browser speech-recognition support where available; browser support varies.
- **Responsive UI:** mobile-first React interface with live, predict, chat, ask, and history views.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Backend/API | Python, Django, Django REST Framework |
| Realtime | Django Channels, ASGI, Daphne, WebSockets |
| Database | PostgreSQL |
| Authentication | Django custom user model, DRF token authentication with `Bearer` header |
| AI provider interface | OpenAI-compatible chat-completions endpoint configured by environment variables |
| Deployment | Render web service + Render PostgreSQL |

## Project structure

```text
krikbuzz/
├── config/
│   ├── settings.py       # Django, database, REST, Channels and static settings
│   ├── urls.py           # HTTP API routes
│   ├── asgi.py           # ASGI application and WebSocket routing
│   └── wsgi.py
├── core/
│   ├── models.py         # User, Match, Ball, Prediction, ChatMessage
│   ├── auth.py           # Bearer token authentication
│   ├── views.py           # Health, signup, login
│   ├── match_views.py    # Match listing, ball replay, admin simulation
│   ├── consumers.py      # WebSocket client and replay
│   ├── simulator.py      # Demo ball generation, match progression, broadcast
│   ├── replay.py         # Ordered historical ball replay
│   ├── scoring.py        # Legal-ball counting, score/run-rate and prediction points
│   ├── predictions.py    # Prediction validation, locking, scoring and leaderboard
│   ├── chat.py            # Chat API, rate limiting and moderation
│   ├── ai.py              # Commentary, match Q&A and summary logic
│   ├── llm.py             # External LLM HTTP client
│   ├── scorecard.py      # Match history and innings scorecards
│   └── migrations/       # Database schema migrations
├── frontend/
│   └── src/
│       ├── App.jsx       # Main UI and match centre tabs
│       ├── History.jsx   # Match history and scorecard display
│       ├── api.js        # HTTP API helper
│       └── useMatch.js   # WebSocket lifecycle, reconnect and live state
├── loadtest.py            # 50-client WebSocket smoke/load test
├── requirements.txt
├── render.yaml            # Render service and PostgreSQL blueprint
└── manage.py
```

## Run locally

### Prerequisites

- Python 3.13 (the Render blueprint currently specifies 3.13.7)
- Node.js and npm
- PostgreSQL
- An LLM provider endpoint and key for AI-generated output (optional; deterministic commentary fallback and data-based Q&A remain available)

### 1. Configure environment

Create a `.env` in the project root. Do not commit secrets.

```env
SECRET_KEY=replace-with-a-long-random-secret
DEBUG=1
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=krikbuzz
DB_USER=postgres
DB_PASSWORD=your-local-postgres-password
DB_HOST=localhost
DB_PORT=5432

# Optional AI provider (OpenAI-compatible chat completions)
LLM_URL=https://your-provider.example/v1/chat/completions
LLM_API_KEY=your-provider-key
LLM_MODEL=your-model-name

# Commentary batching delay, in seconds
COMMENTARY_INTERVAL=30
```

If `DATABASE_URL` is set, Django uses it instead of the individual `DB_*` values. `.env` is loaded by Django settings. Configure the database and environment before starting the server.

### 2. Install backend dependencies and migrate

```bash
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**
```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS/Linux**
```bash
source .venv/bin/activate
```

Then:

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py test
```

### 3. Build the frontend

```bash
cd frontend
npm install
npm run build
cd ..
```

Django/WhiteNoise serves the built frontend from `frontend/dist` when that directory exists.

### 4. Start the ASGI server

```bash
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

Open http://127.0.0.1:8000/

The simulator is started by the ASGI application and emits a new demo delivery approximately every 2.5 seconds. AI commentary is queued after the ball event so an LLM response does not hold up the live ball broadcast.

## API contract

All API paths are under `/api`. Signup and login return a token and user object. Send the token for protected routes as:

```http
Authorization: Bearer <token>
```

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/health` | Health check: `{"status":"ok"}` |
| `POST` | `/api/auth/signup` | Create fan account; JSON `{ "email", "password", "name" }` |
| `POST` | `/api/auth/login` | Login; JSON `{ "email", "password" }` |
| `GET` | `/api/matches` | Match list and latest sequence |
| `GET` | `/api/matches/:id/balls?since=<seq>` | Ordered balls after sequence |
| `POST` | `/api/matches/:id/simulate` | Admin-only manual simulation endpoint |
| `POST` | `/api/matches/:id/predictions` | Predict `{ "innings", "over", "bucket" }` |
| `GET` | `/api/matches/:id/leaderboard` | Prediction leaderboard |
| `GET` | `/api/matches/:id/chat` | Recent visible chat |
| `POST` | `/api/matches/:id/chat` | Post `{ "text" }`; requires Bearer token |
| `POST` | `/api/matches/:id/ask` | Ask `{ "question" }` about match data |
| `GET` | `/api/matches/demo/history` | Match-cycle history |
| `GET` | `/api/matches/demo/history/:cycle` | Match scorecard |
| `GET` | `/api/matches/demo/summary` | Latest completed innings summary/highlights |

WebSocket:

```text
/ws?matchId=demo&since=<last-seen-seq>
```

Messages are JSON. Ball messages use `type: "ball"` and an increasing integer `seq`; commentary and chat are separate message types.

## Deployment (Render)

The repository includes `render.yaml` for a Render web service and PostgreSQL database.

1. Push the project to a Git repository.
2. In Render, create a Blueprint from the repository or create the PostgreSQL database and web service using the blueprint.
3. Confirm environment variables are configured. Render generates `SECRET_KEY` and supplies `DATABASE_URL`; configure `LLM_URL`, `LLM_API_KEY`, and `LLM_MODEL` if AI provider access is wanted.
4. Deploy and wait for the build/migrations to finish.
5. Check `https://krikbuzz-f3xu.onrender.com/api/health` (or your own service URL) returns `{"status":"ok"}`.
6. Test signup/login, live feed, reconnect, prediction, leaderboard, chat/moderation, Ask, history, and mobile layout.

The Render build command installs Python requirements, installs/builds the frontend, and runs migrations. The start command runs Daphne against `config.asgi:application`.

## WebSocket smoke/load test

Install the test dependency if needed:

```bash
pip install websockets
```

Run against the deployed app:

```bash
python loadtest.py https://krikbuzz-f3xu.onrender.com
```

The script opens 50 WebSocket clients for a 20-second observation window and reports the number of balls seen and the count delivered to all clients. It also reports the maximum time spread between clients for balls received by all 50. This is a smoke/load test, not a complete benchmark or proof of the 1-second SLA under all conditions.

## Important implementation notes

- The current Channels layer is **in-memory**. It supports a single service process/instance; Redis-backed multi-instance fan-out is not implemented.
- The demo match is synthetic and simplified. Batter strike rotation, full cricket rules, and real match data integration are not intended in this demo simulator.
- The database retains only the most recent three match cycles of ball records. History/summary features operate on retained records.
- The simulator emits deliveries on a roughly 2.5-second loop; a single delivery can include an extra (wide/no-ball) and therefore does not always advance the legal-ball count.
- Voice Ask depends on the browser's speech-recognition API and is not universally supported.
- The AI endpoint is expected to be compatible with a chat-completions request/response shape. AI output is checked/fallback-protected in commentary and the Ask feature uses code to calculate factual answers.
- Free Render services may sleep or have limited resources, which can affect cold-start and timing results.

## Security

- Keep `.env`, database URLs, provider keys, and production secrets out of source control.
- `DEBUG` should be disabled in production.
- Use HTTPS in production; the deployed WebSocket client switches to `wss` when the page is served over HTTPS.
- Signup creates fan accounts. The simulator endpoint checks the user's admin role on the server.
- Do not treat the demo moderation blocklist or AI checks as a complete production trust-and-safety system.
