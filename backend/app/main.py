import asyncio
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError
from .db import Session
from .api import router
from . import runs, reviews, calibration  # noqa: F401
from .models import Run, Execution
from .engine import jobs
from .providers import ProviderError


@asynccontextmanager
async def lifespan(app):
    with Session() as db:
        for cls in (Run, Execution):
            db.execute(
                update(cls)
                .where(cls.status.in_(["queued", "running"]))
                .values(status="failed")
            )
        db.commit()
    yield
    pending = list(jobs.values())
    for job in pending:
        job.cancel()
    await asyncio.gather(*pending, return_exceptions=True)


app = FastAPI(title="AgentBench", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:8080"
    ).split(","),
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(router)
requests = defaultdict(deque)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method in ("POST", "PATCH"):
        size = 0
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > 2_100_000:
                return JSONResponse({"detail": "Request exceeds 2.1 MB"}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
        key = (
            request.client.host if request.client else "local",
            request.url.path.startswith("/api/v1/auth"),
        )
        bucket = requests[key]
        while bucket and bucket[0] < time.monotonic() - 60:
            bucket.popleft()
        if len(bucket) >= (15 if key[1] else 120):
            return JSONResponse({"detail": "Request rate exceeded"}, 429)
        bucket.append(time.monotonic())
    return await call_next(request)


@app.exception_handler(ValueError)
async def validation(request, error):
    return JSONResponse(
        {"detail": "Invalid input: " + str(error).split("input_value")[0][:240]}, 422
    )


@app.exception_handler(IntegrityError)
async def conflict(request, error):
    return JSONResponse({"detail": "Record conflicts with existing data"}, 409)


@app.exception_handler(ProviderError)
async def upstream(request, error):
    return JSONResponse({"detail": str(error)}, 502)


@app.get("/health")
def health():
    with Session() as db:
        db.execute(text("SELECT 1"))
    return {"status": "healthy"}
