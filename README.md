# Siddhivinayak Collection - Developer Setup Guide

Welcome to the Siddhivinayak Collection project! We use **Docker** to make local development as simple as possible. You do not need to install Python, PostgreSQL, or Redis on your local machine.

## Prerequisites
1. [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running.
2. [Git](https://git-scm.com/) installed.

---

## Setup Instructions

### 1. Clone the Repository
Open your terminal/command prompt and run:
```bash
git clone https://github.com/supekarvaibhav/Siddhivinayak_collection.git
cd Siddhivinayak_collection
```

### 2. Configure Environment Variables
1. Create a `.env` file in the root directory by copying the example file:
   - **Windows**: `copy .env.example .env`
   - **Mac/Linux**: `cp .env.example .env`
2. **Crucial Step**: Ask the lead developer for the `DATABASE_URL` (Neon Cloud Database) and other secret keys, and paste them into your new `.env` file. It should look like this:
   ```env
   DATABASE_URL=postgresql://neondb_owner:...
   ```

### 3. Start the Project
Run the following command to build the images and start the containers (Django, Celery, Redis, NGINX):
```bash
docker compose up --build -d
```
*(Note: The first time you run this, it may take a few minutes to download the base images and install dependencies.)*

### 4. Access the Application
Once the containers are running, you can view the application at:
- **Website (via NGINX)**: http://localhost
- **Django Server Direct**: http://localhost:8000

Because we are using a shared Cloud Database, you instantly have access to all the current products and test data! No need to run database migrations yourself.

---

## Useful Developer Commands

**View Live Logs (for debugging)**
```bash
docker compose logs -f web
```

**Create an Admin/Superuser**
```bash
docker compose exec web python manage.py createsuperuser
```

**Run Django Shell**
```bash
docker compose exec web python manage.py shell
```

**Stop the Containers**
```bash
docker compose down
```
