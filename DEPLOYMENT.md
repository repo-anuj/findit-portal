# FindIt – Deployment Guide

> **Important Architecture Note:** FindIt maintains its custom in-memory **Hash Table** and **Singly Linked List** synchronized with SQLite inside the Flask process. Always run **1 worker with multiple threads** (`--workers 1 --threads 4`) so every request shares the same synchronized data structures.

---

## Option 1: Local Machine (Current Setup)

```bash
cd FindIt
./run.sh
```
Open `http://127.0.0.1:5000`.

---

## Option 2: Render (Recommended Free/Easy Cloud Host)

1. Push the `FindIt/` folder to a GitHub repository.
2. Go to [Render Dashboard](https://dashboard.render.com) → **New** → **Blueprint** (or **Web Service**).
3. Connect your repository. Render automatically detects `render.yaml`.
4. Set `FINDIT_ADMIN_PASSWORD` in the Environment Variables prompt to a strong password.
5. Click **Apply / Create Web Service**.

*Persistence note:* On Render's Free tier, the container filesystem is ephemeral (SQLite resets on redeploy/spin-down and automatically re-seeds demo data). For permanent data, attach a Render Persistent Disk mounted at `/var/data` and set:
- `FINDIT_DATABASE_PATH=/var/data/findit.db`
- `FINDIT_UPLOAD_FOLDER=/var/data/uploads`

---

## Option 3: Railway

1. Push `FindIt/` to GitHub.
2. Create a new project on [Railway](https://railway.app) from your repo.
3. Railway detects `Procfile` automatically.
4. Add environment variables:
   - `FINDIT_SECRET_KEY` (long random string)
   - `FINDIT_DEBUG=0`
   - `FINDIT_COOKIE_SECURE=1`
   - `FINDIT_ADMIN_EMAIL=admin@findit.edu`
   - `FINDIT_ADMIN_PASSWORD=<strong-password>`
5. Optionally attach a persistent volume and point `FINDIT_DATABASE_PATH` & `FINDIT_UPLOAD_FOLDER` to it.

---

## Option 4: Docker (Self-Hosted Linux / VPS)

```bash
cd FindIt
docker build -t findit-portal .
docker run -d \
  --name findit \
  -p 5000:5000 \
  -e FINDIT_SECRET_KEY="replace-with-long-random-secret" \
  -e FINDIT_ADMIN_PASSWORD="replace-with-strong-password" \
  -e FINDIT_COOKIE_SECURE="0" \
  -v findit_data:/app/database \
  -v findit_uploads:/app/static/uploads \
  findit-portal
```

Set `FINDIT_COOKIE_SECURE=1` when serving behind HTTPS (e.g., Nginx / Caddy / Cloudflare).
