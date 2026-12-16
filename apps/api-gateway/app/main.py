import json
import os
import random
import time

import redis
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Gauge, Histogram,
                               generate_latest)

app = FastAPI()
r = redis.Redis(host=os.getenv("REDIS_HOST", "redis"), port=6379)
error_rate = 0.0

REQS = Counter("http_requests_total", "Total HTTP requests", ["method", "path", "status"])
LAT = Histogram("http_request_duration_seconds", "Request duration", ["method", "path"])
ACTIVE = Gauge("active_requests", "In-flight requests")


@app.middleware("http")
async def metrics_mw(request: Request, call_next):
    if request.url.path == "/metrics":
        return await call_next(request)
    ACTIVE.inc()
    start = time.time()
    status = 500
    try:
        if request.url.path == "/orders" and random.random() < error_rate:
            response = JSONResponse({"error": "chaos"}, status_code=500)
        else:
            response = await call_next(request)
        status = response.status_code
        return response
    finally:
        LAT.labels(request.method, request.url.path).observe(time.time() - start)
        REQS.labels(request.method, request.url.path, str(status)).inc()
        ACTIVE.dec()


@app.post("/orders")
async def create_order(order: dict):
    r.lpush("orders", json.dumps(order))
    return {"status": "queued"}


@app.post("/chaos/error-rate")
def set_error_rate(rate: float = 0.15):
    global error_rate
    error_rate = max(0.0, min(1.0, rate))
    return {"error_rate": error_rate}


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
# ci test
# ci test


@app.get("/version")
def version():
    return {"version": "v2"}


@app.get("/version")
def version():
    return {"version": "v2"}


@app.get("/version")
def version():
    return {"version": "v2"}
