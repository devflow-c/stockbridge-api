"""Loopback HTTP interface for StockBridge."""
import argparse
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import stock


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def send(self, code, payload):
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        target = urlsplit(self.path)
        if target.path == "/stock":
            return self.send(200, stock.snapshot(self.server.path))
        if target.path == "/events":
            try:
                offset = int(parse_qs(target.query).get("after", ["0"])[0])
                if not 0 <= offset < 2**63:
                    raise ValueError
            except ValueError:
                return self.send(400, {"error": "Invalid cursor"})
            return self.send(200, stock.events(self.server.path, offset))
        self.send(404, {"error": "Unknown route"})

    def do_POST(self):
        if self.path != "/movements":
            return self.send(404, {"error": "Unknown route"})
        if self.headers.get_content_type() != "application/json":
            return self.send(415, {"error": "Use application/json"})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4096:
                return self.send(413, {"error": "Expected 1 to 4096 bytes"})
            data = json.loads(self.rfile.read(size))
            code, result = stock.apply(self.server.path, data)
        except (ValueError, RecursionError):
            return self.send(400, {"error": "Malformed JSON"})
        except sqlite3.OperationalError:
            return self.send(503, {"error": "Storage unavailable"})
        self.send(code, result)


def server(path, port=0):
    stock.setup(path)
    http = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    http.path = path
    return http


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default="local.sqlite")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    with server(args.db, args.port) as http:
        print(f"Listening at http://127.0.0.1:{http.server_port}")
        http.serve_forever()
