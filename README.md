# Daily Tracker API

FastAPI + SQLAlchemy. Moved from Fly.io (SQLite on a volume) to Render + Supabase Postgres in Dec 2026.

Settings (env, prefix `TRACKER_`): `TRACKER_DATABASE_URL`, `TRACKER_SECRET_KEY`, `TRACKER_CORS_ORIGINS`.
Tables are created on start (`Base.metadata.create_all`). Health: `GET /api/health`.
The Android app (Capacitor) calls this API; its base URL must point at the Render address.
