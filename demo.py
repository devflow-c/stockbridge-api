import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api import server


def request(base, route, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(base + route, data, {"Content-Type": "application/json"})
    try:
        response = urlopen(req, timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        return response.status, json.load(response)


def run():
    with TemporaryDirectory() as root, server(Path(root) / "demo.sqlite") as http:
        thread = Thread(target=http.serve_forever)
        thread.start()
        base = f"http://127.0.0.1:{http.server_port}"
        try:
            rows = []
            for key, delta in [("IN-51", 5), ("IN-51", 5), ("OUT-52", -4),
                               ("IN-51", 6), ("OUT-53", -99)]:
                payload = {"id": key, "sku": "FILTER", "delta": delta}
                code, body = request(base, "/movements", payload)
                rows.append(dict(payload, http=code, **body))
            return {"requests": rows, "stock": request(base, "/stock")[1],
                    "journal": request(base, "/events")[1]}
        finally:
            http.shutdown()
            thread.join()


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
