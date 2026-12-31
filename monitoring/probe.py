import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

EDGE_URL = os.environ.get("EDGE_URL", "http://edge:8080")


def reachable() -> bool:
    try:
        with urlopen(EDGE_URL + "/config.json", timeout=2) as response:
            api_base = json.load(response)["apiBase"]
        if not isinstance(api_base, str) or not api_base.startswith("/") or api_base.startswith("//"):
            return False
        api_url = urljoin(EDGE_URL, api_base)
        if urlsplit(api_url).netloc != urlsplit(EDGE_URL).netloc:
            return False
        with urlopen(api_url + "/ready", timeout=2) as response:
            if json.load(response).get("status") != "ready":
                return False
        request = Request(api_url + "/generate", method="POST", data=b'{"description":"Synthetic availability probe"}',
                          headers={"Content-Type": "application/json", "Idempotency-Key": "unauthenticated-probe"})
        try:
            with urlopen(request, timeout=2):
                return False
        except HTTPError as error:
            return error.code == 401
    except (URLError, TimeoutError, ValueError, KeyError):
        return False


class MetricsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404)
            return
        body = f"# TYPE studio_generation_route_up gauge\nstudio_generation_route_up {int(reachable())}\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 9105), MetricsHandler).serve_forever()
