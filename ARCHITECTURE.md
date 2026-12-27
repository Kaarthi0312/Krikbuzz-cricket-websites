# Krikbuzz Live — Architecture

## 1. System overview

Krikbuzz Live is a single Django application serving a built React frontend, HTTP API, and WebSocket endpoint. Django runs under ASGI via Daphne. PostgreSQL stores users and match-related records. Django Channels broadcasts live events to connected clients. A background-style simulator loop creates the demo match deliveries, while AI tasks are queued asynchronously from the live-delivery path.

```mermaid
flowchart TB
    Fan[Fan browser / mobile]
    React[React + Vite frontend]
    API[Django REST Framework API]
    ASGI[Daphne / Django ASGI]
    WS[Django Channels WebSocket consumer]
    Sim[Demo match simulator loop]
    DB[(PostgreSQL)]
    LLM[External LLM API]

    Fan --> React
    React -->|HTTP /api/*| API
    React -->|WS /ws?matchId=demo&since=seq| WS
    API --> ASGI
    WS --> ASGI
    ASGI --> Sim
    API --> DB
    Sim --> DB
    Sim -->|ball group event| WS
    WS -->|ball / commentary / chat JSON| React
    Sim -. queue commentary .-> AI[AI commentary / Ask / moderation]
    AI --> LLM
    AI --> DB
    API --> DB
```

### Main runtime flows

1. The ASGI application starts the demo simulator loop.
2. The simulator generates a delivery, calculates its score context, stores it in PostgreSQL, scores any completed-over predictions, and returns the event payload.
3. The simulator broadcasts the ball event to the match's Channels group.
4. The WebSocket consumer sends the event to each connected client, suppressing sequence duplicates.
5. Commentary work is queued after ball publication; the LLM call and commentary publication happen separately from the ball broadcast.
6. React updates its scorecard/feed from WebSocket messages. If disconnected, it reconnects with its latest received sequence and asks the server to replay later balls.

## 2. Components and responsibilities

### Frontend (`frontend/`)

| File | Responsibility |
|---|---|
| `src/App.jsx` | Main match centre, live scoreboard, tabs, login/signup, prediction form, chat, Ask, commentary feed and summary display |
| `src/useMatch.js` | Fetches match metadata and chat, opens WebSocket, tracks last `seq`, handles ball/commentary/chat events, reconnects with exponential backoff plus jitter |
| `src/api.js` | Fetch wrapper, JSON handling, Bearer token header, HTTP error conversion |
| `src/History.jsx` | Match history navigation and scorecard tables |
| `src/style.css` | Responsive visual design and accessibility-oriented styling |

The browser stores the auth session in `localStorage`. The frontend selects `ws://` or `wss://` according to the page protocol.

### Backend (`config/`, `core/`)

| Module | Responsibility |
|---|---|
| `config/settings.py` | Django settings, environment variables, PostgreSQL connection, REST authentication defaults, Channels layer and static frontend serving |
| `config/asgi.py` | ASGI HTTP/WebSocket application and routing; simulator startup |
| `config/urls.py` | REST endpoint routing |
| `core/models.py` | Custom email-based User and Match, Ball, Prediction, ChatMessage models |
| `core/auth.py` | DRF token authentication using the `Bearer` header |
| `core/views.py` | Health, signup, login, session token response |
| `core/match_views.py` | Match listing, ball replay API, admin-only manual simulation |
| `core/simulator.py` | Random demo deliveries, innings/match progression, persistence, prediction scoring and Channels fan-out |
| `core/scoring.py` | Legal-ball logic, innings totals, wickets, overs, run rate, prediction scoring |
| `core/replay.py` | Reconstructs the event payload for each persisted ball after a requested sequence |
| `core/consumers.py` | WebSocket match group join, replay on connection, ordered live delivery and duplicate suppression |
| `core/predictions.py` | Prediction validation, over locking, uniqueness and leaderboard aggregation |
| `core/chat.py` | Chat retrieval/posting, per-user rate limit, blocklist and LLM moderation, event broadcast |
| `core/ai.py` | Batched commentary, data-grounded match question intent/answer, innings summary and highlights |
| `core/llm.py` | HTTP client for configured chat-completions-compatible provider |
| `core/scorecard.py` | Batting/bowling scorecard and recent match-cycle history |

## 3. Data model

```mermaid
erDiagram
    USER ||--o{ PREDICTION : submits
    USER ||--o{ CHATMESSAGE : writes
    MATCH ||--o{ BALL : contains
    MATCH ||--o{ PREDICTION : receives
    MATCH ||--o{ CHATMESSAGE : contains

    USER {
        int id PK
        string email UK
        string name
        string role
        bool is_staff
        bool is_superuser
    }
    MATCH {
        string id PK
        string title
    }
    BALL {
        int id PK
        string match_id FK
        int seq
        int cycle
        int innings
        int over
        int runs
        string extra
        bool wicket
        string batter
        string bowler
        string commentary
    }
    PREDICTION {
        int id PK
        string match_id FK
        int user_id FK
        int cycle
        int innings
        int over
        string bucket
        int points
    }
    CHATMESSAGE {
        int id PK
        string match_id FK
        int user_id FK
        string text
        bool visible
        datetime created
    }
```

