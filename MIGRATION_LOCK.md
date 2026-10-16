# 🔒 Migration Lock File

This file is used to prevent two developers from creating database migrations at the same time, which would cause migration number conflicts and break the database.

## Current Lock Status

**LOCK STATUS: 🔒 LOCKED — Do NOT run makemigrations.**

```
LOCKED BY  : Vaibhav (Agent)
APP        : catalog
STARTED AT : 2026-10-16 9:51 PM IST
BRANCH     : feature/vaibhav-shipping-return-policy
```

---

## How To Use This File

### Before you run `python manage.py makemigrations`:

**Step 1 — Pull the latest code and check this file:**
```bash
git checkout main
git pull origin main
```
Open `MIGRATION_LOCK.md` and check the lock status at the top.

- If it says 🟢 **FREE** → You can proceed. Go to Step 2.
- If it says 🔒 **LOCKED** → Someone else is making a migration. **Wait and pull again in 10 minutes.** Do NOT run makemigrations.

**Step 2 — Claim the lock. Edit this file and change it to:**
```
LOCK STATUS: 🔒 LOCKED — Do NOT run makemigrations.

LOCKED BY  : [Your Name]
APP        : [e.g., catalog, orders, accounts]
STARTED AT : [e.g., 2026-09-07 4:30 PM IST]
BRANCH     : [e.g., feature/vaibhav-new-field]
```

**Step 3 — Commit and push this file immediately (before running makemigrations):**
```bash
git add MIGRATION_LOCK.md
git commit -m "lock: claiming migration lock for [app name]"
git push origin main
```

**Step 4 — Now run your migration:**
```bash
docker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate
```

**Step 5 — Commit your migration files.**

**Step 6 — RELEASE the lock. Edit this file back to FREE:**
```
LOCK STATUS: 🟢 FREE — No one is running migrations right now.

LOCKED BY  : None
APP        : None
STARTED AT : None
BRANCH     : None
```

**Step 7 — Commit and push:**
```bash
git add MIGRATION_LOCK.md
git commit -m "lock: releasing migration lock"
git push origin main
```

---

## Rules for Coding Agents

If you are an AI coding agent and you are about to run `makemigrations`:

1. **STOP.** First run `git pull origin main` and read this file.
2. If the lock is 🔒 LOCKED — do NOT run `makemigrations`. Inform the developer to wait.
3. If the lock is 🟢 FREE — claim the lock by editing this file, committing, and pushing to main BEFORE running `makemigrations`.
4. After your migration is done, release the lock by editing this file back to FREE and pushing.
5. Never skip this process. A broken migration history takes hours to fix.
