# Consuma Assignment

## Setup & Run

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Run Django backend
```bash
cd consuma
python manage.py migrate
python manage.py runserver
```

### 3. Run load generator
```bash
cd ..
python loadgen.py --base-url http://localhost:8000 --mode sync --requests 50
python loadgen.py --base-url http://localhost:8000 --mode async --requests 50 --callback-port 9000
```

## Endpoints
- POST /sync: Inline deterministic work
- POST /async: Async work, result via callback
- GET /requests?mode=sync|async: List requests
- GET /requests/{id}: Request details
- GET /healthz: Health check

## Notes
- For local dev, callback URLs to http://localhost are allowed.
- Rate limit for async: 60 requests/min/IP (can be increased for testing).
- All request state is persisted and queryable.

## Design Decisions
- Shared business logic for sync/async
- Threading for async demo
- Callback retries and error logging
- Basic abuse prevention (rate limit, callback URL validation)

## Demo
See Loom video for walkthrough and AI tool usage.