### Model constraints and retention

- `Ball` has a unique constraint on `(match, seq)`.
- `Prediction` has a unique constraint on `(match, user, cycle, innings, over)`, enforcing one prediction per fan for an over.
- `User.email` is unique; the custom user model uses email as the login identifier.
- Chat messages are stored with `visible=False` until moderation passes.
- The simulator deletes ball rows from cycles older than the latest three cycles. Sequence numbers continue increasing for the match.
- Predictions and chat are not pruned by the ball-retention code.

## 4. Live event and reconnect protocol

### Ball event

A ball event is a JSON object containing:

- `type: "ball"`
- `seq`: monotonically increasing integer per match
- `cycle`, `innings`, `over`
- `runs`, `extra`, `wicket`
- `batter`, `bowler`, `commentary`
- `score`: calculated innings totals, wickets, legal overs and run rate
- `batting`, `bowling`
- `chase`: target, runs needed and legal balls remaining when in the second innings

### Initial connection

The client opens:

```text
/ws?matchId=demo&since=<last-seq>
```

The consumer:

1. Validates the match ID shape and reads the requested sequence.
2. Joins the Channels group before accepting/sending replay, so live broadcasts are not missed during replay setup.
3. Accepts the socket.
4. Queries persisted balls with sequence greater than `since`, orders them by sequence, reconstructs score-at-that-ball payloads, and sends them.
5. Sends live events only when `seq` is greater than the consumer's last sent sequence, preventing replay/live duplicates.

The frontend retains the latest received `seq` and reconnects using it. On a fresh page load, it starts from a recent sequence window (up to 30 prior balls) to populate the current feed; the WebSocket replay mechanism itself supports any requested sequence that remains in stored history.

### HTTP replay

`GET /api/matches/:id/balls?since=N` returns persisted balls with `seq > N`, ordered ascending, with the score context reconstructed for each ball.

### Retention boundary

Only the latest three match cycles are stored in the ball table. A reconnect request for an older sequence than retained records cannot replay deleted balls; clients should treat the retained event window as the available replay horizon.

## 5. Simulator and scoring

The simulator loop calls the ball-generation function repeatedly with an approximately 2.5-second delay.

- Creates/updates the `demo` match record.
- Uses synthetic teams and player squads; team selection is deterministic by match cycle, while delivery outcomes are random.
- Simulates wides and no-balls as extras; these do not count as legal balls.
- Advances innings at 20 legal overs, 10 wickets, or a successful chase.
- Starts the next match cycle after the second innings completes.
- Uses a database transaction and row lock around the match write to serialize simulator updates.
- Computes run rate from runs and legal balls.
- Scores predictions when an over is completed or the innings ends.

The simulator is intentionally a simplified cricket model; it does not implement complete strike rotation or all match-rule nuances.

## 6. Predictions

Request body:

```json
{
  "innings": 1,
  "over": 2,
  "bucket": "6-10"
}
```

Allowed buckets: `0-5`, `6-10`, `11+`.

- The API requires authentication.
- The simulator and prediction endpoint lock the Match row to coordinate over start and prediction submission.
- A prediction is rejected with `409` if the requested over has already started or if the user already submitted one.
- After an over ends, its total runs map to a bucket:
  - `0–5` → first bucket
  - `6–10` → second bucket
  - `11+` → third bucket
- Exact bucket: 10 points; adjacent bucket: 3 points; non-adjacent: 0.
- Leaderboard totals points and exact predictions, then returns up to 50 users.

## 7. Chat and moderation

1. Fan submits text to `POST /api/matches/:id/chat` with Bearer authentication.
2. The backend validates a non-empty message up to 300 characters.
3. A transaction locks the user and enforces at most 5 stored message attempts in a rolling 10-second window.
4. A local blocklist rejects selected abusive terms immediately.
5. Otherwise, the configured LLM is asked to return `ALLOW` or `BLOCK`.
6. Blocked content returns `422` and is not marked visible or broadcast.
7. Allowed content is marked visible, persisted, and broadcast to the match Channels group.
8. `GET` returns the latest 50 visible messages.

If the LLM is not configured or fails, the current moderation code does not automatically treat the message as blocked unless the local blocklist matches; this is a demo implementation and should be strengthened before production use.

## 8. AI boundaries and fallback behavior

### Commentary

- Ball data is added to a pending queue after the ball event is broadcast.
- Commentary is batched (up to 20 balls per provider request) after `COMMENTARY_INTERVAL`.
- Prompt instructions limit commentary to provided ball facts and disallow unsupported shot/fielding descriptions.
- The returned text is checked for length and unsupported numeric claims.
- If the provider is unavailable or output fails validation, a deterministic template is used.
- Commentary is saved to the Ball record and published as a `commentary` event keyed by `seq`.

### Ask the Match

