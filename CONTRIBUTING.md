# Collaboration Guide — Siddhivinayak Collection

This document defines the rules for how our two-developer team (and our coding agents) must work together on this project. Following these rules prevents code conflicts, data problems, and overwritten work.

---

## 🔴 The Golden Rule

> **Never code directly on the `main` branch. Ever.**

The `main` branch is always clean, always working, always deployable. All work happens in separate **feature branches**.

---

## 🌿 Branch Naming Convention

Every new task must be done on a new branch. Name your branch using this pattern:

```
feature/your-name-short-description
fix/your-name-what-you-are-fixing
```

**Examples:**
```bash
feature/vaibhav-product-filter
feature/dev2-cart-checkout
fix/vaibhav-image-upload-bug
fix/dev2-login-redirect
```

### How to create your branch:
```bash
# First, always start from the latest main
git checkout main
git pull origin main

# Then create your own branch
git checkout -b feature/your-name-task-name
```

---

## ✅ Daily Workflow (Do this every time you sit down to code)

### Step 1 — Pull the latest changes from `main`
```bash
git checkout main
git pull origin main
```

### Step 2 — Switch to (or create) your feature branch
```bash
# If branch already exists:
git checkout feature/your-name-task-name

# Merge latest main into your branch to stay up to date:
git merge main
```

### Step 3 — Code your feature (with or without your coding agent)

### Step 4 — Commit your changes with a clear message
```bash
git add .
git commit -m "feat: add product filter by category"
```

**Commit message prefixes:**
| Prefix | Use for |
|---|---|
| `feat:` | A new feature |
| `fix:` | A bug fix |
| `refactor:` | Code cleanup, no new feature |
| `docs:` | README or documentation changes |
| `style:` | CSS/UI changes only |
| `db:` | Database migration changes |

### Step 5 — Push your branch and open a Pull Request (PR)
```bash
git push origin feature/your-name-task-name
```
Then go to GitHub → your repository → Click **"Compare & pull request"**.

---

## 🔀 Pull Request (PR) Rules

1. **Never merge your own PR.** The other developer must review and approve it.
2. Write a short description of what your PR does in the PR description box on GitHub.
3. The other developer should look at the changes and approve them before merging.
4. After merging, **delete the branch** on GitHub. It has done its job.
5. After the PR is merged, pull the latest `main` again on your local machine:
   ```bash
   git checkout main
   git pull origin main
   ```

---

## ⚡ Handling Merge Conflicts (When Both Edit The Same File)

A conflict happens when both of you edit the **same lines** of the same file. Git will tell you.

```bash
# You will see something like this in the file:
<<<<<<< HEAD (your changes)
    your code here
=======
    other developer's code here
>>>>>>> feature/dev2-cart-checkout
```

**How to resolve:**
1. Open the conflicting file.
2. Manually combine/choose the correct code. Remove the `<<<<`, `====`, `>>>>` markers.
3. Save the file.
4. Run `git add .` then `git commit` to finalize.

---

## 🗂️ File Ownership — Who Owns What

To prevent conflicts before they happen, we divide the project:

| Area | Owner |
|---|---|
| `catalog/` — Products, Categories | Vaibhav |
| `orders/`, `payments/` — Orders & Payments | Developer 2 |
| `accounts/` — User Accounts | Discuss before editing |
| `templates/` — HTML Templates | Communicate before editing |
| `siddhivinayak/settings.py` — Settings | Always discuss, never edit alone |
| `requirements.txt` — Dependencies | Communicate before adding packages |
| `docker-compose.yml` — Docker | Always discuss, never edit alone |

> If you need to edit a file owned by the other developer, **message them first** and coordinate.

---

## 🗄️ Database (Django Migrations) Rules

Database migrations are the most dangerous source of conflicts.

**Rules:**
1. Before creating a migration (`makemigrations`), message the other developer.
2. Only one person makes migrations at a time.
3. Always run `python manage.py migrate` after pulling new code from `main`.
4. **Never edit an existing migration file.** If something is wrong, make a new migration to fix it.

```bash
# After merging from main, always run migrations:
# Using Anaconda:
conda activate siddhivinayak_env
cd app
python manage.py migrate

# Or using Docker:
docker compose exec web python manage.py migrate
```

---

## 🤖 Rules for Coding Agents

If you are using an AI coding agent (like Antigravity), follow these extra rules:

1. **Always tell your agent which branch you are on** before giving it a task.
2. **Never give your agent permission to `git push` to `main`** directly.
3. Review your agent's changes before committing them.
4. Before starting a big agent session, run `git pull origin main` and merge into your branch.

---

## 💬 Communication Checklist

Before starting any task, quickly message your teammate:
- "I am going to work on `orders/views.py` today."
- "I am adding a new migration for the `catalog` app."
- "I am adding a new package to `requirements.txt`."

This 5-second message prevents hours of conflict resolution.
