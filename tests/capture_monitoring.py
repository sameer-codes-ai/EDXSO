import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
CHROME = Path(os.environ.get("STUDIO_CHROME", "C:/Program Files/Google/Chrome/Application/chrome.exe"))
PROMETHEUS = os.environ.get("STUDIO_PROMETHEUS_URL", "http://127.0.0.1:9190")
GRAFANA = os.environ.get("STUDIO_GRAFANA_URL", "http://127.0.0.1:3100")
client = build_opener(ProxyHandler({}))


def response(path):
    with client.open(PROMETHEUS + path, timeout=4) as stream:
        return json.load(stream)


def valid_route():
    query = response("/api/v1/query?query=studio_generation_route_up")
    results = query["data"]["result"]
    return len(results) == 1 and results[0]["value"][1] == "1"


def wait_until(condition, timeout):
    start = monotonic()
    while monotonic() - start < timeout:
        try:
            if outcome := condition():
                return outcome
        except (OSError, URLError):
            pass
        sleep(3)
    raise TimeoutError("Expected Prometheus state did not appear")


def screenshot(name, url, *, height):
    image = EVIDENCE / name
    with TemporaryDirectory(prefix="studio-browser-") as profile:
        command = [str(CHROME), "--headless", "--disable-gpu", "--disable-background-networking", "--no-first-run",
                   "--hide-scrollbars", "--window-size=1440," + str(height), "--virtual-time-budget=7000",
                   "--user-data-dir=" + profile, "--screenshot=" + str(image), url]
        result = subprocess.run(command, capture_output=True, timeout=35, check=True)
        if not image.is_file() or image.stat().st_size < 5000:
            raise RuntimeError("No browser screenshot was produced")


def compose(drill, *args):
    files = ["-f", "docker-compose.yml", "-f", "infra/alert-drill.yml"] if drill else []
    subprocess.run(["docker", "compose", *files, *args], cwd=ROOT, check=True, capture_output=True, timeout=45)


def firing():
    for alert in response("/api/v1/alerts")["data"]["alerts"]:
        if alert["labels"]["alertname"] == "GenerationRouteUnavailable" and alert["state"] == "firing":
            return alert
    return None


if __name__ == "__main__":
    wait_until(valid_route, 45)
    screenshot("dashboard.png", GRAFANA + "/d/studio-operations/ad-studio-operations?orgId=1&from=now-15m&to=now&kiosk", height=1040)
    screenshot("studio.png", "http://127.0.0.1:8000/", height=930)
    start = monotonic()
    try:
        compose(True, "up", "-d", "--no-deps", "incident-edge", "probe")
        alert = wait_until(firing, 175)
        result = {"scenario": "Probe pointed at an isolated frontend fixture containing a loopback API base",
                  "alert": alert["labels"]["alertname"], "state": alert["state"],
                  "observed_after_seconds": round(monotonic() - start, 1), "active_at": alert["activeAt"]}
        (EVIDENCE / "alert-drill.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        screenshot("generation-alert.png", PROMETHEUS + "/alerts", height=1100)
        print(json.dumps(result))
    finally:
        compose(False, "up", "-d", "--no-deps", "--force-recreate", "probe")
        compose(True, "rm", "-s", "-f", "incident-edge")
    wait_until(valid_route, 45)
    print("The probe recovered after restoring the normal edge target.")
