import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
import json
from pathlib import Path
from time import monotonic, sleep, time_ns
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener


def request(opener, origin, path, *, payload=None, headers=None):
    request_headers = dict(headers or {})
    if isinstance(payload, dict):
        payload = json.dumps(payload).encode()
        request_headers["Content-Type"] = "application/json"
    call = Request(origin + path, data=payload, headers=request_headers)
    try:
        response = opener.open(call, timeout=8)
    except HTTPError as error:
        response = error
    with response:
        result = response.read()
        body = json.loads(result) if response.headers.get_content_type() == "application/json" else None
        return response.code, body, response.headers


def evidence(name, data):
    path = Path(__file__).resolve().parents[1] / "evidence" / f"{name}.json"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data))


def status_counts(origin, path):
    def status(_):
        return request(build_opener(ProxyHandler({})), origin, path)[0]

    with ThreadPoolExecutor(max_workers=8) as workers:
        return dict(sorted(Counter(workers.map(status, range(25))).items()))


def security(origin, baseline):
    client = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    openapi = request(client, origin, "/openapi.json")[0]
    credits = status_counts(origin, "/api/credits")
    data = {"public_openapi": openapi, "unauthenticated_credits_burst": credits, "requests_per_burst": 25}
    if baseline:
        assert openapi == 200 and credits == {401: 25}
        evidence("security-before", data)
        return

    assert openapi == 404 and credits.get(429, 0) > 0 and credits.get(401, 0) > 0
    status, _, headers = request(client, origin, "/api/demo")
    assert status == 403 and headers["Content-Security-Policy"]
    status, _, headers = request(client, origin, "/api/demo/challenge", payload={"confirmed": True})
    assert status == 200 and "HttpOnly" in headers["Set-Cookie"]
    status, body, _ = request(client, origin, "/api/demo")
    assert status == 200 and len(body["examples"]) == 3
    demo = status_counts(origin, "/api/demo")
    assert demo.get(429, 0) > 0
    data.update({"demo_without_confirmation": 403, "demo_after_confirmation": 200, "demo_burst_without_confirmation": demo,
                 "public_metrics": request(client, origin, "/metrics")[0]})
    assert data["public_metrics"] == 404
    evidence("security-after", data)


def journey(origin):
    client = build_opener(ProxyHandler({}))
    accounts = []
    for label in ("owner", "other"):
        email = f"edge-{label}-{time_ns()}@example.com"
        password = f"Local-fictional-check-{time_ns()}"
        assert request(client, origin, "/api/register", payload={"email": email, "password": password})[0] == 201
        login = urlencode({"username": email, "password": password}).encode()
        status, body, _ = request(client, origin, "/api/login", payload=login, headers={"Content-Type": "application/x-www-form-urlencoded"})
        assert status == 200
        accounts.append({"Authorization": "Bearer " + body["access_token"]})
    owner, other = accounts
    payload = {"description": "Fictional studio product spin"}
    before = request(client, origin, "/api/credits", headers=owner)[1]
    started = monotonic()
    status, job, headers = request(client, origin, "/api/generate", payload=payload,
                                   headers={**owner, "Idempotency-Key": "studio-smoke"})
    accepted_ms = round((monotonic() - started) * 1000, 1)
    assert status == 202 and headers["X-Request-ID"]
    location = headers["Location"]
    assert request(client, origin, location, headers=other)[0] == 404
    replay = request(client, origin, "/api/generate", payload=payload,
                     headers={**owner, "Idempotency-Key": "studio-smoke"})[1]
    assert replay["id"] == job["id"]
    reserved = request(client, origin, "/api/credits", headers=owner)[1]
    assert reserved["balance"] == before["balance"] and reserved["reserved"] == job["credit_cost"]
    while monotonic() - started < 600:
        sleep(3)
        status, final, _ = request(client, origin, location, headers=owner)
        assert status == 200
        if final["status"] in ("failed", "succeeded"):
            break
    assert final["status"] == "succeeded"
    after = request(client, origin, "/api/credits", headers=owner)[1]
    assert after["reserved"] == 0 and after["balance"] == before["balance"] - job["credit_cost"]
    evidence("generation-smoke", {"job_id": job["id"], "accepted_ms": accepted_ms, "settled_seconds": round(monotonic() - started, 1),
        "other_account_access": 404, "idempotency_replay": "same job", "before": before, "reserved": reserved,
        "after": after, "final_status": final["status"], "attempts": final["attempts"]})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("before", "after", "journey"))
    parser.add_argument("--port", type=int)
    args = parser.parse_args()
    origin = f"http://127.0.0.1:{args.port or (8101 if args.mode == 'before' else 8000)}"
    if args.mode == "journey":
        journey(origin)
    else:
        security(origin, args.mode == "before")
