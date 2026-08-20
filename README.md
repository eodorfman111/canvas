# Canvas Daily Brief

A single-user PWA that syncs with Canvas LMS and answers one question: **what do I need to work on
today?** Assignments surface a configurable number of days *before* their real Canvas due date, so
nothing is a surprise on the deadline.

- `backend/` — FastAPI + SQLite. Owns the Canvas token, the sync job, and the buffer logic.
- `frontend/` — Next.js PWA (installable, works offline against cached data).

## How the buffer works

```
buffered_due_at = due_at - (per_course_override ?? global_buffer_days)
```

- **Today's brief** — every unsubmitted assignment whose `buffered_due_at` has already arrived
  (including overdue items), sorted by real `due_at` ascending.
- **Upcoming** — assignments whose `buffered_due_at` falls in the next 7 days.
- **Calendar** — month grid keyed on `buffered_due_at`, so a dot on the 10th means "start this on
  the 10th", not "it's due the 10th".

## Local development

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env        # fill in CANVAS_BASE_URL and CANVAS_ACCESS_TOKEN
uvicorn app.main:app --reload --port 8000
```

No Canvas token yet? Seed realistic fake data instead:

```bash
python -m scripts.seed_demo
```

Tests and lint:

```bash
pytest
ruff check . && ruff format --check .
```

### Frontend

```bash
cd frontend
npm install
npm run dev     # http://localhost:3000, proxies /api to BACKEND_URL (default http://127.0.0.1:8000)
```

## Sync sources

Three sources feed the same SQLite cache, picked in this order:

1. **Canvas API token** — used whenever `CANVAS_ACCESS_TOKEN` is set (richest data: syllabi,
   descriptions, submission state).
2. **Canvas calendar feed (no token needed)** — for schools that disable personal access tokens.
3. **CSV import** — a one-off data drop for anything the feed misses.

### Calendar feed setup (tokenless)

Canvas → **Calendar → Calendar Feed** (bottom-right) gives a private `.ics` URL that needs no
authentication. Paste it into **Settings → Data source**. It is stored server-side and only its
hostname is ever returned to the browser, so treat it like a password. The same scheduler polls it
every `SYNC_INTERVAL_MINUTES`.

Feed events give assignment name, due date and Canvas link; the course is taken from the
`Name [COURSE]` suffix Canvas puts in the summary, falling back to a leading course code such as
`COP4600-0647 - Operating Systems`. The feed carries **no submission state**, so feed and CSV items
are ticked off by hand with the checkbox on each card (`PATCH /api/assignments/:id/completion`).

The feed also contains class meetings (`event-calendar-event-*` UIDs) alongside real deadlines
(`event-assignment-*`). Meetings are stored with `kind="event"`: they appear on the calendar but are
never in the brief, because a lecture is not something to finish early.

### Syllabi

Without an API token Canvas will not hand over `syllabus_body`, so syllabi are uploaded per course
on the **Syllabus** tab — PDF, Word (`.docx`), or plain text, up to 10 MB. Text is extracted on the
server (`pypdf` for PDF, the OOXML document part for Word) and stored as the course's syllabus body,
so it is searchable alongside API-synced syllabi. Scanned/image-only PDFs have no text layer and are
rejected.

### CSV import

**Settings → Import CSV**, header row `course,name,due_at,points_possible,url` (only the first three
are required). `due_at` accepts `2026-04-02T23:59` or `2026-04-02` (treated as end of day). Re-importing
the same rows updates them instead of duplicating.

```csv
course,name,due_at,points_possible,url
Data Structures,Heap lab,2026-04-02T23:59,25,https://school.instructure.com/courses/12/assignments/7
Organic Chemistry II,Problem set 4,2026-04-05,30,
```

## Canvas API integration

All Canvas calls happen server-side in `backend/app/canvas.py`; the token is never sent to the
browser. On each sync the backend pulls:

| Endpoint | Used for |
| --- | --- |
| `GET /courses?enrollment_state=active` | active course list |
| `GET /courses/:id?include[]=syllabus_body` | full syllabus text |
| `GET /courses/:id/assignments?include[]=submission` | assignments + submission state |
| `GET /users/self/todo` | cross-check for outstanding items |

Requests use `per_page=100`, follow `Link: rel="next"` headers, and are throttled to stay well
inside Canvas's ~700 requests / 10 minutes per token. A background scheduler re-syncs every
`SYNC_INTERVAL_MINUTES` (default 90); page loads read only from SQLite. `POST /api/sync` forces a
sync on demand.

### Getting a Canvas token

Canvas → **Account → Settings → Approved Integrations → + New Access Token**. Paste it into
`backend/.env` as `CANVAS_ACCESS_TOKEN`.

## Notifications

1. Generate VAPID keys: `cd backend && python -m app.vapid_keys`, paste both into `.env`.
2. Open the PWA, go to **Settings**, enable notifications and pick a time.
3. A minute-resolution scheduler fires the daily brief push at that local time.
4. `POST /api/push/test` sends one immediately.

Web push requires HTTPS (localhost is exempt) and, on iOS, the app must be added to the home screen
first.

## Deployment

`render.yaml` defines both services. Set `DATABASE_URL`, `CANVAS_BASE_URL`, `CANVAS_ACCESS_TOKEN`,
`VAPID_*`, `TIMEZONE`, and `CORS_ORIGINS` on the API service, and `BACKEND_URL` on the web service.

`DATABASE_URL` accepts SQLite or Postgres; `postgres://` and `postgresql://` URLs are rewritten to
the `psycopg` driver automatically. Render's free instances have no persistent disk, so use a hosted
Postgres (e.g. Neon) there — a SQLite file is wiped on every deploy. SQLite stays the default for
local development.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/brief/today` | today's brief |
| `GET` | `/api/brief/upcoming?days=7` | upcoming buffered items |
| `GET` | `/api/calendar?start=&end=` | buffered dates in a range |
| `GET` | `/api/assignments/:id` | assignment detail |
| `GET` | `/api/courses`, `/api/courses/syllabi` | courses and syllabus text |
| `PATCH` | `/api/courses/:id/buffer` | per-course buffer override |
| `POST`/`DELETE` | `/api/courses/:id/syllabus` | upload or clear a syllabus file |
| `GET`/`PATCH` | `/api/settings` | buffer days, notification time, calendar feed URL |
| `PATCH` | `/api/assignments/:id/completion` | mark a feed/CSV item done |
| `POST` | `/api/sync` | force a sync from the active source |
| `POST` | `/api/import/csv` | multipart CSV data drop |
| `POST` | `/api/push/subscribe`, `/api/push/test` | web push |

## Not in this MVP

Multi-user/OAuth, grade-weighted priority, workload clustering warnings, what-if grade calculator,
calendar export, and announcement parsing are deliberately out of scope — the data model keeps
`points_possible` and course/term fields so those can be layered on later. The app is read-only
against Canvas; no submissions or grade edits.