- LLM classifies a question into a supported intent; code calculates the response from stored ball data.
- Supported areas include score, named team score, target/chase, run rate, top scorer, top bowler, and named-player runs/wickets.
- Unsupported question types, unknown players, questions with unsupported over/ball filters, or missing match data are refused rather than answered with a guess.
- The LLM does not calculate the numeric match answer.

### Innings summary

- The backend derives top batter, leading bowler, and most expensive over from scorecard data.
- The LLM is asked to summarize only those facts.
- If the response fails validation, a deterministic scoreline summary is used.
- Summary/highlights are cached in process memory.

### Provider configuration

The LLM client expects an OpenAI-compatible chat-completions HTTP API and reads:

- `LLM_URL`
- `LLM_API_KEY`
- `LLM_MODEL`

Calls use a timeout. Provider failures are logged and return no generated text, allowing feature-specific fallback behavior.

## 9. API and WebSocket surface

| Method | Route | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health` | Public | Health status |
| POST | `/api/auth/signup` | Public | Register fan |
| POST | `/api/auth/login` | Public | Login and token |
| GET | `/api/matches` | Public | Match list/current sequence |
| GET | `/api/matches/:id/balls?since=N` | Public | Ball replay |
| POST | `/api/matches/:id/simulate` | Admin | Manual demo delivery |
| POST | `/api/matches/:id/predictions` | Fan token | Submit prediction |
| GET | `/api/matches/:id/leaderboard` | Public | Leaderboard |
| GET | `/api/matches/:id/chat` | Public | Recent visible chat |
| POST | `/api/matches/:id/chat` | Fan token | Moderated chat post |
| POST | `/api/matches/:id/ask` | Default auth | Ask a match-data question |
| GET | `/api/matches/demo/history` | Public | Recent match cycles |
| GET | `/api/matches/demo/history/:cycle` | Public | Detailed scorecard |
| GET | `/api/matches/demo/summary` | Public | Summary/highlights |
| WS | `/ws?matchId=demo&since=N` | Currently no socket auth | Live balls, commentary and chat |

## 10. Deployment and configuration

### Render

`render.yaml` defines:

- Render PostgreSQL database
- Python web service
- Build: install requirements, install/build frontend, run migrations
- Start: Daphne ASGI server on Render's `$PORT`
- Health check: `/api/health`
- Environment: `DATABASE_URL`, generated `SECRET_KEY`, Python 3.13.7, commentary interval, and LLM configuration

### Local database configuration

If `DATABASE_URL` exists, it takes precedence. Otherwise use:

- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `DB_HOST` (default localhost)
- `DB_PORT` (default 5432)

Other relevant settings:

- `SECRET_KEY` is required.
- `DEBUG=1` enables debug mode; otherwise it is off.
- `ALLOWED_HOSTS` defaults to localhost/127.0.0.1 and includes Render's external hostname when available.
- Channels currently uses `InMemoryChannelLayer`.

## 11. Current scaling limits and next steps

### Current limits

- **No Redis pub/sub:** in-memory Channels groups are local to a process. Multiple service instances will not share broadcasts.
- **Single simulator loop assumption:** the simulator starts in the ASGI process. Running multiple independent ASGI instances can create multiple simulator loops; database row locks serialize writes but do not establish a single globally coordinated simulator owner.
- **LLM latency and quotas:** commentary batching reduces request count, but provider delays, throttling, and failures can affect commentary arrival. Ball publication is designed not to wait for commentary.
- **Database load:** replay reconstructs score payloads from persisted ball rows; increasing retention and client count will require indexing/query tuning and possibly event snapshots.
- **Replay retention:** deleted ball history is no longer replayable after the three-cycle retention window.
- **Chat moderation:** local blocklist and external model moderation are demo-level, not a comprehensive abuse-prevention system.
- **Synthetic scoring:** simplified match rules are suitable for a demo, not an official score provider.

### Suggested evolution toward 100,000 concurrent fans

1. Move Channels to Redis and use Redis pub/sub for cross-instance event fan-out.
2. Run the simulator as a dedicated single-writer worker/service, not inside every web process.
3. Horizontally scale stateless API and WebSocket workers; use connection-aware capacity planning and load tests.
4. Add database indexes for match/sequence and match/cycle/innings access patterns; partition/archive event history if needed.
5. Use a durable event stream or outbox pattern to couple persisted balls and publication reliably.
6. Add backpressure, bounded queues, delivery metrics, reconnect jitter, and observability for socket count, lag, dropped connections, DB latency, and LLM latency.
7. Cache score snapshots and current match state to avoid recalculating the full feed for every connection.
8. Add authenticated WebSocket policy if required, abuse controls, provider circuit breakers, and stronger AI moderation fallbacks.
9. Load test progressively with realistic connection durations, reconnect storms, DB load, and multi-instance deployments; the included 50-client script is only a starting smoke test.

## 12. Tests

Run:

```bash
python manage.py test
```

Tests cover REST contract behavior, WebSocket replay, scoring/legal-ball calculations, prediction locking and points, chat rate limiting/blocking, AI answer grounding/fallback, and scorecard totals/results.

For the deployed 50-client smoke test:

```bash
pip install websockets
python loadtest.py https://krikbuzz-f3xu.onrender.com
```
