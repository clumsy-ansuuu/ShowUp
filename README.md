# Showup

Find and host local tech events in Nepal (hackathons, workshops, meetups) and apply to take part as a
volunteer, speaker, host or participant. React + Vite frontend, FastAPI + SQLite backend.

## Run it

**Backend** (Python 3.10+)
```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # first time only; already present in this zip
uvicorn main:app --reload --port 8000
```
**Frontend** (Node 20+)
```bash
cd frontend
npm install
npm run dev                     # http://localhost:5173
```
The frontend finds the API at `http://<same host>:8000`. Override with `VITE_API_BASE` in `frontend/.env`.

## Your existing database
Keep your old `backend/showup.db` in place. On first start it is migrated automatically
(a copy is saved as `showup.db.bak-legacy` first). A new/empty database is created and seeded if none exists.

## Tests
```bash
cd backend && pip install pytest httpx && pytest -q
```

## Configuration (`backend/.env`)
| Key | Purpose |
|---|---|
| `GOOGLE_CLIENT_ID` | Required for "Continue with Google". Must match `VITE_GOOGLE_CLIENT_ID` in `frontend/.env`. |
| `SHOWUP_SECRET` | Signs login tokens. If empty, one is generated in `backend/.showup_secret`. |
| `CORS_ORIGINS` | Extra allowed web origins when deployed (localhost / LAN are always allowed). |
| `SMTP_*` | Optional. Without `SMTP_HOST`, alert emails are only logged in the DB (`sent_notifications`). |

See `HANDOFF_FOR_GEMINI.md` for architecture, API, what was fixed and the backlog.

..