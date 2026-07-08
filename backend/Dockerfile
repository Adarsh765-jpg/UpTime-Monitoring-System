FROM python:3.12-slim

# Prevent Python from writing .pyc files and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first to leverage Docker build cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend app source code
COPY app/ ./app/

# Create a data directory for SQLite database storage volume mount
RUN mkdir -p /data

EXPOSE 8000

# Bind to 0.0.0.0 so it is reachable from host or other containers
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
