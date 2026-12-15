import json
import os
import random
import time

import redis
from prometheus_client import Gauge, Histogram, start_http_server

r = redis.Redis(host=os.getenv("REDIS_HOST", "redis"), port=6379)
DEPTH = Gauge("redis_queue_depth", "Pending orders in Redis")
PROC = Histogram("order_processing_seconds", "Order processing time")


def main():
    start_http_server(8001)
    while True:
        DEPTH.set(r.llen("orders"))
        item = r.brpop("orders", timeout=1)
        if not item:
            continue
        with PROC.time():
            order = json.loads(item[1])
            time.sleep(random.uniform(0.05, 0.3))
            print("processed", order, flush=True)


if __name__ == "__main__":
    main()
