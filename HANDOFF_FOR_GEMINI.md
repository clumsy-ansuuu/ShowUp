# Showup — hand-off brief

> **For Gemini:** You may have context on Showup that is not in this file (original requirements, earlier
> designs, the eSewa/ticketing work, deployment plans, course/marking criteria). This document is the
> current, verified state of the code. Please:
> 1. Read sections 1-8 and treat them as ground truth for what exists *now*.
> 2. Fill in section 9 ("Details only you may have") — short, concrete answers; write "unknown" rather than guess.
> 3. Then propose enhancements from section 8 + your own knowledge, **as small, separately reviewable
>    changes**. Keep the API contract in section 5 stable unless you flag the change and update the tests.

## 1. What Showup is
A 5th-semester engineering project (Anshuman Paudel, Manjil, Samirya, Khusi). Students and builders in
Kathmandu Valley discover local events and apply for a **role** at them (volunteer / speaker / host /
participate). Two account types: **Explorer** (browse, save, apply, alert rules) and **Host** (publish and
delete events, see activity history). The first account ever created is **admin**.

## 2. Stack & how to run
React 19 + Vite 8 + lucide-react (frontend, single `src/App.jsx`), FastAPI + SQLite, stdlib only for auth.
Run instructions are in `README.md`. Backend on :8000, frontend on :5173.

## 3. File map
```
backend/
  main.py        routes, validation, Google verification, alert dispatch
  database.py    schema, migrations (init_db), get_db
  seed.py        demo events for an empty DB (dates relative to today)
  security.py    PBKDF2 password hashing, HMAC-signed tokens
  config.py      .env loader + settings
  tests/test_api.py
frontend/src/App.jsx   whole UI (landing/login, explorer, host, profile, modal); App.css has 5 themes
```

## 4. Data model (SQLite)
`users` (username, email, password_hash, role explorer|host, is_admin, pfp_url, interests, language en|ne,
notify_email, google_sub) · `events` (title, description, venue, city, address, maps_url, event_date,
start/end_time, organizer, price NPR, roles, topics, owner_email, created_at; plus unused legacy columns
lat, lng, certificate, food, contact, approved) · `role_claims` (unique per event+email+role) ·
`host_history` (action, actor_email, payload_json) · `event_alerts` (per user: topic, area, enabled) ·
`sent_notifications` (email log). Legacy tables `tickets`, `notifications`, `user_profiles` still exist in
migrated DBs but **no code uses them**.

## 5. API contract
Auth = `Authorization: Bearer <token>` (token returned by register/login/google, 7-day expiry).

| Method & path | Who | Notes |
|---|---|---|
| POST `/api/auth/register` `{username,email,password,role}` | public | → `{user, token}` |
| POST `/api/auth/login` `{identifier,password}` | public | email or @username; 8 failures/15 min per IP+identifier → 429 |
| POST `/api/auth/google` `{access_token\|credential, role}` | public | checks token audience == `GOOGLE_CLIENT_ID`; 503 if unset |
| GET `/api/auth/me` | user | revalidates a stored session |
| GET `/api/events` | public | each event has `can_edit`; owner email never exposed |
| POST `/api/events` | host/admin | needs title, event_date, maps_url (http/https only) |
| PUT / DELETE `/api/events/{id}` | owner or admin | delete also removes its claims |
| POST `/api/roles/claim` `{event_id, role_name}` | user | role must be offered; duplicate → 409; email comes from token |
| GET `/api/roles/claims` | user | own claims (admin: all) |
| GET `/api/history` | host/admin | own actions (admin: all) |
| GET/POST `/api/profile-alerts` | user | per-user profile + alert rules; POST replaces the user's rules |
| GET `/api/health` | public | |

## 6. Verification status — be aware of what was and wasn't run
**Run and passing:** 8 backend tests (permissions, validation, claims, per-user alerts, Google audience
check, throttling, legacy-DB migration against the real v0 `showup.db`); a 27-step headless-Chromium run of
the real frontend bundle against the real backend code (signup/login, host publish/delete, apply twice,
profile + alerts persistence, page refresh keeps the right role, forged token rejected, no console errors).
**Not run (sandbox had no network):** the real FastAPI/uvicorn process (tests used a minimal stand-in that
mirrors FastAPI's dependency/HTTP semantics), `vite build` / `npm run lint` (frontend was bundled with
esbuild instead), live Google sign-in, real SMTP delivery. **First thing to do on a real machine:**
`pip install pytest httpx && pytest -q`, `npm run build`, `npm run lint`, then try Google login once.

