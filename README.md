# Mana Koratlagudem

Mana Koratlagudem is a native Android community social network with a Render-ready FastAPI backend and MongoDB persistence. It is designed for real village accounts and content; no seeded users, bundled feed, or fabricated interactions are included.

## Live product features

- Email/password registration and login with bcrypt password hashing and signed JWT sessions.
- Persistent editable profiles, avatars, followers/following, posts, stories, likes, saves, comments, notifications, conversations, and messages.
- Village-specific post categories: community, alert, marketplace, event, farming, and achievement.
- Photo/video upload stored in MongoDB GridFS, so Render's ephemeral disk is not used for resident media.
- Search/explore, report records, ownership checks, file-size/type validation, and account-aware API responses.
- Native Kotlin + Jetpack Compose Android client with no bundled social content.

## Repository

- `android/` — Android Studio project.
- `backend/` — FastAPI service and API tests.
- `render.yaml` — Render Blueprint.

## Deploy the backend on Render

1. Create a new Render Blueprint from this GitHub repository.
2. Set the secret `MONGODB_URI` to the existing MongoDB Atlas connection string. Do not commit it.
3. Render generates `JWT_SECRET` automatically and uses the separate database `mana_koratlagudem`.
4. Deploy and confirm `https://mana-koratlagudem.onrender.com/api/health` reports `database: connected`.

The Android default API endpoint is `https://mana-koratlagudem.onrender.com`. If Render assigns a different hostname, rebuild with:

```powershell
$env:MANA_API_BASE_URL='https://your-service.onrender.com'
cd android
./gradlew assembleRelease
```

## Backend development

```powershell
python -m venv .venv
.venv\Scripts\pip install -r backend\requirements-dev.txt
$env:MONGODB_URI='your-private-connection-string'
$env:MONGODB_DB='mana_koratlagudem'
$env:JWT_SECRET='a-long-random-development-secret'
uvicorn backend.app.main:app --reload
```

Tests use an isolated in-memory Mongo-compatible database and never contact the production cluster:

```powershell
pytest backend/tests -q
```

## Security and operations before public launch

- Restrict MongoDB Atlas network access and create a database user dedicated to this app.
- Rotate any database credential that has previously appeared in source code or logs.
- Add an operator moderation dashboard and documented appeal/escalation process before labeling accounts or alerts as official.
- Publish final privacy, retention, deletion, child-safety, and community standards policies.
- Create a signed Android App Bundle for Play Store distribution; do not distribute debug builds publicly.
