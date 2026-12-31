import http from 'k6/http';
import { check } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

const baseline = __ENV.PHASE === 'baseline';
const users = 50;
const api = __ENV.API_URL || 'http://api:8000';
const destination = baseline ? (__ENV.BASELINE_URL || 'http://sync-baseline:8000') : api;
const failed = new Rate('submission_failed');
const durations = new Trend('submission_duration_ms');
const accepted = new Counter('submissions_accepted');

export const options = {
  setupTimeout: '2m',
  scenarios: { submit: { executor: 'per-vu-iterations', vus: users, iterations: 1, maxDuration: '2m' } },
  thresholds: { submission_failed: baseline ? ['rate>=0'] : ['rate==0'] },
  summaryTrendStats: ['avg', 'min', 'med', 'p(95)', 'max'],
};

export function setup() {
  if (baseline) return [];
  const stamp = Date.now();
  return Array.from({ length: users }, (_, i) => {
    const email = `load-${stamp}-${i}@example.com`;
    const password = `Synthetic-load-only-${stamp}-${i}`;
    const result = http.post(`${api}/api/register`, JSON.stringify({ email, password }),
      { headers: { 'Content-Type': 'application/json' }, tags: { phase: 'setup' } });
    if (result.status !== 201) throw new Error(`Registration failed with ${result.status}`);
    const login = http.post(`${api}/api/login`, { username: email, password }, { tags: { phase: 'setup' } });
    if (login.status !== 200) throw new Error(`Login failed with ${login.status}`);
    return login.json('access_token');
  });
}

export default function (tokens) {
  const headers = { 'Content-Type': 'application/json' };
  if (!baseline) {
    headers.Authorization = `Bearer ${tokens[__VU - 1]}`;
    headers['Idempotency-Key'] = `k6-${__VU}`;
  }
  const response = http.post(`${destination}/api/generate`, JSON.stringify({ description: 'Fictional product load test' }), {
    headers, timeout: baseline ? '20s' : '10s', tags: { phase: 'submission' },
  });
  const expected = baseline ? 200 : 202;
  const ok = check(response, { 'expected submission status': (value) => value.status === expected });
  failed.add(!ok);
  accepted.add(ok ? 1 : 0);
  durations.add(response.timings.duration);
}

export function handleSummary(data) {
  const phase = baseline ? 'baseline' : 'queued';
  const evidence = { metrics: data.metrics, state: data.state };
  return { stdout: `${phase}: ${JSON.stringify(data.metrics.submission_failed.values)}\n`,
    [`/evidence/load-${phase}.json`]: JSON.stringify(evidence, null, 2) + '\n' };
}
