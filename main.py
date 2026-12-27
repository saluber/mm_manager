import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class HealthRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self._send_json(404, {"error": "not_found"})
            return

        self._send_json(200, {"status": "ok"})

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), HealthRequestHandler)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
