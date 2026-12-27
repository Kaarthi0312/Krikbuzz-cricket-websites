# Krikbuzz Live

A real-time cricket match centre with a ball simulator, predictions, fan chat and AI features.

**Stack:** React (Vite), Django REST Framework, Django Channels (Daphne), PostgreSQL, an OpenAI-compatible LLM API.

## Run locally

Needs Python, Node.js and PostgreSQL. The database user needs `CREATEDB` to run tests.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env      # then fill in your values
python manage.py migrate
python manage.py createsuperuser   # creates an admin
python manage.py runserver
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The demo match starts on the backend's first request.

`COMMENTARY_INTERVAL` (optional, default 10) is the minimum number of seconds between AI commentary calls.

Tests: `python manage.py test core`

## API

Send `Authorization: Bearer <token>` where login is required.

| Method and path | Access |
|---|---|
| `GET /api/health` | Public |
| `POST /api/auth/signup`, `POST /api/auth/login` | Public |
| `GET /api/matches` | Public |
| `GET /api/matches/:id/balls?since=<seq>` | Public |
| `WS /ws?matchId=<id>&since=<seq>` | Public |
| `POST /api/matches/:id/predictions` | Logged in |
| `GET /api/matches/:id/leaderboard` | Public |
| `GET /api/matches/:id/chat` | Public |
| `POST /api/matches/:id/chat` | Logged in |
| `POST /api/matches/:id/ask` | Logged in |
| `POST /api/matches/:id/simulate` | Admin |
| `GET /api/matches/demo/history[/:n]` | Public |

## How it works

### How does a reconnecting fan get missed balls?
The client remembers the last `seq` it received and reconnects with `since=<seq>`. The server first joins the live group, then replays later balls from the database in order. Live balls wait until the replay finishes, and any `seq` already sent is dropped. The client retries with increasing delays and random jitter.

### How is the AI stopped from inventing stats?
For "Ask the match", the model only chooses a question type. The server calculates the answer from stored balls, and refuses other types. For commentary, the model receives only that ball's facts. A line containing a number not in those facts is replaced by a template. This check does not catch invented facts written without digits.

### What breaks first at 100,000 fans?
The app runs as one process with an in-memory channel layer, so WebSocket fan-out on that process is the first limit. Chat makes it worse, as each message goes to every fan. A mass reconnect would also load the database with replays. Next steps: Redis pub/sub across several instances, a separate simulator process, cached recent balls and a lower chat limit for large matches.

## Rules

- Predictions lock when the over's first ball is stored. One per fan per over per match.
- 10 points for the right bucket, 3 for a neighbouring bucket.
- Chat allows 5 messages per 10 seconds. Abuse returns 422.

## Known limitations

- Batters do not swap ends.
- Many balls get template commentary, to stay within LLM rate limits.
- If the LLM is unavailable, moderation uses only a short word list.
- "Ask the match" covers score, top scorer, top bowler and run rate.
- A connection with `since=0` replays the whole stored history, which grows over time.
- Run one server process only. Redis scaling and innings summaries are not implemented.