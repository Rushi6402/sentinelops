import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'http://api-gateway.sentinelops:8000';

export const options = {
  stages: [
    { duration: '30s', target: 5 },   // warm-up
    { duration: '3m',  target: 5 },   // steady traffic
    { duration: '30s', target: 15 },  // spike
    { duration: '30s', target: 15 },
    { duration: '30s', target: 5 },
    { duration: '2m',  target: 5 },   // recovery
  ],
  thresholds: { http_req_failed: ['rate<0.05'] },
};

export default function () {
  const res = http.post(
    `${BASE}/orders`,
    JSON.stringify({ item: 'book', qty: 1 }),
    { headers: { 'Content-Type': 'application/json' } },
  );
  check(res, { 'status is 200': (r) => r.status === 200 });
  sleep(0.2);
}
