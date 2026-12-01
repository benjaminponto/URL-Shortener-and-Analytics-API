# URL Shortener and Analytics API

A REST API for shortening URLs and tracking how often each short link is used.
Built with **Python, FastAPI, and PostgreSQL** (SQLAlchemy 2.0).

## AI Disclosure
The initial code for this project (API, rate limiter, analytics, web interface, and tests) was generated with Claude, an AI assistant made by Anthropic.
I specified the project requirements, then ran, tested, and debugged the result locally. It was also used to improve the readability of of my documentation.






<img width="984" height="574" alt="example" src="https://github.com/user-attachments/assets/b9a8e9f9-8c5f-4677-a662-b3a8371d1a97" />


## Features

- **URL shortening**: random 7-character base62 codes, or a custom alias
- **Token bucket rate limiter**: per-client-IP limiting to prevent API abuse; returns `429` with a `Retry-After` header
- **Click analytics**: every redirect is recorded; per-URL stats include total clicks, clicks per day (last 30 days), and top referrers

## Quick start

```bash
docker compose up --build
```

The API is then at http://localhost:8000 and interactive docs at http://localhost:8000/docs.

### Without Docker

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # point DATABASE_URL at your Postgres instance
uvicorn app.main:app --reload

python -m uvicorn app.main:app --reload
```

## Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/urls` | Create a short URL (`target_url`, optional `custom_code`) |
| GET | `/api/urls/{code}` | Get short URL details |
| GET | `/api/urls/{code}/stats` | Click analytics for a URL |
| DELETE | `/api/urls/{code}` | Delete a URL and its click history |
| GET | `/{code}` | Redirect to the target URL (records a click) |
| GET | `/health` | Health check |

### Example

```bash
curl -X POST localhost:8000/api/urls \
  -H "Content-Type: application/json" \
  -d '{"target_url": "https://example.com/some/long/path"}'
# {"code":"aB3dE9x","short_url":"http://localhost:8000/aB3dE9x", ...}

curl -i localhost:8000/aB3dE9x          # 307 redirect
curl localhost:8000/api/urls/aB3dE9x/stats
```

## Rate limiting

Each client IP gets a token bucket (default: burst of 20, refilling 1 token/second).
Tune with `RATE_LIMIT_CAPACITY` and `RATE_LIMIT_REFILL_PER_SEC`. The buckets are held
in process memory, so with multiple workers or instances you would move the state to
a shared store such as Redis. Behind a reverse proxy, make sure the real client IP is
forwarded to the app.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

Tests run against in-memory SQLite, so no Postgres is needed.

## Project layout

```
app/
  main.py          routes
  models.py        Url and Click tables
  schemas.py       request/response models
  services.py      DB queries and analytics
  rate_limiter.py  token bucket limiter
  config.py        settings from env
  database.py      engine and session
tests/
```
