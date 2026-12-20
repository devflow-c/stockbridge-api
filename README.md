# StockBridge · Inventory API

Receive a shipment once, even when a warehouse scanner retries the same request. StockBridge records incoming and outgoing movements alongside their resulting balances in SQLite.

![Sample run with synthetic input](stockbridge-report-white.png)

## Run locally

Python 3.10+ with the standard library. The demo starts and stops an isolated server. The final command runs a persistent loopback service backed by `local.sqlite`.

```sh
python demo.py
python -m unittest -v
python api.py --port 8080
```

## How it works

Send `POST /movements` with `Content-Type: application/json` and a JSON object such as `{"id":"IN-51","sku":"FILTER","delta":5}`. Use a negative delta to ship stock. Read `GET /stock` or page through `GET /events?after=0` in groups of up to 100. Pass the last sequence number as the next cursor.

A successful write returns 201. Replaying a committed ID and payload returns the original receipt with 200. A changed payload or insufficient stock returns 409. Rejected requests do not reserve an ID. The write lock covers the lookup, balance check and journal entry. Concurrent tests exercise 32 retries and two competing orders.

The fixture starts at 12 filters. Of five requests, only +5 and −4 change inventory. The closing balance is 13.

## Scope and next steps

The local HTTP server has no authentication. Keep it on loopback. Planned work includes warehouse-level balances and a transactional outbox.

Independent portfolio project in development. Built with AI assistance and synthetic examples. No client data or production credentials are included.
