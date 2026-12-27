"""Loopback transport for file shuttles or a volunteer's existing private tunnel."""

from __future__ import annotations

import sqlite3
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer

from .network import collect, decode, encode

LIMIT = 4_000_000


def parse(text):
    for line in text.splitlines():
        if len(line) > 2048:
            raise ValueError("oversized packet")
        if line.strip():
            yield decode(line)


def handler(plan, path):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def respond(self, status, obj):
            b = encode(obj).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            # Never interpret unbounded or chunked bodies on this length-framed endpoint.
            if "Transfer-Encoding" in self.headers:
                self.respond(400, {"error": "expected length-framed request"})
                return
            try:
                lengths = self.headers.get_all("Content-Length", [])
                if len(lengths) != 1 or not 0 < int(lengths[0]) <= LIMIT:
                    raise ValueError("bad length")
                length = int(lengths[0])
                body = self.rfile.read(length)
                if len(body) != length:
                    raise ValueError("truncated upload")
                # Drain a valid-sized request before closing. Clients can send headers
                # and body separately and need to receive the rejection reliably.
                if (
                    self.path != "/v1/packets"
                    or self.headers.get_content_type() != "application/x-ndjson"
                    or "Origin" in self.headers
                ):
                    self.respond(400, {"error": "expected local NDJSON upload"})
                    return
                receipt = collect(path, plan, parse(body.decode("utf-8")))
            except (KeyError, ValueError, TypeError, RecursionError, OverflowError):
                self.respond(400, {"error": "invalid or conflicting batch"})
            except sqlite3.Error:
                self.respond(503, {"error": "database unavailable"})
            else:
                self.respond(200, receipt)

        def log_message(self, *args):
            pass

    return Handler


def server(plan, path, port):
    return HTTPServer(("127.0.0.1", port), handler(plan, path))


def submit(port, plan, body):
    data = body.encode("utf-8")
    if len(data) > LIMIT:
        raise ValueError("split batches larger than 4 MB")
    rows = list(parse(body))
    if not rows:
        raise ValueError("no packets to submit")
    for row in rows:
        plan.validate(row)
    c = HTTPConnection("127.0.0.1", port, timeout=15)
    try:
        c.request(
            "POST", "/v1/packets", body=data, headers={"Content-Type": "application/x-ndjson"}
        )
        response = c.getresponse()
        receipt = decode(response.read(8192))
        if (
            response.status != 200
            or not isinstance(receipt, dict)
            or receipt.get("plan") != plan.digest
            or any(
                type(receipt.get(k)) is not int or receipt[k] < 0
                for k in ("added", "duplicates", "total")
            )
            or receipt["total"] < receipt["added"]
            or receipt["added"] + receipt["duplicates"] != len(rows)
        ):
            raise ValueError("no valid receipt, check the collector before retrying")
        return receipt
    finally:
        c.close()