## 7. What was fixed (and why it mattered)
| Problem found | Fix |
|---|---|
| Shipped `showup.db` had the v0 schema; `main.py` expected a different one → register, create-event, history all failed with "no such column". `database.py`/`seed.py` were dead, conflicting code | One schema + idempotent, transactional migration in `database.py` (backup first, ids preserved, duplicate claims removed) |
| DB path depended on the working directory (silently created a second empty DB) | Absolute path; `SHOWUP_DB` override |
| `lucide-react` v1 has no `Github` icon → frontend would not build | `GitBranch` icon |
| After any page refresh every user got the **Host** UI (role defaulted to "logger") | Role comes from the logged-in account only; session re-verified via `/api/auth/me` |
| No auth: anyone could edit/delete any event; claims trusted a client-sent email | Signed bearer tokens; owner/admin checks; email from token |
| Profile + alert rules were one global row — any save wiped everyone's alerts | Stored per user |
| Google access tokens accepted without checking which app they were issued to (account takeover) | Audience verified; fails closed if client id not configured |
| `maps_url` accepted `javascript:` (stored XSS via the Maps button) | http(s) only, enforced server- and client-side |
| Alert emails sent inside the request; an SMTP error returned 500 after the event was saved; "AI" matched "MAIL" | Background task, errors logged not raised, whole-word/tag matching |
| Profile photos stored as raw base64 in localStorage and DB | Downscaled to 256px JPEG; server caps size |
| Logout left the previous user's avatar/alerts; terms box pre-ticked; role toggle shown on login (did nothing); duplicate role claims; publish/apply errors swallowed; saved events lost on refresh; past events shown as "upcoming"; PBKDF2 at 120k iterations | Cleared on logout; unticked; signup only; unique + 409 message; clear errors; saved per user; upcoming/past split; 600k with transparent rehash on login |
| Host could not see or remove their own events | "Your published events" list with Delete |

## 8. Known gaps / backlog (rough priority)
1. **Hosts can't see who applied** to their events (data exists in `role_claims`; needs endpoint + UI; consider accept/decline + notifying the applicant).
2. **No email verification or password reset.** Anyone can register with an email they don't own; a password sign-up can pre-claim an address later used with Google.
3. **Ticketing/payments (eSewa)** existed in the v0 schema and are gone from the code. Prices are display-only. Decide whether to restore.
4. Edit-event UI (API supports PUT). Event search/filter by topic/city/date; pagination (list is unbounded).
5. Legacy event fields unused by the UI: `lat/lng`, `certificate`, `food`, `contact`, `approved` (moderation). `contact` is deliberately not returned by the API.
6. Tokens are stateless (logout is client-side; no revocation). Rate limiting is in-memory and per-process.
7. i18n is ad hoc (English/Nepali strings inline in JSX); `App.jsx` is ~2000 lines — split into components/hooks.
8. Deployment: no Dockerfile/CI; SQLite file; set `SHOWUP_SECRET`, `CORS_ORIGINS`, SMTP vars; serve over HTTPS.
9. Admin role has no UI beyond a badge and delete rights.

## 9. Details only you may have — please fill in
Answer briefly; "unknown" is fine.
- **Original requirements / rubric:** what the project brief or marking scheme asks for that is not yet covered.
- **eSewa/ticketing:** what was built or planned (flow, sandbox creds location, success/failure URLs, fields in `tickets`).
- **Legacy fields:** intended meaning of `certificate`, `food`, `contact`, `approved`, `lat/lng`; should they return?
- **In-app notifications:** v0 had a `notifications` table ("Role Interest Recorded", "Google Sign-In"). Wanted back? (the host-needs-to-see-applicants gap overlaps with this)
- **Design decisions:** any intended behaviour of themes (`custom` colour picker?), Nepali translation scope, branding rules.
- **Deployment target:** where it will run (college server, Render, VPS…), domain, who owns SMTP.
- **Data:** which of the 3 existing events / test users are real; anything that must not be deleted.
- **Anything in the code above that contradicts what you know**, including assumptions I should not have made.

## 10. Ground rules for further changes
- Keep changes small and tell me which file/function each touches; don't rewrite `App.jsx` wholesale.
- Any schema change = add a column/table in `database.py` (`SCHEMA` + `ADDITIVE_COLUMNS`) so existing databases migrate; never drop user data.
- New protected routes use `Depends(current_user)` / `Depends(host_user)`; take identity from the token, never from the request body.
- Every new endpoint gets a test in `backend/tests/test_api.py`.
- Never render user-supplied URLs without checking the scheme (see `isSafeHttpUrl`).
