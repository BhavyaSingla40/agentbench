FROM python:3.12.11-slim-bookworm
WORKDIR /srv/backend
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATASETS_DIR=/srv/datasets RUNTIME_DIR=/srv/runtime
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -u 10001 -m agent && mkdir -p /srv/runtime && chown agent /srv/runtime
COPY backend/app app
COPY backend/migrations migrations
COPY backend/alembic.ini .
COPY datasets /srv/datasets
USER agent
EXPOSE 8000
CMD ["sh","-ec","python -m alembic upgrade head && python -m app.seed && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
