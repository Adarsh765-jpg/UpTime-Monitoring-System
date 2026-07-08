# UpTime Monitor MVP

A lightweight, containerised full-stack application that periodically pings user-registered URLs and displays whether they are "up" or "down", including status codes and round-trip response times.

---

## 1. Setup & Installation (One-Line Run)

To build and launch the entire stack out-of-the-box, run:

```bash
docker compose up --build
```

Once running:
- **Frontend Dashboard**: [http://localhost:5173](http://localhost:5173)
- **Backend API Docs**: [http://localhost:8000/docs](http://localhost:8000/docs) (interactive OpenAPI)

---

## 2. Project Structure

```text
/
├── docker-compose.yml       # Docker Compose multi-service orchestrator
├── README.md                # System documentation
├── AI_LOG.md                # AI collaboration log placeholders
├── backend/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt     # Backend library dependencies
│   └── app/
│       ├── __init__.py
│       ├── main.py          # App startup, routing, and lifespan context
│       ├── database.py      # SQLAlchemy engine, session, & SQLite PK/FK setup
│       ├── models.py        # SQLModel schema classes (URL, Check, URLWithStatus)
│       ├── crud.py          # SQL query handlers (CRUD)
│       └── scheduler.py     # APScheduler 30-second polling job & HTTPX client
└── frontend/
    ├── Dockerfile
    ├── .dockerignore
    ├── package.json         # Front-end dependencies (React 19, date-fns)
    ├── vite.config.js       # Vite build & server host routing parameters
    ├── index.html
    ├── .env.example
    └── src/
        ├── main.jsx         # DOM entrypoint mapping
        ├── api.js           # Fetch wrapper communication requests helper
        ├── index.css        # Premium Vanilla CSS Dark Mode stylesheet
        ├── App.jsx          # Polling routines & global lifecycle states manager
        └── components/
            ├── AddUrlForm.jsx   # Form, inline errors, basic URL checks
            ├── UrlTable.jsx     # Monitors index wrapper with empty state UI
            ├── UrlRow.jsx       # Row renderer, formatDistanceToNow, check logs
            └── StatusBadge.jsx  # Status badge component mapping
```

---

## 3. API Endpoints

### 1. `POST /urls` — Register a URL
- **Request Body**:
  ```json
  {
    "name": "Google",      // Optional (defaults to URL value if omitted/blank)
    "url": "https://google.com" // Required (must be valid http/https URL)
  }
  ```
- **Responses**:
  - `201 Created`: Returns the registered URL object. Status details (`status`, `status_code`, `response_time_ms`, `last_checked`) remain `null`/`pending` until the first check cycle completes.
  - `409 Conflict`: If the target URL is already being monitored.
  - `422 Unprocessable Entity`: If the URL format is invalid.

### 2. `GET /urls` — List Checked Monitors
- **Response Shape** (`200 OK`):
  ```json
  [
    {
      "id": 1,
      "name": "Google",
      "url": "https://google.com",
      "status": "up", // "up" | "down" | "pending"
      "status_code": 200,
      "response_time_ms": 120,
      "last_checked": "2026-07-08T03:00:00.000Z" // ISO string or null
    }
  ]
  ```

### 3. `DELETE /urls/{id}` — Deregister a Monitor
- **Responses**:
  - `204 No Content`: Successful deletion (cascades and deletes all check history from database).
  - `404 Not Found`: If the ID does not exist.

### 4. `GET /urls/{id}/history` — Check Run History
- **Response Shape** (`200 OK`): Returns the last 20 check results for the monitor (newest first).
  ```json
  [
    {
      "id": 45,
      "url_id": 1,
      "status": "up",
      "status_code": 200,
      "response_time_ms": 115,
      "checked_at": "2026-07-08T03:01:00.000Z"
    }
  ]
  ```
- **Responses**:
  - `404 Not Found`: If the URL monitor ID does not exist.

---

## 4. Verification & Testing Steps

To verify all system features function correctly:

1. **Verify Empty State**:
   - Open [http://localhost:5173](http://localhost:5173).
   - Ensure the card reads: *"No URLs registered yet. Enter a URL in the form above to start monitoring..."*
2. **Add Healthy URL**:
   - Enter `Google` in the Friendly Name and `https://google.com` in the Target URL.
   - Click **Add URL**.
   - The card appears in the list showing status **PENDING**.
3. **Add Intentionally Broken URL**:
   - Enter `Broken Link` and `https://this-domain-does-not-exist-12345.com`.
   - Click **Add URL**. It will also display as **PENDING**.
4. **Observe Status Transitions**:
   - Wait up to 30 seconds for the first scheduler cycle to run.
   - The status for Google should transition to green **UP** (with response time in ms and status 200).
   - The status for the broken URL should transition to red **DOWN** (with response time and status showing `-`).
5. **Deregister**:
   - Click the **Delete** button next to a URL, and accept the browser prompt confirmation. The URL will instantly disappear from the dashboard list.

---

## 5. Known Limitations (MVP Trade-offs)

The following architectures were explicitly omitted from the scope of this MVP application:
- **No authentication / authorization**: Access is entirely open.
- **SQLite Concurrency & Scaling Ceiling**: The backend uses SQLite. While concurrent reads are fine, SQLite only allows one writer at a time. The database configuration has `check_same_thread=False` enabled to allow concurrent requests across Python threads, but heavy write contention (e.g. many URLs pinged frequently alongside concurrent user inputs) may occasionally raise a `database is locked` error. Replacing with Postgres solves this at scale.
- **Duplicate URL Race Condition**: Under extreme race conditions (two users submitting the identical URL at the exact same millisecond), both might pass the CRUD uniqueness check before either commits, leading to an unhandled HTTP 500 error instead of a clean 409.
- **Polled updates rather than WebSockets**: The dashboard polls the backend via an interval fetch every 10 seconds instead of keeping active WebSocket connections.
- **CHECK Reserved SQL Word**: The database schema creates the table name `check` which is a reserved SQL word. It works fine on SQLite; renaming it to `checks` is recommended if migrating to database engines like Postgres.
- **No immediate ping on registration**: Registered URLs default to a grey `PENDING` state until the background scheduler triggers the next 30-second cycle.

---

## 6. Cloud Deployment Sketch

### Architecture Overview

To scale this MVP architecture for a production-grade cloud setup:

1. **Backend API**: Package as a containerized service deployed to **AWS ECS Fargate** or **Google Cloud Run** running behind an Application Load Balancer. Scale horizontally by increasing container tasks.
2. **Database Migration**: Swap SQLite for a managed relational instance like **AWS RDS Postgres** or **Google Cloud SQL Postgres**.
3. **Frontend Dashboard**: Compile the static production React assets (`npm run build`) and host them on a CDN static storage bucket (e.g., **AWS S3 + CloudFront** or **Google Cloud Storage**).
4. **Scheduler Task**: Rather than running the scheduling loops inside the API container tasks (which duplicates scheduler jobs when containers scale horizontally), run the scheduler as a single-replica worker container, or trigger pings via serverless event rules (e.g., **AWS EventBridge** or **Google Cloud Scheduler** hitting an internal worker endpoint).
5. **Secret Management**: Pass database credentials and variables securely via **AWS Secrets Manager** or **Google Secret Manager**.

### Illustrative Terraform Snippet (Backend Service & DB)

```hcl
# AWS RDS Postgres Database
resource "aws_db_instance" "postgres" {
  allocated_storage    = 20
  engine               = "postgres"
  engine_version       = "16"
  instance_class       = "db.t4g.micro"
  db_name              = "uptime_db"
  username             = "postgres"
  password             = var.db_password
  parameter_group_name = "default.postgres16"
  skip_final_snapshot  = true
}

# AWS ECS Task Definition pointing to ECR image
resource "aws_ecs_task_definition" "backend" {
  family                   = "uptime-backend"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "256"
  memory                   = "512"

  container_definitions = jsonencode([{
    name      = "backend-api"
    image     = "${var.ecr_repo_url}:latest"
    essential = true
    portMappings = [{
      containerPort = 8000
      hostPort      = 8000
    }]
    environment = [
      { name = "DATABASE_URL", value = "postgresql://${aws_db_instance.postgres.username}:${var.db_password}@${aws_db_instance.postgres.endpoint}/${aws_db_instance.postgres.db_name}" },
      { name = "ALLOWED_ORIGIN", value = var.frontend_origin_url }
    ]
  }])
}
```
